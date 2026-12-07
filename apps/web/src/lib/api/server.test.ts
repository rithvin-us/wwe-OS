import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

const cookieJar = new Map<string, string>();

vi.mock("server-only", () => ({}));
vi.mock("next/headers", () => ({
  cookies: async () => ({
    get: (name: string) => (cookieJar.has(name) ? { value: cookieJar.get(name) } : undefined),
  }),
}));

const { djangoFetch, internalApiUrl } = await import("@/lib/api/server");
const { proxyToDjango, isValidResourceId } = await import("@/lib/api/proxy");
const { ApiRequestError, isAuthError } = await import("@/lib/api/envelope");

const fetchMock = vi.fn<typeof fetch>();

function reply(status: number, body: string, headers: Record<string, string> = {}): Response {
  return new Response(status === 204 ? null : body, { status, headers });
}

beforeEach(() => {
  cookieJar.clear();
  fetchMock.mockReset();
  vi.stubGlobal("fetch", fetchMock);
  vi.stubEnv("INTERNAL_API_URL", "http://django.test//");
});

afterEach(() => {
  vi.unstubAllGlobals();
  vi.unstubAllEnvs();
});

describe("internalApiUrl", () => {
  it("drops trailing slashes", () => {
    expect(internalApiUrl()).toBe("http://django.test");
  });
});

describe("djangoFetch", () => {
  it("sends the session token and unwraps the envelope", async () => {
    cookieJar.set("access_token", "tok");
    fetchMock.mockResolvedValue(reply(200, JSON.stringify({ success: true, data: { n: 1 } })));

    await expect(djangoFetch("/api/v1/x/")).resolves.toEqual({ n: 1 });

    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe("http://django.test/api/v1/x/");
    const headers = new Headers(init?.headers);
    expect(headers.get("Authorization")).toBe("Bearer tok");
    expect(headers.get("Content-Type")).toBe("application/json");
  });

  it("leaves Content-Type to fetch for uploads", async () => {
    fetchMock.mockResolvedValue(reply(201, JSON.stringify({ success: true, data: null })));
    await djangoFetch("/api/v1/upload/", { method: "POST", body: new FormData() });
    expect(new Headers(fetchMock.mock.calls[0][1]?.headers).has("Content-Type")).toBe(false);
  });

  it("treats 204 and an empty body as no data", async () => {
    fetchMock.mockResolvedValueOnce(reply(204, ""));
    await expect(djangoFetch("/a/")).resolves.toBeNull();
    fetchMock.mockResolvedValueOnce(reply(200, "  "));
    await expect(djangoFetch("/a/")).resolves.toBeNull();
  });

  it("throws the platform's error with its status and code", async () => {
    fetchMock.mockResolvedValue(
      reply(
        422,
        JSON.stringify({
          success: false,
          error: { code: "validation_error", message: "Bad total.", details: {} },
        }),
      ),
    );
    const error = await djangoFetch("/a/").catch((error_: unknown) => error_);
    expect(error).toBeInstanceOf(ApiRequestError);
    expect(error).toMatchObject({ status: 422, code: "validation_error", message: "Bad total." });
    expect(isAuthError(error)).toBe(false);
  });

  it("maps a non-JSON 401 to an auth error", async () => {
    fetchMock.mockResolvedValue(reply(401, "<html>"));
    const error = await djangoFetch("/a/").catch((error_: unknown) => error_);
    expect(error).toMatchObject({ code: "not_authenticated" });
    expect(isAuthError(error)).toBe(true);
  });

  it("maps a network failure to 503", async () => {
    fetchMock.mockRejectedValue(new TypeError("fetch failed"));
    await expect(djangoFetch("/a/")).rejects.toMatchObject({
      status: 503,
      code: "service_unavailable",
    });
  });
});

describe("proxyToDjango", () => {
  it("refuses without a session when auth is required, before calling Django", async () => {
    const response = await proxyToDjango("/a/", {}, { requireAuth: true });
    expect(response.status).toBe(401);
    expect(fetchMock).not.toHaveBeenCalled();
  });

  it("passes the status, body and download headers through", async () => {
    cookieJar.set("access_token", "tok");
    fetchMock.mockResolvedValue(
      reply(200, "%PDF", {
        "content-type": "application/pdf",
        "content-disposition": 'attachment; filename="a.pdf"',
        "set-cookie": "leak=1",
      }),
    );
    const response = await proxyToDjango("/file/");
    expect(response.status).toBe(200);
    expect(await response.text()).toBe("%PDF");
    expect(response.headers.get("content-type")).toBe("application/pdf");
    expect(response.headers.get("content-disposition")).toContain("a.pdf");
    expect(response.headers.get("set-cookie")).toBeNull();
  });

  it("answers 503 when Django is unreachable", async () => {
    fetchMock.mockRejectedValue(new TypeError("fetch failed"));
    expect((await proxyToDjango("/a/")).status).toBe(503);
  });
});

describe("isValidResourceId", () => {
  it.each(["9f1c2e4a-1b2c-4d5e-8f90-123456789abc", "42", "abc-DEF"])("accepts %s", (id) => {
    expect(isValidResourceId(id)).toBe(true);
  });

  it.each(["", "../etc", "a/b", "1?x=2", "x".repeat(65), "g"])("refuses %s", (id) => {
    expect(isValidResourceId(id)).toBe(false);
  });
});
