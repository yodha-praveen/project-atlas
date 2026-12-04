import {
  clearStoredTokens,
  getStoredTokens,
  setStoredTokens,
} from "./authStorage";
import type { TokenResponse } from "./types";

export const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000";

export class ApiError extends Error {
  status: number;
  detail: string;

  constructor(status: number, detail: string) {
    super(detail);
    this.status = status;
    this.detail = detail;
  }
}

let inFlightRefresh: Promise<string | null> | null = null;
let onUnauthorizedCallback: (() => void) | null = null;

export function setOnUnauthorized(callback: (() => void) | null): void {
  onUnauthorizedCallback = callback;
}

async function parseErrorDetail(response: Response): Promise<string> {
  try {
    const data = (await response.json()) as { detail?: unknown };
    if (typeof data?.detail === "string" && data.detail.trim()) {
      return data.detail;
    }
  } catch {
    // Non-JSON error body
  }
  return `Request failed (${response.status})`;
}

async function performRefresh(): Promise<string | null> {
  const tokens = getStoredTokens();
  if (!tokens) return null;

  const response = await fetch(`${API_BASE_URL}/api/v1/auth/refresh`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ refresh_token: tokens.refreshToken }),
  });

  if (!response.ok) {
    clearStoredTokens();
    onUnauthorizedCallback?.();
    return null;
  }

  const next = (await response.json()) as TokenResponse;
  setStoredTokens({
    accessToken: next.access_token,
    refreshToken: next.refresh_token,
  });
  return next.access_token;
}

export function refreshAccessToken(): Promise<string | null> {
  if (!inFlightRefresh) {
    inFlightRefresh = performRefresh().finally(() => {
      inFlightRefresh = null;
    });
  }
  return inFlightRefresh;
}

interface RequestOptions extends RequestInit {
  auth?: boolean;
  retryOnUnauthorized?: boolean;
}

export async function apiRequest<T>(
  path: string,
  options: RequestOptions = {},
): Promise<T> {
  const { auth = true, retryOnUnauthorized = true, headers, ...rest } = options;
  const requestHeaders = new Headers(headers);

  if (rest.body && !(rest.body instanceof FormData) && !requestHeaders.has("Content-Type")) {
    requestHeaders.set("Content-Type", "application/json");
  }

  if (auth) {
    const tokens = getStoredTokens();
    if (tokens) {
      requestHeaders.set("Authorization", `Bearer ${tokens.accessToken}`);
    }
  }

  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...rest,
    headers: requestHeaders,
  });

  if (response.status === 401 && auth && retryOnUnauthorized) {
    const newAccessToken = await refreshAccessToken();
    if (newAccessToken) {
      const retryHeaders = new Headers(requestHeaders);
      retryHeaders.set("Authorization", `Bearer ${newAccessToken}`);
      const retried = await fetch(`${API_BASE_URL}${path}`, {
        ...rest,
        headers: retryHeaders,
      });
      if (retried.ok) {
        if (retried.status === 204) return undefined as T;
        return (await retried.json()) as T;
      }
      throw new ApiError(retried.status, await parseErrorDetail(retried));
    }
  }

  if (!response.ok) {
    throw new ApiError(response.status, await parseErrorDetail(response));
  }

  if (response.status === 204) {
    return undefined as T;
  }

  return (await response.json()) as T;
}
