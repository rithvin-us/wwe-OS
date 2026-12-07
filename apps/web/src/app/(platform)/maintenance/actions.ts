"use server";

import { djangoFetch } from "@/lib/api/server";

const SECRET_KEY_SUFFIXES = ["_api_key", "_secret", "_token", "_password"];

/** Keys that would write to an object's prototype instead of the object. */
const FORBIDDEN_KEYS = new Set(["__proto__", "constructor", "prototype"]);

function stripSecretKeys(obj: Record<string, unknown>): Record<string, unknown> {
  // Filter the entries, then build the result with Object.fromEntries, which
  // defines own properties and never assigns through a submitted key: a
  // "__proto__" key can never reach Object.prototype, even if the guard is
  // ever loosened.
  const kept = Object.entries(obj).filter(([k]) => {
    const lower = k.toLowerCase();
    if (FORBIDDEN_KEYS.has(lower)) {
      return false;
    }
    return !SECRET_KEY_SUFFIXES.some((suffix) => lower.endsWith(suffix));
  });
  return Object.fromEntries(kept);
}

export async function updateTenantConfigAction(data: { config: Record<string, unknown> }) {
  try {
    const res = await djangoFetch<unknown>("/api/v1/tenancy/current/", {
      method: "PATCH",
      body: JSON.stringify({ config: stripSecretKeys(data.config) }),
    });
    return { success: true, data: res };
  } catch (error: unknown) {
    return {
      success: false,
      error: error instanceof Error ? error.message : "Failed to update configuration",
    };
  }
}
