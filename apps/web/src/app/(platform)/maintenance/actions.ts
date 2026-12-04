"use server";

import { djangoFetch } from "@/lib/api/server";

const SECRET_KEY_SUFFIXES = ["_api_key", "_secret", "_token", "_password"];

/** Keys that would write to an object's prototype instead of the object. */
const FORBIDDEN_KEYS = new Set(["__proto__", "constructor", "prototype"]);

function stripSecretKeys(obj: Record<string, unknown>): Record<string, unknown> {
  // A null-prototype object plus the key guard: a submitted "__proto__" key
  // can never reach Object.prototype, even if the guard is ever loosened.
  const cleaned: Record<string, unknown> = Object.create(null);
  for (const [k, v] of Object.entries(obj)) {
    const lower = k.toLowerCase();
    if (FORBIDDEN_KEYS.has(lower)) continue;
    if (SECRET_KEY_SUFFIXES.some((suffix) => lower.endsWith(suffix))) {
      continue;
    }
    cleaned[k] = v;
  }
  return cleaned;
}

export async function updateTenantConfigAction(data: { config: Record<string, unknown> }) {
  try {
    const res = await djangoFetch<unknown>("/api/v1/tenancy/current/", {
      method: "PATCH",
      body: JSON.stringify({ config: stripSecretKeys(data.config) }),
    });
    return { success: true, data: res };
  } catch (err: unknown) {
    return {
      success: false,
      error: err instanceof Error ? err.message : "Failed to update configuration",
    };
  }
}
