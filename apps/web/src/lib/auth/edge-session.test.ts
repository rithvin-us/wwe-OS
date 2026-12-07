import { exportSPKI, generateKeyPair, SignJWT } from "jose";
import { beforeAll, describe, expect, it } from "vitest";

import { checkSession } from "@/lib/auth/edge-session";

type KeyPair = Awaited<ReturnType<typeof generateKeyPair>>;

let pair: KeyPair;
let other: KeyPair;
let publicPem: string;

async function token(
  keys: KeyPair,
  tokenType: "access" | "refresh",
  expiresIn: string | number = "15m",
): Promise<string> {
  return new SignJWT({ token_type: tokenType, user_id: "u1" })
    .setProtectedHeader({ alg: "RS256" })
    .setIssuedAt()
    .setExpirationTime(expiresIn)
    .sign(keys.privateKey);
}

beforeAll(async () => {
  pair = await generateKeyPair("RS256", { extractable: true });
  other = await generateKeyPair("RS256", { extractable: true });
  publicPem = await exportSPKI(pair.publicKey);
});

describe("checkSession with a public key", () => {
  it("accepts a valid access token", async () => {
    expect(await checkSession({ access: await token(pair, "access") }, publicPem)).toBe("valid");
  });

  it(String.raw`accepts the key stored on one line with literal \n`, async () => {
    const oneLine = publicPem.replaceAll("\n", String.raw`\n`);
    expect(await checkSession({ access: await token(pair, "access") }, oneLine)).toBe("valid");
  });

  it("lets an expired access token through when the refresh token is valid", async () => {
    const expired = await token(pair, "access", Math.floor(Date.now() / 1000) - 60);
    const refresh = await token(pair, "refresh", "7d");
    expect(await checkSession({ access: expired, refresh }, publicPem)).toBe("refreshable");
  });

  it("rejects tokens signed by another key", async () => {
    const forged = { access: await token(other, "access"), refresh: await token(other, "refresh") };
    expect(await checkSession(forged, publicPem)).toBe("none");
  });

  it("rejects a refresh token presented as the access token", async () => {
    expect(await checkSession({ access: await token(pair, "refresh") }, publicPem)).toBe("none");
  });

  it("rejects garbage and missing cookies", async () => {
    expect(await checkSession({ access: "not-a-jwt", refresh: "x.y.z" }, publicPem)).toBe("none");
    expect(await checkSession({}, publicPem)).toBe("none");
  });

  it("fails closed on a malformed key", async () => {
    expect(await checkSession({ access: await token(pair, "access") }, "not a key")).toBe("none");
  });
});

describe("checkSession without a public key", () => {
  it("falls back to checking the cookies exist", async () => {
    expect(await checkSession({ access: "anything" }, "")).toBe("valid");
    expect(await checkSession({ refresh: "anything" }, "")).toBe("refreshable");
    expect(await checkSession({}, "")).toBe("none");
  });
});
