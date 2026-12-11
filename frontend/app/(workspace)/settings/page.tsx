"use client";

import { useTheme } from "next-themes";
import { useState } from "react";
import { toast } from "sonner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";

export default function SettingsPage() {
  const { user, refreshProfile } = useAuth();
  const { theme, setTheme } = useTheme();
  const [name, setName] = useState(user?.full_name ?? "");
  const [secret, setSecret] = useState<string | null>(null);
  const [code, setCode] = useState("");
  const [password, setPassword] = useState("");

  return (
    <div className="max-w-xl space-y-8">
      <div>
        <h1 className="text-2xl font-semibold">Settings</h1>
        <p className="text-sm text-muted">{user?.email}</p>
      </div>
      <form
        className="space-y-3"
        onSubmit={async (event) => {
          event.preventDefault();
          await api("/auth/me", { method: "PATCH", body: JSON.stringify({ full_name: name }) });
          await refreshProfile();
          toast.success("Name saved");
        }}
      >
        <label className="block text-sm font-medium">Your name</label>
        <Input value={name} onChange={(event) => setName(event.target.value)} />
        <Button type="submit">Save</Button>
      </form>
      <div className="space-y-3">
        <h2 className="text-lg font-semibold">Appearance</h2>
        <Button variant="outline" onClick={() => setTheme(theme === "dark" ? "light" : "dark")}>
          Use {theme === "dark" ? "light" : "dark"} theme
        </Button>
      </div>
      <div className="space-y-3">
        <h2 className="text-lg font-semibold">Authenticator</h2>
        <p className="text-sm text-muted">Optional. Sign-in will ask for a code after the password.</p>
        {!user?.mfa_enabled && (
          <>
            <Button
              variant="outline"
              onClick={async () => {
                const setup = await api<{ secret: string; otpauth_uri: string }>("/auth/mfa/setup", { method: "POST" });
                setSecret(`${setup.secret}\n${setup.otpauth_uri}`);
              }}
            >
              Set up authenticator
            </Button>
            {secret && <pre className="overflow-x-auto rounded-md bg-bg p-3 text-xs">{secret}</pre>}
            {secret && (
              <form
                className="flex gap-2"
                onSubmit={async (event) => {
                  event.preventDefault();
                  try {
                    await api("/auth/mfa/enable", { method: "POST", body: JSON.stringify({ code }) });
                    await refreshProfile();
                    toast.success("Authenticator enabled");
                  } catch (error) {
                    toast.error(error instanceof ApiError ? error.message : "Code was not accepted");
                  }
                }}
              >
                <Input value={code} onChange={(event) => setCode(event.target.value)} placeholder="6 digit code" required />
                <Button type="submit">Enable</Button>
              </form>
            )}
          </>
        )}
        {user?.mfa_enabled && (
          <form
            className="space-y-2"
            onSubmit={async (event) => {
              event.preventDefault();
              try {
                await api("/auth/mfa/disable", { method: "POST", body: JSON.stringify({ password, code }) });
                await refreshProfile();
                toast.success("Authenticator disabled");
              } catch (error) {
                toast.error(error instanceof ApiError ? error.message : "Could not disable");
              }
            }}
          >
            <Input type="password" value={password} onChange={(event) => setPassword(event.target.value)} placeholder="Password" required />
            <Input value={code} onChange={(event) => setCode(event.target.value)} placeholder="Current code" required />
            <Button type="submit" variant="danger">Disable authenticator</Button>
          </form>
        )}
      </div>
    </div>
  );
}
