"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { Suspense, useState } from "react";
import { toast } from "sonner";
import { AuthFrame, Field } from "@/components/auth-frame";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { api, ApiError } from "@/lib/api";

function VerifyForm() {
  const params = useSearchParams();
  const router = useRouter();
  const [token, setToken] = useState(params.get("token") ?? "");
  const [pending, setPending] = useState(false);

  async function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    setPending(true);
    try {
      await api("/auth/verify-email", { method: "POST", body: JSON.stringify({ token }) });
      toast.success("Email verified. Sign in.");
      router.push("/login");
    } catch (error) {
      toast.error(error instanceof ApiError ? error.message : "Verification failed");
    } finally {
      setPending(false);
    }
  }

  return (
    <AuthFrame
      title="Verify email"
      subtitle="In development the token is shown here. In production it arrives only by email."
    >
      <form onSubmit={onSubmit} className="space-y-4">
        <Field label="Verification token">
          <Input value={token} onChange={(event) => setToken(event.target.value)} required />
        </Field>
        <Button type="submit" className="w-full" disabled={pending}>Verify</Button>
      </form>
    </AuthFrame>
  );
}

export default function VerifyPage() {
  return (
    <Suspense fallback={<div className="p-8 text-sm text-muted">Loading…</div>}>
      <VerifyForm />
    </Suspense>
  );
}
