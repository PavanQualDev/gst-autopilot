"use client";

import { type ColumnDef } from "@tanstack/react-table";
import { useEffect, useState } from "react";
import { DataTable } from "@/components/data-table";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import type { AuditRow, Page } from "@/lib/types";

export default function AuditPage() {
  const { user } = useAuth();
  const [rows, setRows] = useState<AuditRow[]>([]);

  useEffect(() => {
    api<Page<AuditRow>>("/audit-logs").then((page) => setRows(page.items));
  }, [user?.active_tenant.tenant_id]);

  const columns: ColumnDef<AuditRow>[] = [
    { header: "When", cell: ({ row }) => new Date(row.original.created_at).toLocaleString() },
    { header: "Action", accessorKey: "action" },
    { header: "Entity", accessorKey: "entity_type" },
    { header: "Details", cell: ({ row }) => <span className="text-muted">{JSON.stringify(row.original.details)}</span> },
  ];

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-2xl font-semibold">Audit log</h1>
        <p className="text-sm text-muted">Master-data and sign-in events for this workspace.</p>
      </div>
      <DataTable columns={columns} data={rows} empty="No audit events yet." />
    </div>
  );
}
