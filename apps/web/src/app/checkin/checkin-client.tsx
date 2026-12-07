"use client";

import { useEffect, useEffectEvent, useRef, useState } from "react";
import Link from "next/link";
import {
  MapPin,
  CheckCircle2,
  AlertCircle,
  RefreshCw,
  LogIn,
  LogOut,
  ShieldAlert,
} from "@bop/icons";

import { useFaceCapture } from "@/hooks/use-face-capture";

// Matches CheckInResponseSerializer (modules/hr/backend/serializers/checkin.py)
// field-for-field — the Route Handler forwards this object as-is on success.
interface CheckInResult {
  recognized: boolean;
  employee_id: string | null;
  employee_name: string | null;
  employee_code: string | null;
  decision: "auto_approved" | "flagged";
  direction: "in" | "out";
  shift: string;
  time: string;
  within_geofence: boolean;
  face_score: number;
  confidence: number;
  message: string;
}

// The app's existing status-chip signature (design-bible.md §"signature"):
// monospace, uppercase, 1px ring, tinted fill — reused here rather than
// invented fresh, so this page still reads as the same product.
function StatusChip({
  tone,
  children,
}: {
  tone: "success" | "warning" | "error";
  children: React.ReactNode;
}) {
  const toneClasses = {
    success: "bg-success/10 text-success ring-success/30",
    warning: "bg-warning/10 text-warning ring-warning/30",
    error: "bg-destructive/10 text-destructive ring-destructive/30",
  }[tone];
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full px-3 py-1 font-mono text-xs font-semibold tracking-[0.08em] uppercase ring-1 ${toneClasses}`}
    >
      {children}
    </span>
  );
}

function DetailRow({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-center justify-between border-b border-border py-2.5 last:border-b-0">
      <span className="font-mono text-[11px] tracking-[0.06em] text-muted-foreground uppercase">
        {label}
      </span>
      <span className="text-sm font-semibold text-foreground">{value}</span>
    </div>
  );
}

function formatShift(shift: string): string {
  if (!shift) {
    return "—";
  }
  return shift.replaceAll("_", " ").replaceAll(/\b\w/g, (c) => c.toUpperCase());
}

export function PublicMobileCheckIn() {
  const [scanning, setScanning] = useState(false);
  const [result, setResult] = useState<CheckInResult | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const videoRef = useRef<HTMLVideoElement | null>(null);
  const { cameraActive, geo, startCamera, stopCamera, captureBurst } = useFaceCapture(videoRef);

  const startOnMount = useEffectEvent(startCamera);
  const stopOnUnmount = useEffectEvent(stopCamera);
  useEffect(() => {
    void startOnMount();
    return () => {
      stopOnUnmount();
    };
  }, []);

  function reset() {
    setResult(null);
    setErrorMessage(null);
  }

  async function captureAndPunch() {
    if (!videoRef.current || !cameraActive) {
      setErrorMessage("Camera is not active. Please allow camera permissions.");
      return;
    }

    setScanning(true);
    setErrorMessage(null);
    setResult(null);

    const burst = await captureBurst();
    if (!burst) {
      setScanning(false);
      setErrorMessage("Failed to capture photo frame.");
      return;
    }

    const formData = new FormData();
    formData.append("file", burst.primary, "selfie.jpg");
    burst.frames.forEach((frame, i) => formData.append("frames", frame, `frame-${i}.jpg`));
    if (geo) {
      formData.append("lat", String(geo.lat));
      formData.append("lon", String(geo.lon));
      formData.append("accuracy", String(geo.accuracy));
    }

    try {
      const res = await fetch("/api/hr/attendance/checkin", {
        method: "POST",
        body: formData,
      });

      const data = await res.json();
      setScanning(false);

      if (res.ok) {
        // route.ts wraps the real payload as { ok: true, data: <checkin result> }.
        setResult(data.data as CheckInResult);
      } else {
        // The Route Handler's error field is `error`, not `message`/`detail` —
        // those never existed on this response shape, so every failure was
        // silently falling through to a generic fallback.
        setErrorMessage(data.error || "Check-in failed. Please try again.");
      }
    } catch (error) {
      setScanning(false);
      setErrorMessage(error instanceof Error ? error.message : "Network error during check-in.");
    }
  }

  const showResult = Boolean(result || errorMessage);

  return (
    <div className="min-h-screen bg-muted text-foreground flex flex-col items-center p-4 sm:p-6 font-sans">
      <main className="w-full max-w-md mx-auto space-y-4 py-6">
        <div className="space-y-1">
          <h1 className="text-2xl font-semibold tracking-tight text-foreground">
            Attendance check-in
          </h1>
          <p className="text-sm text-muted-foreground leading-relaxed">
            Face the camera and stay at the work site, then tap check-in. No login needed.
          </p>
        </div>

        {showResult ? (
          // Result REPLACES the camera view entirely, rather than sharing the
          // page with it — a banner squeezed above the viewfinder could end up
          // scrolled out of view on a short mobile screen with no way to tell
          // it had ever appeared. This can't be missed.
          <div className="rounded-2xl border border-border bg-card shadow-sm overflow-hidden">
            {result?.decision === "auto_approved" ? (
              <div className="p-6 text-center space-y-4">
                <div className="mx-auto flex size-14 items-center justify-center rounded-full bg-success/10">
                  <CheckCircle2 aria-hidden className="size-8 text-success" />
                </div>
                <div className="space-y-1">
                  <StatusChip tone="success">
                    {result.direction === "in" ? (
                      <LogIn className="size-3" />
                    ) : (
                      <LogOut className="size-3" />
                    )}
                    Checked {result.direction}
                  </StatusChip>
                  <p className="pt-2 text-xl font-semibold text-foreground">
                    {result.employee_name}
                  </p>
                  <p className="font-mono text-xs text-muted-foreground">{result.employee_code}</p>
                </div>
                <div className="rounded-xl bg-muted px-4 text-left">
                  <DetailRow label="Attendance" value="Marked" />
                  <DetailRow label="Direction" value={result.direction === "in" ? "In" : "Out"} />
                  <DetailRow label="Shift" value={formatShift(result.shift)} />
                  <DetailRow label="Time" value={result.time} />
                  <DetailRow label="Match confidence" value={`${result.confidence.toFixed(0)}%`} />
                </div>
              </div>
            ) : result?.recognized ? (
              // Identified, but flagged (liveness/geofence/marginal score) —
              // the punch was NOT recorded. Distinct from "no match at all":
              // this person is enrolled and needs to retry, not re-enroll.
              <div className="p-6 text-center space-y-4">
                <div className="mx-auto flex size-14 items-center justify-center rounded-full bg-warning/10">
                  <ShieldAlert className="size-8 text-warning" />
                </div>
                <div className="space-y-1">
                  <StatusChip tone="warning">Flagged for review</StatusChip>
                  <p className="pt-2 text-xl font-semibold text-foreground">
                    {result.employee_name}
                  </p>
                  <p className="font-mono text-xs text-muted-foreground">{result.employee_code}</p>
                </div>
                <div className="rounded-xl bg-muted px-4 text-left">
                  <DetailRow label="Attendance" value="Not recorded" />
                  <DetailRow label="Shift" value={formatShift(result.shift)} />
                  <DetailRow label="Match confidence" value={`${result.confidence.toFixed(0)}%`} />
                </div>
                <p className="text-sm text-warning leading-relaxed">{result.message}</p>
              </div>
            ) : (
              <div className="p-6 text-center space-y-4">
                <div className="mx-auto flex size-14 items-center justify-center rounded-full bg-destructive/10">
                  <AlertCircle className="size-8 text-destructive" />
                </div>
                <StatusChip tone="error">Not verified</StatusChip>
                <p className="text-sm text-foreground leading-relaxed">{errorMessage}</p>
              </div>
            )}

            <button
              type="button"
              onClick={reset}
              className="w-full border-t border-border py-3.5 text-sm font-semibold text-muted-foreground hover:bg-muted transition-colors cursor-pointer"
            >
              Scan again
            </button>
          </div>
        ) : (
          <>
            <div className="relative overflow-hidden rounded-2xl border border-border bg-muted shadow-sm aspect-[3/4] flex items-center justify-center">
              <video
                ref={videoRef}
                autoPlay
                playsInline
                muted
                className={`w-full h-full object-cover rounded-2xl ${cameraActive ? "block" : "hidden"}`}
                style={{ transform: "none" }}
              />

              {!cameraActive ? (
                <div className="flex flex-col items-center justify-center p-8 text-center text-muted-foreground space-y-3">
                  <p className="text-xs text-muted-foreground">Starting the camera…</p>
                  <button
                    type="button"
                    onClick={startCamera}
                    className="inline-flex min-h-11 items-center gap-1.5 rounded-lg border border-input bg-card px-4 py-2 text-sm font-medium text-foreground transition-colors hover:bg-accent focus-visible:ring-[3px] focus-visible:ring-ring focus-visible:outline-none cursor-pointer"
                  >
                    <RefreshCw aria-hidden className="size-4" /> Enable camera
                  </button>
                </div>
              ) : null}

              {scanning ? (
                <div className="absolute inset-0 bg-overlay-scrim/70 backdrop-blur-xs flex flex-col items-center justify-center text-overlay-ink space-y-2">
                  <RefreshCw aria-hidden className="size-8 animate-spin text-overlay-ink" />
                  <span className="text-sm font-semibold tracking-wide">
                    Hold still, checking in…
                  </span>
                </div>
              ) : null}
            </div>

            <button
              type="button"
              onClick={() => captureAndPunch()}
              disabled={scanning || !cameraActive}
              className="w-full py-3.5 px-4 rounded-xl bg-success hover:bg-success/90 active:scale-[0.99] disabled:opacity-50 disabled:cursor-not-allowed text-success-foreground font-semibold focus-visible:ring-[3px] focus-visible:ring-ring focus-visible:outline-none text-base flex items-center justify-center gap-2 shadow-sm transition cursor-pointer"
            >
              <MapPin className="size-5" />
              {scanning ? "Checking in…" : "Check in / out"}
            </button>
          </>
        )}

        <p className="text-center text-xs text-muted-foreground pt-1">
          Your photo is used only to verify identity and is not stored.{" "}
          <Link href="/privacy" className="underline hover:text-foreground">
            Privacy policy
          </Link>
        </p>
      </main>
    </div>
  );
}
