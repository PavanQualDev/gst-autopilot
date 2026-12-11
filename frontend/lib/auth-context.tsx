"use client";

import { createContext, useContext } from "react";
import type { Me, TenantContext } from "@/lib/types";

export type AuthState = {
  token: string | null;
  user: Me | null;
  tenants: TenantContext[];
  ready: boolean;
  login: (email: string, password: string) => Promise<{ mfaToken?: string }>;
  completeMfa: (mfaToken: string, code: string) => Promise<void>;
  logout: () => Promise<void>;
  switchTenant: (tenantId: string) => Promise<void>;
  refreshProfile: () => Promise<Me>;
};

export const AuthContext = createContext<AuthState | null>(null);

export function useAuth() {
  const value = useContext(AuthContext);
  if (!value) throw new Error("AuthProvider is missing");
  return value;
}
