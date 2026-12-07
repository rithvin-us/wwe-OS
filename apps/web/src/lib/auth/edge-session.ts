import { importSPKI, jwtVerify } from "jose";
import type { CryptoKey } from "jose";

/**
 * Edge check of the session cookies.
 *
 * With `JWT_PUBLIC_KEY` set (the backend signs RS256 with `JWT_PRIVATE_KEY`),
 * a token only counts when its signature and expiry verify against the
 * public key. The web app never holds a key that can mint tokens.
 *
 * Without `JWT_PUBLIC_KEY` (local dev, or before the keys are rolled out) it
 * falls back to the old optimistic check: a cookie is present.
 *
 * Either way Django still authorizes every API call; this only decides
 * whether to show a page or send the visitor to /login.
 */

export type SessionVerdict =
  /** A valid access token. */
  | "valid"
  /** Access token missing or expired, refresh token valid: the page loads and
   * `SessionRefresh` renews the access token. */
  | "refreshable"
  /** Nothing usable: go to /login. */
  | "none";

interface SessionCookies {
  access?: string;
  refresh?: string;
}

let cachedKey: { pem: string; key: Promise<CryptoKey> } | null = null;

function publicKey(pem: string): Promise<CryptoKey> {
  if (cachedKey?.pem !== pem) {
    // Env files keep the PEM on one line with literal "\n".
    cachedKey = { pem, key: importSPKI(pem.replaceAll(String.raw`\n`, "\n"), "RS256") };
  }
  return cachedKey.key;
}

async function verifies(
  token: string | undefined,
  tokenType: "access" | "refresh",
  key: CryptoKey,
): Promise<boolean> {
  if (!token) {
    return false;
  }
  try {
    const { payload } = await jwtVerify(token, key, { algorithms: ["RS256"] });
    return payload.token_type === tokenType;
  } catch {
    return false;
  }
}

export async function checkSession(
  cookies: SessionCookies,
  publicKeyPem: string | undefined = process.env.JWT_PUBLIC_KEY,
): Promise<SessionVerdict> {
  if (!publicKeyPem) {
    if (cookies.access) {
      return "valid";
    }
    return cookies.refresh ? "refreshable" : "none";
  }
  let key: CryptoKey;
  try {
    key = await publicKey(publicKeyPem);
  } catch {
    // A malformed key is a configuration error; fail closed.
    return "none";
  }
  if (await verifies(cookies.access, "access", key)) {
    return "valid";
  }
  if (await verifies(cookies.refresh, "refresh", key)) {
    return "refreshable";
  }
  return "none";
}
