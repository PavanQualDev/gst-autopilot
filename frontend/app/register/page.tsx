"use client";

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { AuthFrame, Field } from "@/components/auth-frame";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { api, ApiError } from "@/lib/api";
import type { StateOption } from "@/lib/types";

export default function RegisterPage() {
  const router = useRouter();
  const [accountType, setAccountType] = useState<"company" | "ca_firm">("company");
  const [states, setStates] = useState<StateOption[]>([]);
  const [pending, setPending] = useState(false);
  const [form, setForm] = useState({
    full_name: "",
    email: "",
    password: "",
    organization_name: "",
    address_line1: "",
    city: "",
    state_code: "29",
    pincode: "",
    gstin: "",
  });

  useEffect(() => {
    api<StateOption[]>("/reference/states").then(setStates).catch(() => setStates([]));
  }, []);

  function update(key: keyof typeof form, value: string) {
    setForm((current) => ({ ...current, [key]: value }));
  }

  async function onSubmit(event: React.FormEvent) {
    event.preventDefault();
    setPending(true);
    try {
      const payload: Record<string, string> = {
        full_name: form.full_name,
        email: form.email,
        password: form.password,
        account_type: accountType,
        organization_name: form.organization_name,
      };
      if (accountType === "company") {
        Object.assign(payload, {
          address_line1: form.address_line1,
          city: form.city,
          state_code: form.state_code,
          pincode: form.pincode,
        });
        if (form.gstin) payload.gstin = form.gstin;
      }
      const created = await api<{ dev_token?: string }>("/auth/register", {
        method: "POST",
        body: JSON.stringify(payload),
      });
      if (created.dev_token) {
        router.push(`/verify?token=${encodeURIComponent(created.dev_token)}&email=${encodeURIComponent(form.email)}`);
      } else {
        toast.success("Check your email to verify the account.");
        router.push("/login");
      }
    } catch (error) {
      toast.error(error instanceof ApiError ? error.message : "Could not create the workspace");
    } finally {
      setPending(false);
    }
  }

  return (
    <AuthFrame title="Create a workspace" subtitle="A company account or a CA firm. You will be the first admin.">
      <form onSubmit={onSubmit} className="space-y-4">
        <div className="grid grid-cols-2 gap-2">
          <Button type="button" variant={accountType === "company" ? "default" : "outline"} onClick={() => setAccountType("company")}>
            Company
          </Button>
          <Button type="button" variant={accountType === "ca_firm" ? "default" : "outline"} onClick={() => setAccountType("ca_firm")}>
            CA firm
          </Button>
        </div>
        <Field label="Your name"><Input value={form.full_name} onChange={(event) => update("full_name", event.target.value)} required /></Field>
        <Field label="Work email"><Input type="email" value={form.email} onChange={(event) => update("email", event.target.value)} required /></Field>
        <Field label="Password"><Input type="password" value={form.password} onChange={(event) => update("password", event.target.value)} required minLength={10} /></Field>
        <Field label={accountType === "company" ? "Legal name" : "Firm name"}>
          <Input value={form.organization_name} onChange={(event) => update("organization_name", event.target.value)} required />
        </Field>
        {accountType === "company" && (
          <>
            <Field label="Address"><Input value={form.address_line1} onChange={(event) => update("address_line1", event.target.value)} required /></Field>
            <div className="grid grid-cols-2 gap-3">
              <Field label="City"><Input value={form.city} onChange={(event) => update("city", event.target.value)} required /></Field>
              <Field label="PIN code"><Input value={form.pincode} onChange={(event) => update("pincode", event.target.value)} required minLength={6} maxLength={6} /></Field>
            </div>
            <Field label="State">
              <select className="h-10 w-full rounded-md border border-line bg-surface px-3 text-sm" value={form.state_code} onChange={(event) => update("state_code", event.target.value)}>
                {states.map((state) => (
                  <option key={state.code} value={state.code}>{state.code} · {state.name}</option>
                ))}
              </select>
            </Field>
            <Field label="GSTIN, if you already have one">
              <Input value={form.gstin} onChange={(event) => update("gstin", event.target.value.toUpperCase())} maxLength={15} placeholder="Optional" />
            </Field>
          </>
        )}
        <Button type="submit" className="w-full" disabled={pending}>{pending ? "Creating…" : "Create workspace"}</Button>
      </form>
    </AuthFrame>
  );
}
