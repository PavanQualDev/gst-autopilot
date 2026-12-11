"use client";

import { type ColumnDef } from "@tanstack/react-table";
import Link from "next/link";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { DataTable } from "@/components/data-table";
import { Button } from "@/components/ui/button";
import { Dialog, DialogContent, DialogDescription, DialogTitle } from "@/components/ui/dialog";
import { Input } from "@/components/ui/input";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import type { Company, StateOption } from "@/lib/types";

const empty = {
  legal_name: "",
  address_line1: "",
  city: "",
  state_code: "29",
  pincode: "",
};

export default function CompaniesPage() {
  const { user } = useAuth();
  const [rows, setRows] = useState<Company[]>([]);
  const [query, setQuery] = useState("");
  const [states, setStates] = useState<StateOption[]>([]);
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState(empty);
  const canCreate = user?.active_tenant.role === "ca_firm_admin" || user?.active_tenant.role === "super_admin";

  function load(q = query) {
    api<{ items: Company[] }>(`/companies?q=${encodeURIComponent(q)}`).then((page) => setRows(page.items));
  }

  useEffect(() => {
    load("");
    api<StateOption[]>("/reference/states").then(setStates).catch(() => undefined);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user?.active_tenant.tenant_id]);

  const columns: ColumnDef<Company>[] = [
    {
      header: "Legal name",
      accessorKey: "legal_name",
      cell: ({ row }) => <Link className="font-medium text-accent" href={`/companies/${row.original.id}`}>{row.original.legal_name}</Link>,
    },
    { header: "PAN", accessorKey: "pan", cell: ({ row }) => row.original.pan ?? "—" },
    { header: "State", accessorKey: "state_name" },
    { header: "GSTINs", accessorKey: "gst_registration_count" },
  ];

  async function createCompany(event: React.FormEvent) {
    event.preventDefault();
    try {
      await api("/companies", { method: "POST", body: JSON.stringify(form) });
      setOpen(false);
      setForm(empty);
      load();
      toast.success("Company created");
    } catch (error) {
      toast.error(error instanceof ApiError ? error.message : "Could not create the company");
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-semibold">Companies</h1>
          <p className="text-sm text-muted">Each company is its own tenant. A firm sees only linked clients.</p>
        </div>
        {canCreate && <Button onClick={() => setOpen(true)}>Add client company</Button>}
      </div>
      <Input placeholder="Search name, PAN, or GSTIN" value={query} onChange={(event) => { setQuery(event.target.value); load(event.target.value); }} />
      <DataTable columns={columns} data={rows} empty="No companies in this workspace." />
      <Dialog open={open} onOpenChange={setOpen}>
        <DialogContent>
          <DialogTitle>Add a client company</DialogTitle>
          <DialogDescription>The company is linked to this firm. It does not share data with other firms.</DialogDescription>
          <form onSubmit={createCompany} className="mt-4 space-y-3">
            <Input placeholder="Legal name" value={form.legal_name} onChange={(event) => setForm({ ...form, legal_name: event.target.value })} required />
            <Input placeholder="Address" value={form.address_line1} onChange={(event) => setForm({ ...form, address_line1: event.target.value })} required />
            <div className="grid grid-cols-2 gap-3">
              <Input placeholder="City" value={form.city} onChange={(event) => setForm({ ...form, city: event.target.value })} required />
              <Input placeholder="PIN code" value={form.pincode} onChange={(event) => setForm({ ...form, pincode: event.target.value })} required minLength={6} maxLength={6} />
            </div>
            <select className="h-10 w-full rounded-md border border-line bg-surface px-3 text-sm" value={form.state_code} onChange={(event) => setForm({ ...form, state_code: event.target.value })}>
              {states.map((state) => <option key={state.code} value={state.code}>{state.code} · {state.name}</option>)}
            </select>
            <Button type="submit">Save company</Button>
          </form>
        </DialogContent>
      </Dialog>
    </div>
  );
}
