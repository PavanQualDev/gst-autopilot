"use client";

import { type ColumnDef } from "@tanstack/react-table";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { DataTable } from "@/components/data-table";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import type { Membership } from "@/lib/types";

export default function UsersPage() {
  const { user } = useAuth();
  const [rows, setRows] = useState<Membership[]>([]);
  const [email, setEmail] = useState("");
  const [fullName, setFullName] = useState("");
  const [role, setRole] = useState("read_only");
  const [inviteLink, setInviteLink] = useState<string | null>(null);
  const canManage = ["company_admin", "ca_firm_admin", "super_admin"].includes(user?.active_tenant.role ?? "");
  const roles = user?.active_tenant.kind === "ca_firm"
    ? ["ca_firm_admin", "ca_accountant", "reviewer", "read_only"]
    : ["company_admin", "company_accountant", "reviewer", "read_only"];

  function load() {
    api<Membership[]>("/users").then(setRows);
  }

  useEffect(() => {
    load();
  }, [user?.active_tenant.tenant_id]);

  const columns: ColumnDef<Membership>[] = [
    { header: "Name", accessorKey: "full_name" },
    { header: "Email", accessorKey: "email" },
    { header: "Role", accessorKey: "role" },
    { header: "Status", accessorKey: "status" },
  ];

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-2xl font-semibold">People</h1>
        <p className="text-sm text-muted">Invites join the workspace you are in now.</p>
      </div>
      {canManage && (
        <form
          className="grid gap-3 rounded-xl border border-line bg-surface p-4 md:grid-cols-4"
          onSubmit={async (event) => {
            event.preventDefault();
            try {
              const created = await api<Membership>("/users", {
                method: "POST",
                body: JSON.stringify({ email, full_name: fullName, role }),
              });
              setInviteLink(created.dev_token ? `/invite?token=${encodeURIComponent(created.dev_token)}` : null);
              setEmail("");
              setFullName("");
              toast.success("Invite queued");
              load();
            } catch (error) {
              toast.error(error instanceof ApiError ? error.message : "Could not invite");
            }
          }}
        >
          <Input placeholder="Full name" value={fullName} onChange={(event) => setFullName(event.target.value)} required />
          <Input type="email" placeholder="Email" value={email} onChange={(event) => setEmail(event.target.value)} required />
          <select className="h-10 rounded-md border border-line bg-surface px-3 text-sm" value={role} onChange={(event) => setRole(event.target.value)}>
            {roles.map((item) => <option key={item} value={item}>{item.replaceAll("_", " ")}</option>)}
          </select>
          <Button type="submit">Invite</Button>
        </form>
      )}
      {inviteLink && <p className="text-sm">Development invite: <a className="text-accent" href={inviteLink}>{inviteLink}</a></p>}
      <DataTable columns={columns} data={rows} empty="No people in this workspace." />
    </div>
  );
}
