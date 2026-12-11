"use client";

import { type ColumnDef } from "@tanstack/react-table";
import Link from "next/link";
import { useEffect, useState } from "react";
import { DataTable } from "@/components/data-table";
import { Badge } from "@/components/ui/badge";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import type { GstRegistration } from "@/lib/types";

export default function GstRegistrationsPage() {
  const { user } = useAuth();
  const [rows, setRows] = useState<GstRegistration[]>([]);

  useEffect(() => {
    api<{ items: GstRegistration[] }>("/gst-registrations").then((page) => setRows(page.items));
  }, [user?.active_tenant.tenant_id]);

  const columns: ColumnDef<GstRegistration>[] = [
    { header: "GSTIN", accessorKey: "gstin", cell: ({ row }) => <Link className="font-medium text-accent" href={`/companies/${row.original.company_id}`}>{row.original.gstin}</Link> },
    { header: "Legal name", accessorKey: "legal_name" },
    { header: "State", accessorKey: "state_name" },
    { header: "Type", accessorKey: "registration_type" },
    { header: "Status", cell: ({ row }) => <Badge>{row.original.status}</Badge> },
    { header: "Verification", cell: ({ row }) => <Badge>{row.original.verification_status}</Badge> },
  ];

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-2xl font-semibold">GST registrations</h1>
        <p className="text-sm text-muted">Format checks stay unverified until an authorised source confirms the registration.</p>
      </div>
      <DataTable columns={columns} data={rows} empty="No GST registrations in this workspace." />
    </div>
  );
}
