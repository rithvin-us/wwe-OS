import "server-only";

import { cookies } from "next/headers";

import { ApiRequestError } from "@/lib/api/envelope";
import type { ApiEnvelope, ApiSuccess } from "@/lib/api/envelope";

/**
 * Server-only access to the Django platform API. The browser never calls
 * Django directly and never sees a token — only this Next.js server does,
 * via an httpOnly cookie set by the /api/auth/* route handlers. Server
 * Components, Server Actions, and Route Handlers all go through this file.
 */

export const ACCESS_COOKIE = "access_token";
export const REFRESH_COOKIE = "refresh_token";

export function internalApiUrl(): string {
  const url =
    process.env.INTERNAL_API_URL ??
    process.env.NEXT_PUBLIC_API_URL ??
    process.env.API_URL ??
    "http://localhost:8000";
  let trimmed = url;
  while (trimmed.endsWith("/")) {
    trimmed = trimmed.slice(0, -1);
  }
  return trimmed;
}

export async function getAccessToken(): Promise<string | null> {
  const store = await cookies();
  return store.get(ACCESS_COOKIE)?.value ?? null;
}

export async function isAuthenticated(): Promise<boolean> {
  return (await getAccessToken()) !== null;
}

async function fetchEnvelope<T>(path: string, init: RequestInit = {}): Promise<ApiSuccess<T>> {
  const token = await getAccessToken();
  const headers = new Headers(init.headers);
  if (!(init.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }

  let response: Response;
  try {
    response = await fetch(`${internalApiUrl()}${path}`, {
      ...init,
      headers,
      cache: "no-store",
    });
  } catch (error: unknown) {
    throw new ApiRequestError(503, {
      code: "service_unavailable",
      message: "Unable to connect to platform API server. Please ensure the backend is running.",
      details: error instanceof Error ? error.message : String(error),
    });
  }

  if (response.status === 204) {
    return { success: true, data: null as T };
  }

  const text = await response.text();
  if (response.ok && !text.trim()) {
    return { success: true, data: null as T };
  }

  let envelope: ApiEnvelope<T>;
  try {
    envelope = JSON.parse(text) as ApiEnvelope<T>;
  } catch {
    const status = response.status;
    const code =
      status === 404
        ? "not_found"
        : status === 401
          ? "not_authenticated"
          : status === 403
            ? "permission_denied"
            : "invalid_response";
    const msg =
      status === 404
        ? `The requested API endpoint was not found (${path}).`
        : status === 403
          ? "You do not have permission to perform this action."
          : status === 401
            ? "Authentication credentials were not provided."
            : `Backend returned non-JSON response (${status}): ${text.slice(0, 150)}`;

    throw new ApiRequestError(status, {
      code,
      message: msg,
      details: text,
    });
  }

  if (!envelope.success) {
    throw new ApiRequestError(response.status, envelope.error);
  }
  return envelope;
}

/**
 * Call the Django API with the current session's access token attached.
 * Unwraps the `{success, data}` / `{success, error}` envelope; throws
 * `ApiRequestError` on failure so callers can branch on `.status`/`.code`
 * (see `isAuthError`) instead of re-parsing the envelope everywhere.
 */
export async function djangoFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const envelope = await fetchEnvelope<T>(path, init);
  return envelope.data;
}

/**
 * Same as `djangoFetch`, but keeps the pagination `meta` (count/page/pages)
 * that `StandardResultsSetPagination` puts alongside `data` — for list
 * endpoints a caller needs to paginate over, not just render as-is.
 */
export async function djangoFetchPage<T>(
  path: string,
  init: RequestInit = {},
): Promise<{ data: T; meta: NonNullable<ApiSuccess<T>["meta"]> }> {
  const envelope = await fetchEnvelope<T>(path, init);
  return {
    data: envelope.data,
    meta: envelope.meta ?? {
      count: 0,
      page: 1,
      pages: 1,
      page_size: 0,
      next: null,
      previous: null,
    },
  };
}
