"use client";

import { type ColumnDef } from "@tanstack/react-table";
import { useEffect, useState } from "react";
import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { DataTable } from "@/components/data-table";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import type { Company, DashboardSummary, FinancialYear } from "@/lib/types";

export default function DashboardPage() {
  const { user } = useAuth();
  const [summary, setSummary] = useState<DashboardSummary | null>(null);
  const [companies, setCompanies] = useState<Company[]>([]);
  const [years, setYears] = useState<FinancialYear[]>([]);
  const [companyId, setCompanyId] = useState("");
  const [financialYear, setFinancialYear] = useState("");
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api<{ items: Company[] }>("/companies?limit=100").then((page) => {
      setCompanies(page.items);
      if (page.items[0]) setCompanyId(page.items[0].id);
    }).catch((reason: Error) => setError(reason.message));
  }, [user?.active_tenant.tenant_id]);

  useEffect(() => {
    if (!companyId) return;
    api<FinancialYear[]>(`/companies/${companyId}/financial-years`)
      .then((rows) => {
        setYears(rows);
        if (rows[0]) setFinancialYear(rows[0].label);
      })
      .catch(() => setYears([]));
  }, [companyId]);

  useEffect(() => {
    const params = new URLSearchParams();
    if (financialYear) params.set("financial_year", financialYear);
    if (companyId && user?.active_tenant.kind === "ca_firm") params.set("company_id", companyId);
    api<DashboardSummary>(`/dashboard/summary?${params.toString()}`)
      .then(setSummary)
      .catch((reason: Error) => setError(reason.message));
  }, [financialYear, companyId, user?.active_tenant.kind, user?.active_tenant.tenant_id]);

  const columns: ColumnDef<DashboardSummary["recent_activity"][number]>[] = [
    { header: "When", accessorKey: "created_at", cell: ({ row }) => new Date(row.original.created_at).toLocaleString() },
    { header: "Action", accessorKey: "action" },
    { header: "Record", accessorKey: "entity_type" },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold">Dashboard</h1>
          <p className="text-sm text-muted">Counts come from this workspace. Tax and filing figures are not estimated.</p>
        </div>
        <div className="flex flex-wrap gap-3">
          {user?.active_tenant.kind === "ca_firm" && (
            <select className="h-10 rounded-md border border-line bg-surface px-3 text-sm" value={companyId} onChange={(event) => setCompanyId(event.target.value)}>
              {companies.map((company) => <option key={company.id} value={company.id}>{company.legal_name}</option>)}
            </select>
          )}
          <select className="h-10 rounded-md border border-line bg-surface px-3 text-sm" value={financialYear} onChange={(event) => setFinancialYear(event.target.value)}>
            {years.map((year) => <option key={year.id} value={year.label}>{year.label}</option>)}
          </select>
        </div>
      </div>
      {error && <p className="text-sm text-danger">{error}</p>}
      {summary && (
        <>
          <div className="grid gap-4 md:grid-cols-3">
            <Metric label="Companies" value={summary.company_count} />
            <Metric label="GST registrations" value={summary.gst_registration_count} />
            <Metric label="Unverified GSTINs" value={summary.unverified_gstin_count} />
          </div>
          <div className="grid gap-4 lg:grid-cols-2">
            <Card>
              <CardHeader><CardTitle>Registrations by state</CardTitle></CardHeader>
              <CardContent className="h-64">
                {summary.registrations_by_state.length === 0 ? (
                  <p className="text-sm text-muted">No GSTINs in this filter yet.</p>
                ) : (
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={summary.registrations_by_state}>
                      <XAxis dataKey="state_code" />
                      <YAxis allowDecimals={false} />
                      <Tooltip />
                      <Bar dataKey="count" fill="var(--accent)" radius={4} />
                    </BarChart>
                  </ResponsiveContainer>
                )}
              </CardContent>
            </Card>
            <Card>
              <CardHeader><CardTitle>Not calculated in this release</CardTitle></CardHeader>
              <CardContent className="space-y-3">
                {Object.entries(summary.metrics).map(([key, metric]) => (
                  <div key={key}>
                    <p className="text-sm font-medium">{key.replaceAll("_", " ")}</p>
                    <p className="text-sm text-muted">{metric.reason}</p>
                  </div>
                ))}
              </CardContent>
            </Card>
          </div>
          <div>
            <h2 className="mb-3 text-lg font-semibold">Recent activity</h2>
            <DataTable columns={columns} data={summary.recent_activity} empty="No activity yet." />
          </div>
        </>
      )}
    </div>
  );
}

function Metric({ label, value }: { label: string; value: number }) {
  return (
    <Card>
      <CardContent className="py-5">
        <p className="text-sm text-muted">{label}</p>
        <p className="mt-1 text-3xl font-semibold tabular-nums">{value}</p>
      </CardContent>
    </Card>
  );
}
