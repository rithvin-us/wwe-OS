"""
Face-AI microservice — FastAPI app.

Endpoints
    POST /enroll-face   strict-gate embedding for a reference photo (admin enrol)
    POST /verify-face   liveness + probe embedding for a check-in selfie
    GET  /health        liveness/readiness probe (no auth) — for Cloudflare/Render
    GET  /version       build + model metadata (no auth)

Security
    /enroll-face and /verify-face require the `X-API-Key` header to equal
    settings.FACE_AI_API_KEY (when that is set). The service is meant to sit
    behind a Cloudflare Tunnel, so the key is the app-layer gate on top of TLS.

Model lifecycle
    The heavy MTCNN + ArcFace models are loaded ONCE in the lifespan startup
    (warm start). If that fails (e.g. ML deps missing) the service still boots
    and /health reports ready=false; the first face request then lazily retries
    the load and surfaces a clear 503 if it still cannot.
"""

import hmac
import logging
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, File, Header, HTTPException, Request, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.config import get_settings
from app.engine import FaceError, build_engine
from app.schemas import (
    EmbedResponse,
    HealthResponse,
    VerifyResponse,
    VersionResponse,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
)
logger = logging.getLogger("face-ai")

settings = get_settings()


# ── rate limiting ────────────────────────────────────────────────────────────
def _client_ip(request: Request) -> str:
    """Real client IP for rate-limit keying.

    Behind a Cloudflare Tunnel the socket peer is always Cloudflare, so the
    genuine caller is in CF-Connecting-IP. Fall back to the socket peer for
    local/direct calls (dev, tests).
    """
    return request.headers.get("cf-connecting-ip") or get_remote_address(request)


limiter = Limiter(key_func=_client_ip)


