"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { api, ApiError } from "@/lib/api";

export function AuthFrame({ title, subtitle, children }: { title: string; subtitle: string; children: React.ReactNode }) {
  return (
    <main className="grid min-h-screen md:grid-cols-2">
      <section className="hidden bg-sidebar px-12 py-16 text-sidebar-ink md:block">
        <p className="text-sm uppercase tracking-[0.16em] text-sidebar-muted">GST Autopilot</p>
        <h1 className="mt-6 max-w-md text-4xl font-semibold">A ledger of companies, GSTINs, and who may touch them.</h1>
      </section>
      <section className="flex items-center justify-center px-6 py-16">
        <div className="w-full max-w-md">
          <h2 className="text-2xl font-semibold">{title}</h2>
          <p className="mt-1 mb-6 text-sm text-muted">{subtitle}</p>
          {children}
        </div>
      </section>
    </main>
  );
}

export function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <label className="block space-y-1.5 text-sm">
      <Label>{label}</Label>
      {children}
    </label>
  );
}

function TokenForm({
  title,
  subtitle,
  path,
  success,
}: {
  title: string;
  subtitle: string;
  path: string;
  success: string;
}) {
  const params = useSearchParams();
  const router = useRouter();
  const [token, setToken] = useState(params.get("token") ?? "");
  const [password, setPassword] = useState("");
  const [pending, setPending] = useState(false);

  async function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    setPending(true);
    try {
      await api(path, { method: "POST", body: JSON.stringify({ token, password }) });
      toast.success(success);
      router.push("/login");
    } catch (error) {
      toast.error(error instanceof ApiError ? error.message : "Could not save the password");
    } finally {
      setPending(false);
    }
  }

  return (
    <AuthFrame title={title} subtitle={subtitle}>
      <form onSubmit={onSubmit} className="space-y-4">
        <Field label="Token"><Input value={token} onChange={(event) => setToken(event.target.value)} required /></Field>
        <Field label="New password"><Input type="password" value={password} onChange={(event) => setPassword(event.target.value)} required minLength={10} /></Field>
        <Button type="submit" className="w-full" disabled={pending}>Save password</Button>
      </form>
    </AuthFrame>
  );
}

export function ResetScreen() {
  return (
    <Suspense fallback={<div className="p-8 text-sm text-muted">Loading…</div>}>
      <TokenForm title="Choose a new password" subtitle="The reset token works once." path="/auth/reset-password" success="Password updated." />
    </Suspense>
  );
}

export function InviteScreen() {
  return (
    <Suspense fallback={<div className="p-8 text-sm text-muted">Loading…</div>}>
      <TokenForm title="Accept invite" subtitle="Set a password to join the workspace." path="/auth/accept-invite" success="Invite accepted." />
    </Suspense>
  );
}
