"use client";

import {
  Building2,
  CalendarRange,
  FileSpreadsheet,
  FileText,
  LayoutDashboard,
  Plug,
  Receipt,
  Scale,
  Settings,
  ShieldCheck,
  Users,
  WalletCards,
} from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { Button } from "@/components/ui/button";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import type { ModuleInfo } from "@/lib/types";
import { cn } from "@/lib/utils";

const ICONS: Record<string, React.ComponentType<{ className?: string }>> = {
  dashboard: LayoutDashboard,
  companies: Building2,
  gst_registrations: ShieldCheck,
  users: Users,
  settings: Settings,
  audit: FileText,
  sales_invoices: Receipt,
  purchase_invoices: FileSpreadsheet,
  documents: FileText,
  gstr2b: Scale,
  returns: WalletCards,
  einvoice: Receipt,
  calendar: CalendarRange,
  reports: FileSpreadsheet,
  ca_clients: Users,
  integrations: Plug,
  subscription: WalletCards,
};

const HREFS: Record<string, string> = {
  dashboard: "/dashboard",
  companies: "/companies",
  gst_registrations: "/gst-registrations",
  users: "/users",
  settings: "/settings",
  audit: "/audit",
};

export function AppShell({ children }: { children: React.ReactNode }) {
  const { user, tenants, ready, logout, switchTenant } = useAuth();
  const router = useRouter();
  const pathname = usePathname();
  const [modules, setModules] = useState<ModuleInfo[]>([]);
  const [open, setOpen] = useState(false);

  useEffect(() => {
    if (ready && !user) router.replace("/login");
  }, [ready, user, router]);

  useEffect(() => {
    if (!user) return;
    api<ModuleInfo[]>("/meta/modules").then(setModules).catch(() => setModules([]));
  }, [user]);

  if (!ready || !user) {
    return <div className="grid min-h-screen place-items-center text-sm text-muted">Loading workspace…</div>;
  }

  return (
    <div className="min-h-screen md:grid md:grid-cols-[16rem_1fr]">
      <aside className={cn("bg-sidebar text-sidebar-ink md:min-h-screen", open ? "block" : "hidden md:block")}>
        <div className="flex items-center justify-between px-5 py-5">
          <Link href="/dashboard" className="text-lg font-semibold tracking-tight">
            GST Autopilot
          </Link>
        </div>
        <nav className="space-y-1 px-3 pb-6">
          {modules.map((module) => {
            const Icon = ICONS[module.key] ?? FileText;
            const href = module.status === "available" ? HREFS[module.key] : `/roadmap/${module.key}`;
            const active = pathname === href;
            return (
              <Link
                key={module.key}
                href={href ?? "/dashboard"}
                onClick={() => setOpen(false)}
                className={cn(
                  "flex items-center gap-3 rounded-md px-3 py-2 text-sm text-sidebar-muted hover:bg-white/5 hover:text-sidebar-ink",
                  active && "bg-white/10 text-sidebar-ink",
                )}
              >
                <Icon className="h-4 w-4" />
                <span className="flex-1">{module.name}</span>
                {module.status === "planned" && <span className="text-[10px] uppercase">P{module.phase}</span>}
              </Link>
            );
          })}
        </nav>
      </aside>
      <div className="min-w-0">
        <header className="flex flex-wrap items-center gap-3 border-b border-line bg-surface px-4 py-3 md:px-8">
          <Button variant="outline" size="sm" className="md:hidden" onClick={() => setOpen((value) => !value)}>
            Menu
          </Button>
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-medium">{user.active_tenant.name}</p>
            <p className="truncate text-xs text-muted">{user.full_name} · {user.active_tenant.role.replaceAll("_", " ")}</p>
          </div>
          <label className="text-xs text-muted">
            Workspace
            <select
              className="ml-2 h-9 rounded-md border border-line bg-surface px-2 text-sm text-ink"
              value={user.active_tenant.tenant_id}
              onChange={async (event) => {
                await switchTenant(event.target.value);
                router.refresh();
              }}
            >
              {tenants.map((tenant) => (
                <option key={tenant.tenant_id} value={tenant.tenant_id}>
                  {tenant.name}
                </option>
              ))}
            </select>
          </label>
          <Button
            variant="ghost"
            size="sm"
            onClick={async () => {
              await logout();
              router.replace("/login");
            }}
          >
            Sign out
          </Button>
        </header>
        <main className="px-4 py-6 md:px-8">{children}</main>
      </div>
    </div>
  );
}
