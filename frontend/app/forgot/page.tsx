"use client";

import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";
import { AuthFrame, Field } from "@/components/auth-frame";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { api, ApiError } from "@/lib/api";

export default function ForgotPage() {
  const [email, setEmail] = useState("");
  const [devToken, setDevToken] = useState<string | null>(null);
  const [pending, setPending] = useState(false);

  async function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    setPending(true);
    try {
      const body = await api<{ dev_token?: string }>("/auth/forgot-password", {
        method: "POST",
        body: JSON.stringify({ email }),
      });
      setDevToken(body.dev_token ?? null);
      toast.success("If the account can be reset, a message was queued.");
    } catch (error) {
      toast.error(error instanceof ApiError ? error.message : "Could not start the reset");
    } finally {
      setPending(false);
    }
  }

  return (
    <AuthFrame title="Reset password" subtitle="We queue a message. The account is not told apart from an unknown email.">
      <form onSubmit={onSubmit} className="space-y-4">
        <Field label="Email"><Input type="email" value={email} onChange={(event) => setEmail(event.target.value)} required /></Field>
        <Button type="submit" className="w-full" disabled={pending}>Send reset</Button>
      </form>
      {devToken && (
        <p className="mt-4 text-sm">
          Development token:{" "}
          <Link className="text-accent" href={`/reset?token=${encodeURIComponent(devToken)}`}>continue to set a password</Link>
        </p>
      )}
    </AuthFrame>
  );
}
