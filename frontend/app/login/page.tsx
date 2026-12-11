"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { toast } from "sonner";
import { AuthFrame, Field } from "@/components/auth-frame";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";

export default function LoginPage() {
  const { login, completeMfa } = useAuth();
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [mfaToken, setMfaToken] = useState<string | null>(null);
  const [code, setCode] = useState("");
  const [pending, setPending] = useState(false);

  async function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    setPending(true);
    try {
      if (mfaToken) {
        await completeMfa(mfaToken, code);
      } else {
        const result = await login(email, password);
        if (result.mfaToken) {
          setMfaToken(result.mfaToken);
          return;
        }
      }
      router.push("/dashboard");
    } catch (error) {
      toast.error(error instanceof ApiError ? error.message : "Sign-in failed");
    } finally {
      setPending(false);
    }
  }

  return (
    <AuthFrame title="Sign in" subtitle="Use the workspace email and password.">
      <form onSubmit={onSubmit} className="space-y-4">
        {mfaToken ? (
          <Field label="Authenticator code">
            <Input value={code} onChange={(event) => setCode(event.target.value)} inputMode="numeric" required />
          </Field>
        ) : (
          <>
            <Field label="Email">
              <Input type="email" value={email} onChange={(event) => setEmail(event.target.value)} required />
            </Field>
            <Field label="Password">
              <Input type="password" value={password} onChange={(event) => setPassword(event.target.value)} required />
            </Field>
          </>
        )}
        <Button type="submit" className="w-full" disabled={pending}>
          {pending ? "Checking…" : mfaToken ? "Confirm code" : "Sign in"}
        </Button>
      </form>
      <p className="mt-4 text-sm text-muted">
        <Link href="/forgot" className="text-accent">Forgot password</Link>
        <span> · </span>
        <Link href="/register" className="text-accent">Create a workspace</Link>
      </p>
    </AuthFrame>
  );
}
