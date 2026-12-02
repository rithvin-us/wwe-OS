"use server";

import { djangoFetch } from "@/lib/api/server";

const SECRET_KEY_SUFFIXES = ["_api_key", "_secret", "_token", "_password"];

function stripSecretKeys(obj: Record<string, unknown>): Record<string, unknown> {
  const cleaned: Record<string, unknown> = {};
  for (const [k, v] of Object.entries(obj)) {
    const lower = k.toLowerCase();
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
