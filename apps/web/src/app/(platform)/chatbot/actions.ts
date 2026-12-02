"use server";

import { revalidatePath } from "next/cache";

import { ApiRequestError } from "@/lib/api/envelope";
import { djangoFetch } from "@/lib/api/server";

export interface AIPreferences {
  season_mode: string;
  custom_rules: string;
  model: string;
  temperature: number;
  auto_email_drafts: boolean;
  auto_file_inspection: boolean;
  anomaly_detection: boolean;
}

export async function saveAssistantPreferencesAction(
  preferences: AIPreferences,
): Promise<{ ok: boolean; message: string }> {
  try {
    const current = await djangoFetch<{ config?: Record<string, unknown> }>(
      "/api/v1/tenancy/current/",
    );
    const nextConfig = {
      ...(current.config ?? {}),
      ai_preferences: preferences,
    };
    await djangoFetch("/api/v1/tenancy/current/", {
      method: "PATCH",
      body: JSON.stringify({ config: nextConfig }),
    });
    revalidatePath("/chatbot");
    return { ok: true, message: "Assistant preferences saved." };
  } catch (error) {
    const message =
      error instanceof ApiRequestError ? error.message : "Failed to save assistant preferences.";
    return { ok: false, message };
  }
}
