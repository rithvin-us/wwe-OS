import "server-only";

import { cookies } from "next/headers";

import { ACCESS_COOKIE, REFRESH_COOKIE, djangoFetch, internalApiUrl } from "@/lib/api/server";

/**
 * The Settings "Sample data" switch. Turning it on signs the browser in as
 * the sample company's own user (`/api/v1/tenancy/sample/`, platform
 * `tenancy.sample`), so every page reads real API data from a company that
 * holds only made-up records. The operator's real refresh token waits in
 * its own httpOnly cookie; turning the switch off puts it back. Real records
 * are never read or written while the switch is on.
 */
export const PARKED_REFRESH_COOKIE = "parked_refresh_token";

interface TokenPair {
  access: string;
  refresh: string;
}

const secure = process.env.NODE_ENV === "production";

function secondsLeft(jwt: string): number {
  try {
    const payload = JSON.parse(
      Buffer.from(jwt.split(".")[1] ?? "", "base64url").toString("utf8"),
    ) as { exp?: number };
    return payload.exp ? Math.max(0, payload.exp - Math.floor(Date.now() / 1000)) : 0;
  } catch {
    return 0;
  }
}

async function setSession(tokens: TokenPair): Promise<void> {
  const store = await cookies();
  const base = { httpOnly: true, secure, sameSite: "lax" as const, path: "/" };
  store.set(ACCESS_COOKIE, tokens.access, { ...base, maxAge: 60 * 15 });
  store.set(REFRESH_COOKIE, tokens.refresh, { ...base, maxAge: secondsLeft(tokens.refresh) });
}

/** True while the sample company is open in this browser. */
export async function isSampleSession(): Promise<boolean> {
  return (await cookies()).has(PARKED_REFRESH_COOKIE);
}

export async function enterSampleSession(): Promise<void> {
  const store = await cookies();
  const real = store.get(REFRESH_COOKIE)?.value;
  if (!real || store.has(PARKED_REFRESH_COOKIE)) {
    return;
  }
  const tokens = await djangoFetch<TokenPair>("/api/v1/tenancy/sample/", { method: "POST" });
  store.set(PARKED_REFRESH_COOKIE, real, {
    httpOnly: true,
    secure,
    sameSite: "lax",
    path: "/",
    maxAge: secondsLeft(real),
  });
  await setSession(tokens);
}

/**
 * Back to the real company: end the sample session and trade the parked
 * refresh token for a fresh pair (Django rotates refresh tokens). If the
 * parked token has expired, both sessions are cleared and the proxy sends
 * the browser to sign in again.
 */
export async function leaveSampleSession(): Promise<void> {
  const store = await cookies();
  const parked = store.get(PARKED_REFRESH_COOKIE)?.value;
  const sample = store.get(REFRESH_COOKIE)?.value;
  store.delete(PARKED_REFRESH_COOKIE);
  if (sample) {
    await post("/api/v1/auth/logout/", { refresh: sample }).catch(() => null);
  }
  const fresh = parked ? await post("/api/v1/auth/refresh/", { refresh: parked }) : null;
  if (fresh?.success && fresh.data) {
    await setSession(fresh.data);
  } else {
    store.delete(ACCESS_COOKIE);
    store.delete(REFRESH_COOKIE);
  }
}

/** Signing out while the switch is on also ends the parked real session. */
export async function discardParkedSession(): Promise<string | undefined> {
  const store = await cookies();
  const parked = store.get(PARKED_REFRESH_COOKIE)?.value;
  store.delete(PARKED_REFRESH_COOKIE);
  return parked;
}

async function post(
  path: string,
  body: Record<string, string>,
): Promise<{ success: boolean; data?: TokenPair } | null> {
  const response = await fetch(`${internalApiUrl()}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
    cache: "no-store",
  });
  return (await response.json().catch(() => null)) as { success: boolean; data?: TokenPair } | null;
}
