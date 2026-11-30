import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { clearStoredTokens, getStoredTokens, setStoredTokens } from "./authStorage";
import { ApiError, apiRequest, setOnUnauthorized } from "./client";

describe("apiRequest and refresh flow", () => {
  beforeEach(() => {
    clearStoredTokens();
    setOnUnauthorized(null);
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("shares a single refresh call across parallel 401 responses", async () => {
    setStoredTokens({ accessToken: "expired-access", refreshToken: "old-refresh" });

    let refreshCalls = 0;
    const fetchMock = vi.spyOn(globalThis, "fetch").mockImplementation(async (input, init) => {
      const url = String(input);
      if (url.endsWith("/api/v1/auth/refresh")) {
        refreshCalls += 1;
        return new Response(
          JSON.stringify({
            access_token: "fresh-access",
            refresh_token: "fresh-refresh",
            token_type: "bearer",
          }),
          { status: 200 },
        );
      }

      const headers = new Headers(init?.headers);
      if (headers.get("Authorization") === "Bearer expired-access") {
        return new Response(JSON.stringify({ detail: "Expired" }), { status: 401 });
      }
      if (headers.get("Authorization") === "Bearer fresh-access") {
        return new Response(JSON.stringify({ ok: url }), { status: 200 });
      }
      return new Response(null, { status: 500 });
    });

    const [a, b] = await Promise.all([
      apiRequest<{ ok: string }>("/api/v1/a"),
      apiRequest<{ ok: string }>("/api/v1/b"),
    ]);

    expect(refreshCalls).toBe(1);
    expect(a.ok).toContain("/api/v1/a");
    expect(b.ok).toContain("/api/v1/b");
    expect(getStoredTokens()).toEqual({
      accessToken: "fresh-access",
      refreshToken: "fresh-refresh",
    });
    expect(fetchMock).toHaveBeenCalled();
  });

  it("clears tokens and triggers onUnauthorized when refresh fails", async () => {
    setStoredTokens({ accessToken: "expired", refreshToken: "bad-refresh" });
    const onUnauthorized = vi.fn();
    setOnUnauthorized(onUnauthorized);

    vi.spyOn(globalThis, "fetch").mockResolvedValue(
      new Response(JSON.stringify({ detail: "Invalid or expired refresh token" }), {
        status: 401,
      }),
    );

    await expect(apiRequest("/api/v1/users/me")).rejects.toBeInstanceOf(ApiError);
    expect(getStoredTokens()).toBeNull();
    expect(onUnauthorized).toHaveBeenCalledTimes(1);
  });
});
