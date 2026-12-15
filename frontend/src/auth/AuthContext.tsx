import {
  useCallback,
  useEffect,
  useState,
  type ReactNode,
} from "react";
import { useQueryClient } from "@tanstack/react-query";
import {
  clearStoredTokens,
  getStoredTokens,
  setStoredTokens,
} from "../api/authStorage";
import { apiRequest, setOnUnauthorized } from "../api/client";
import type { TokenResponse, UserResponse } from "../api/types";
import { AuthContext } from "./useAuth";

export function AuthProvider({ children }: { children: ReactNode }) {
  const queryClient = useQueryClient();
  const [user, setUser] = useState<UserResponse | null>(null);
  const [isLoading, setIsLoading] = useState<boolean>(() => Boolean(getStoredTokens()));

  useEffect(() => {
    setOnUnauthorized(() => {
      setUser(null);
      queryClient.clear();
    });
    return () => setOnUnauthorized(null);
  }, [queryClient]);

  useEffect(() => {
    const tokens = getStoredTokens();
    if (!tokens) {
      return;
    }

    let cancelled = false;
    apiRequest<UserResponse>("/api/v1/users/me")
      .then((me) => {
        if (!cancelled) setUser(me);
      })
      .catch(() => {
        if (!cancelled) {
          clearStoredTokens();
          setUser(null);
        }
      })
      .finally(() => {
        if (!cancelled) setIsLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, []);

  const login = useCallback(async (email: string, password: string) => {
    const tokens = await apiRequest<TokenResponse>("/api/v1/auth/login", {
      method: "POST",
      auth: false,
      retryOnUnauthorized: false,
      body: JSON.stringify({ email, password }),
    });
    setStoredTokens({
      accessToken: tokens.access_token,
      refreshToken: tokens.refresh_token,
    });
    const me = await apiRequest<UserResponse>("/api/v1/users/me");
    setUser(me);
  }, []);

  const register = useCallback(
    async (email: string, fullName: string, password: string) => {
      await apiRequest<UserResponse>("/api/v1/users/", {
        method: "POST",
        auth: false,
        retryOnUnauthorized: false,
        body: JSON.stringify({
          email,
          full_name: fullName,
          password,
        }),
      });
      await login(email, password);
    },
    [login],
  );

  const logout = useCallback(async () => {
    const tokens = getStoredTokens();
    if (tokens) {
      try {
        await apiRequest<void>("/api/v1/auth/logout", {
          method: "POST",
          auth: false,
          retryOnUnauthorized: false,
          body: JSON.stringify({ refresh_token: tokens.refreshToken }),
        });
      } catch {
        // Clear local state even if server logout fails
      }
    }
    clearStoredTokens();
    setUser(null);
    queryClient.clear();
  }, [queryClient]);

  const refreshUser = useCallback(async () => {
    const me = await apiRequest<UserResponse>("/api/v1/users/me");
    setUser(me);
  }, []);

  return (
    <AuthContext.Provider value={{ user, isLoading, login, register, logout, refreshUser }}>
      {children}
    </AuthContext.Provider>
  );
}
