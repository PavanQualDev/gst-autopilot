"use client";

import { ThemeProvider } from "next-themes";
import { useEffect, useState } from "react";
import { Toaster } from "sonner";
import { api, setAccessToken, subscribeToken } from "@/lib/api";
import type { Me, TenantContext } from "@/lib/types";
import { AuthContext, type AuthState } from "@/lib/auth-context";

export function Providers({ children }: { children: React.ReactNode }) {
  const [token, setToken] = useState<string | null>(null);
  const [user, setUser] = useState<Me | null>(null);
  const [tenants, setTenants] = useState<TenantContext[]>([]);
  const [ready, setReady] = useState(false);

  useEffect(() => subscribeToken(setToken), []);

  async function loadSession(nextToken?: string) {
    if (nextToken) setAccessToken(nextToken);
    const me = await api<Me>("/auth/me");
    const workspaces = await api<TenantContext[]>("/auth/tenants");
    setUser(me);
    setTenants(workspaces);
    return me;
  }

  useEffect(() => {
    api<{ access_token: string; user: Me }>("/auth/refresh", { method: "POST" }, false)
      .then(async (body) => {
        setAccessToken(body.access_token);
        setUser(body.user);
        setTenants(await api<TenantContext[]>("/auth/tenants"));
      })
      .catch(() => {
        setAccessToken(null);
        setUser(null);
      })
      .finally(() => setReady(true));
  }, []);

  const value: AuthState = {
    token,
    user,
    tenants,
    ready,
    async login(email, password) {
      const body = await api<{ mfa_required: boolean; mfa_token?: string; access_token?: string; user?: Me }>(
        "/auth/login",
        { method: "POST", body: JSON.stringify({ email, password }) },
        false,
      );
      if (body.mfa_required) return { mfaToken: body.mfa_token ?? "" };
      setAccessToken(body.access_token ?? null);
      setUser(body.user ?? null);
      setTenants(await api<TenantContext[]>("/auth/tenants"));
      return {};
    },
    async completeMfa(mfaToken, code) {
      const body = await api<{ access_token: string; user: Me }>("/auth/mfa/verify", {
        method: "POST",
        body: JSON.stringify({ mfa_token: mfaToken, code }),
      }, false);
      setAccessToken(body.access_token);
      setUser(body.user);
      setTenants(await api<TenantContext[]>("/auth/tenants"));
    },
    async logout() {
      await api("/auth/logout", { method: "POST" }, false).catch(() => undefined);
      setAccessToken(null);
      setUser(null);
      setTenants([]);
    },
    async switchTenant(tenantId) {
      const body = await api<{ access_token: string; user: Me }>("/auth/switch-tenant", {
        method: "POST",
        body: JSON.stringify({ tenant_id: tenantId }),
      });
      setAccessToken(body.access_token);
      setUser(body.user);
    },
    refreshProfile: () => loadSession(),
  };

  return (
    <ThemeProvider attribute="class" defaultTheme="light" enableSystem={false}>
      <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
      <Toaster richColors position="top-right" />
    </ThemeProvider>
  );
}