# ── engine lifecycle ─────────────────────────────────────────────────────────
_engine = build_engine(settings)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Warm the models once at startup so the first request pays no load cost."""
    if not settings.FACE_AI_API_KEY:
        if settings.FACE_AI_REQUIRE_AUTH:
            raise RuntimeError("FACE_AI_API_KEY must be set when FACE_AI_REQUIRE_AUTH=true.")
        logger.warning(
            "FACE_AI_API_KEY is unset — /enroll-face and /verify-face are running without API key auth."
        )
    loader = getattr(_engine, "load", None)
    if loader is not None:  # stub engine has none
        try:
            await run_in_threadpool(loader)
            logger.info("engine '%s' warmed up", settings.FACE_ENGINE)
        except Exception:  # noqa: BLE001 - boot anyway; /health reports not-ready
            logger.exception("engine warm-up failed; will lazily retry on first request")
    yield


app = FastAPI(
    title="Face-AI Service",
    description="Standalone face embedding + liveness microservice for HR attendance",
    version=settings.SERVICE_VERSION,
    lifespan=lifespan,
)

# Register the rate limiter + its 429 handler (slowapi reads app.state.limiter).
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# Server-to-server only: the Django backend calls this service (CORS-exempt),
# never the browser. Default is an empty allow-list (no browser origin). Set
# FACE_AI_CORS_ORIGINS only if you deliberately need a browser to call it.
_cors_origins = [o.strip() for o in settings.FACE_AI_CORS_ORIGINS.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_origins,
    allow_methods=["POST", "GET"],
    allow_headers=["X-API-Key", "Content-Type"],
    allow_credentials=False,
)


def _ensure_ready():
    """Return a ready engine, lazily loading it if warm-up was skipped/failed."""
    if not _engine.ready:
        loader = getattr(_engine, "load", None)
        if loader is not None:
            try:
                loader()
            except Exception as exc:  # noqa: BLE001
                logger.exception("lazy model load failed")
                raise HTTPException(
                    status_code=503,
                    detail="Face engine not available (model load failed)",
                ) from exc
    return _engine


# ── auth ─────────────────────────────────────────────────────────────────────
def _require_api_key(x_api_key: str | None = Header(default=None)) -> None:
    """Constant-time check of the shared API key (skipped when unset)."""
    expected = settings.FACE_AI_API_KEY
    if not expected:
        return  # auth disabled (local/dev)
    # hmac.compare_digest avoids the timing side-channel of `!=` (which returns
    # on the first differing byte, leaking the key length/prefix to an attacker).
    if not x_api_key or not hmac.compare_digest(x_api_key, expected):
        raise HTTPException(status_code=401, detail="Invalid or missing API key")


_UPLOAD_CHUNK_BYTES = 64 * 1024


async def _read_upload_bounded(upload: UploadFile, max_bytes: int) -> bytes:
    """Read an uploaded image in chunks, aborting immediately above `max_bytes`."""
    chunks: list[bytes] = []
    total = 0
    while True:
        chunk = await upload.read(_UPLOAD_CHUNK_BYTES)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            raise HTTPException(
                status_code=413,
                detail=f"Image upload exceeds {max_bytes // (1024 * 1024)} MB limit",
            )
        chunks.append(chunk)
    return b"".join(chunks)


# ── routes ───────────────────────────────────────────────────────────────────
@app.get("/")
def root():
    """Root endpoint welcoming user and pointing to documentation/health probes."""
    return {
        "service": settings.SERVICE_NAME,
        "status": "ok",
        "docs": "/docs",
        "health": "/health",
        "version": "/version",
    }


@app.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(
        status="ok",
        engine=settings.FACE_ENGINE,
        model=settings.FACE_MODEL,
        ready=_engine.ready,
    )


@app.get("/version", response_model=VersionResponse)
def version() -> VersionResponse:
    return VersionResponse(
        service=settings.SERVICE_NAME,
        version=settings.SERVICE_VERSION,
        engine=settings.FACE_ENGINE,
        model=settings.FACE_MODEL,
        detector=settings.FACE_DETECTOR,
        embedding_dim=_engine.embedding_dim,
    )


@app.post("/enroll-face", response_model=EmbedResponse, dependencies=[Depends(_require_api_key)])
@limiter.limit(settings.FACE_AI_RATE_ENROLL)
async def enroll_face(
    request: Request,
    file: UploadFile = File(..., description="Reference face photo"),
):
    """Strict-gate embedding for enrolment (rejects blurry/side/multiple/small)."""
    image_bytes = await _read_upload_bounded(file, settings.MAX_UPLOAD_BYTES)
    if not image_bytes:
        raise HTTPException(status_code=400, detail="Empty image upload")
    engine = _ensure_ready()
    try:
        # embed() is CPU-heavy and synchronous — run it in the threadpool so it
        # doesn't block the event loop and stall other concurrent requests.
        embedding = await run_in_threadpool(engine.embed, image_bytes, True)
    except FaceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)
    return EmbedResponse(
        embedding=embedding,
        dim=len(embedding),
        engine=settings.FACE_ENGINE,
        model=settings.FACE_MODEL,
    )


@app.post("/verify-face", response_model=VerifyResponse, dependencies=[Depends(_require_api_key)])
@limiter.limit(settings.FACE_AI_RATE_VERIFY)
async def verify_face(
    request: Request,
    file: UploadFile = File(..., description="Live-captured selfie"),
    frames: list[UploadFile] | None = File(
        None, description="Optional liveness burst: extra frames ~400 ms apart"
    ),
):
    """Liveness + probe embedding for a check-in.

    The 1:N match against enrolled templates is done by the CALLER (the backend),
    so the enrolled gallery never leaves the HR database. This endpoint returns
    the probe embedding plus the liveness flag; the backend runs the cosine.
    Extra `frames` (capped) feed the micro-movement/blink liveness analysis.
    """
    image_bytes = await _read_upload_bounded(file, settings.MAX_UPLOAD_BYTES)
    if not image_bytes:
        raise HTTPException(status_code=400, detail="Empty image upload")
    extra_frames = [
        await _read_upload_bounded(f, settings.MAX_UPLOAD_BYTES) for f in (frames or [])[:4]
    ]
    extra_frames = [f for f in extra_frames if f]
    engine = _ensure_ready()
    try:
        # Offload the CPU-heavy model calls to the threadpool (see enroll_face).
        liveness = await run_in_threadpool(engine.verify_liveness, image_bytes, extra_frames)
        embedding = await run_in_threadpool(engine.embed, image_bytes, False)
    except FaceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message)
    return VerifyResponse(
        embedding=embedding,
        dim=len(embedding),
        liveness=liveness,
        engine=settings.FACE_ENGINE,
        model=settings.FACE_MODEL,
    )
