"use server";

import { revalidatePath } from "next/cache";

import { ApiRequestError } from "@/lib/api/envelope";
import { djangoFetch, internalApiUrl } from "@/lib/api/server";
import { enterSampleSession, leaveSampleSession } from "@/lib/auth/sample-session";

export interface ActionResult {
  ok: boolean;
  message: string;
}

export async function updateProfileAction(input: {
  phone: string;
  timezone: string;
  language: string;
}): Promise<ActionResult> {
  try {
    await djangoFetch("/api/v1/users/me/profile/", {
      method: "PATCH",
      body: JSON.stringify(input),
    });
    revalidatePath("/settings");
    return { ok: true, message: "Profile saved." };
  } catch (error) {
    return { ok: false, message: message(error) };
  }
}

export async function saveCompanyAction(
  basics: { name: string; currency: string; timezone: string },
  profile: {
    legal_name: string;
    registration_number: string;
    contact_email: string;
    phone: string;
    address_line1: string;
    address_line2: string;
    city: string;
    state: string;
    postal_code: string;
    country: string;
  },
): Promise<ActionResult> {
  try {
    await djangoFetch("/api/v1/tenancy/current/", {
      method: "PATCH",
      body: JSON.stringify(basics),
    });
    await djangoFetch("/api/v1/tenancy/company-profile/", {
      method: "PATCH",
      body: JSON.stringify(profile),
    });
    revalidatePath("/settings");
    return { ok: true, message: "Company details saved." };
  } catch (error) {
    return { ok: false, message: message(error) };
  }
}

export async function updateImpactBaselineAction(input: {
  bill_minutes: number | null;
  invoice_minutes: number | null;
  attendance_minutes: number | null;
  payroll_minutes: number | null;
}): Promise<ActionResult> {
  try {
    await djangoFetch("/api/v1/impact/baseline/", {
      method: "PATCH",
      body: JSON.stringify(input),
    });
    revalidatePath("/settings");
    revalidatePath("/");
    return { ok: true, message: "Manual time baseline saved." };
  } catch (error) {
    return { ok: false, message: message(error) };
  }
}

export async function changePasswordAction(input: {
  current_password: string;
  new_password: string;
}): Promise<ActionResult> {
  try {
    await djangoFetch("/api/v1/auth/password/change/", {
      method: "POST",
      body: JSON.stringify(input),
    });
    return {
      ok: true,
      message: "Password changed. You may need to sign in again on other devices.",
    };
  } catch (error) {
    return { ok: false, message: message(error) };
  }
}

export interface EmailIngestionSettingsPayload {
  enabled: boolean;
  allowedSenders: string[];
  autoClassifyBills: boolean;
}

export async function saveEmailIngestionAction(
  settings: EmailIngestionSettingsPayload,
): Promise<ActionResult> {
  try {
    const current = await djangoFetch<{ config?: Record<string, unknown> }>(
      "/api/v1/tenancy/current/",
    );
    const nextConfig = {
      ...(current.config ?? {}),
      email_ingestion: {
        enabled: settings.enabled,
        allowed_senders: settings.allowedSenders,
        auto_classify_bills: settings.autoClassifyBills,
      },
    };
    await djangoFetch("/api/v1/tenancy/current/", {
      method: "PATCH",
      body: JSON.stringify({ config: nextConfig }),
    });
    revalidatePath("/settings");
    return { ok: true, message: "Email ingestion settings saved." };
  } catch (error) {
    return { ok: false, message: message(error) };
  }
}

export async function testEmailIngestAction(sender?: string): Promise<ActionResult> {
  try {
    // Ensure caller is an authenticated platform user before using server webhook credentials.
    await djangoFetch("/api/v1/users/me/profile/");
  } catch (error) {
    return { ok: false, message: message(error) };
  }

  const serviceToken = process.env.INGESTION_SERVICE_TOKENS?.split(",")
    .map((entry) => entry.trim())
    .find((entry) => entry.startsWith("email-service:"))
    ?.slice("email-service:".length);
  if (!serviceToken) {
    return { ok: false, message: "INGESTION_SERVICE_TOKENS (email-service) is not configured." };
  }

  const samplePdfBase64 =
    "JVBERi0xLjQKJcOkw7zDtsOfCjEgMCBvYmoKPDwvTGVuZ3RoIDQ2Pj5zdHJlYW0KQlQKL0YxIDEyIFRmCjcwIDczMCBUZCAoV1dFIE9TIFRlc3QgRG9jdW1lbnQgQXR0YWNobWVudCkgVGoKRUQKZW5kc3RyZWFtCmVuZG9iaiB0cmFpbGVyCjw8L1Jvb3QgMSAwIFI+PgolJUVPRgo=";

  try {
    const res = await fetch(`${internalApiUrl()}/api/v1/documents/ingest/email/`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Service ${serviceToken}`,
      },
      body: JSON.stringify({
        sender: sender || "connection-test@wwe-os.local",
        subject: "WWE OS ingestion connection test",
        body: "Automated connection test sent from Settings. Safe to delete.",
        attachments: [
          {
            filename: "WWE-OS-connection-test.pdf",
            content_type: "application/pdf",
            content_b64: samplePdfBase64,
          },
        ],
      }),
      cache: "no-store",
    });
    const data = (await res.json().catch(() => null)) as {
      success?: boolean;
      message?: string;
      detail?: string;
    } | null;
    if (res.ok && data?.success) {
      return {
        ok: true,
        message: "Email Webhook Test Passed! Attachment saved to Document Management (DMS).",
      };
    }
    return {
      ok: false,
      message: data?.detail || data?.message || `Email webhook returned HTTP ${res.status}.`,
    };
  } catch {
    return { ok: false, message: "Network error testing email ingestion endpoint." };
  }
}

function message(error: unknown): string {
  if (error instanceof ApiRequestError) {
    return error.message;
  }
  return "Something went wrong. Try again.";
}

/** Settings "Sample data" switch (see `lib/auth/sample-session.ts`). */
export async function setSampleDataAction(on: boolean): Promise<ActionResult> {
  try {
    if (on) {
      await enterSampleSession();
    } else {
      await leaveSampleSession();
    }
    revalidatePath("/", "layout");
    return {
      ok: true,
      message: on ? "Showing sample data." : "Back to your company's records.",
    };
  } catch (error) {
    return { ok: false, message: message(error) };
  }
}
