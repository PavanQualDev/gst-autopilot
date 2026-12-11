"use client";

import { useParams } from "next/navigation";
import { useEffect, useState } from "react";
import { toast } from "sonner";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { api, ApiError, getAccessToken } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import type { Assignment, Company, FinancialYear, GstRegistration, Membership, Signatory, StoredDocument } from "@/lib/types";

export default function CompanyDetailPage() {
  const params = useParams<{ id: string }>();
  const { user } = useAuth();
  const [company, setCompany] = useState<Company | null>(null);
  const [registrations, setRegistrations] = useState<GstRegistration[]>([]);
  const [years, setYears] = useState<FinancialYear[]>([]);
  const [assignments, setAssignments] = useState<Assignment[]>([]);
  const [staff, setStaff] = useState<Membership[]>([]);
  const [gstin, setGstin] = useState("");
  const [legalName, setLegalName] = useState("");
  const [checkMessage, setCheckMessage] = useState("");
  const [signatoryName, setSignatoryName] = useState("");
  const [selectedRegistration, setSelectedRegistration] = useState<string>("");
  const [signatories, setSignatories] = useState<Signatory[]>([]);
  const [documents, setDocuments] = useState<StoredDocument[]>([]);
  const canWriteGst = user?.active_tenant.role === "company_admin" || user?.active_tenant.role === "company_accountant" || user?.active_tenant.role === "super_admin";
  const canAssign = user?.active_tenant.role === "ca_firm_admin" || user?.active_tenant.role === "super_admin";

  async function load() {
    const [nextCompany, gstPage, nextYears, nextAssignments] = await Promise.all([
      api<Company>(`/companies/${params.id}`),
      api<{ items: GstRegistration[] }>(`/companies/${params.id}/gst-registrations`),
      api<FinancialYear[]>(`/companies/${params.id}/financial-years`),
      api<Assignment[]>(`/companies/${params.id}/assignments`),
    ]);
    setCompany(nextCompany);
    setLegalName(nextCompany.legal_name);
    setRegistrations(gstPage.items);
    setYears(nextYears);
    setAssignments(nextAssignments);
    if (gstPage.items[0]) setSelectedRegistration(gstPage.items[0].id);
    if (canAssign) {
      api<Membership[]>("/users").then(setStaff).catch(() => setStaff([]));
    }
  }

  useEffect(() => {
    load().catch((error: Error) => toast.error(error.message));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [params.id]);

  useEffect(() => {
    if (!selectedRegistration) return;
    api<Signatory[]>(`/gst-registrations/${selectedRegistration}/signatories`).then(setSignatories);
    api<StoredDocument[]>(`/gst-registrations/${selectedRegistration}/documents`).then(setDocuments);
  }, [selectedRegistration]);

  async function validateGstin(value: string) {
    setGstin(value.toUpperCase());
    if (value.trim().length !== 15) {
      setCheckMessage("");
      return;
    }
    const result = await api<{ message: string; format_valid: boolean }>("/reference/gstin/validate", {
      method: "POST",
      body: JSON.stringify({ gstin: value }),
    });
    setCheckMessage(result.message);
  }

  async function addGstin(event: React.FormEvent) {
    event.preventDefault();
    try {
      await api(`/companies/${params.id}/gst-registrations`, {
        method: "POST",
        body: JSON.stringify({ gstin, legal_name: legalName, registration_type: "regular" }),
      });
      setGstin("");
      setCheckMessage("");
      toast.success("GSTIN saved as unverified");
      await load();
    } catch (error) {
      toast.error(error instanceof ApiError ? error.message : "Could not save the GSTIN");
    }
  }

  async function upload(event: React.ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (!file || !selectedRegistration) return;
    const body = new FormData();
    body.set("file", file);
    try {
      await api(`/gst-registrations/${selectedRegistration}/documents`, { method: "POST", body });
      toast.success("Certificate stored. Malware scanning is not configured.");
      setDocuments(await api(`/gst-registrations/${selectedRegistration}/documents`));
    } catch (error) {
      toast.error(error instanceof ApiError ? error.message : "Upload failed");
    }
  }

  async function download(documentId: string) {
    const token = getAccessToken();
    const response = await fetch(`${process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000"}/api/v1/documents/${documentId}/content`, {
      headers: { Authorization: `Bearer ${token}`, "X-GST-Client": "web" },
      credentials: "include",
    });
    if (!response.ok) {
      toast.error("Could not download the file");
      return;
    }
    const blob = await response.blob();
    const url = URL.createObjectURL(blob);
    window.open(url, "_blank");
  }

  if (!company) return <p className="text-sm text-muted">Loading company…</p>;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-semibold">{company.legal_name}</h1>
        <p className="text-sm text-muted">{company.city}, {company.state_name} {company.pincode}{company.pan ? ` · PAN ${company.pan}` : ""}</p>
      </div>
      <div className="grid gap-4 lg:grid-cols-2">
        <Card>
          <CardHeader><CardTitle>GST registrations</CardTitle></CardHeader>
          <CardContent className="space-y-3">
            {registrations.map((registration) => (
              <button key={registration.id} type="button" onClick={() => setSelectedRegistration(registration.id)} className="flex w-full items-center justify-between rounded-md border border-line px-3 py-2 text-left">
                <span>
                  <span className="font-medium">{registration.gstin}</span>
                  <span className="block text-xs text-muted">{registration.state_name} · {registration.registration_type}</span>
                </span>
                <Badge>{registration.status} · {registration.verification_status}</Badge>
              </button>
            ))}
            {registrations.length === 0 && <p className="text-sm text-muted">No GSTIN yet.</p>}
            {canWriteGst && (
              <form onSubmit={addGstin} className="space-y-2 pt-2">
                <Input value={gstin} onChange={(event) => validateGstin(event.target.value)} placeholder="15 character GSTIN" maxLength={15} required />
                {checkMessage && <p className="text-xs text-muted">{checkMessage}</p>}
                <Button type="submit" size="sm">Add GSTIN</Button>
              </form>
            )}
          </CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle>Signatories and certificate</CardTitle></CardHeader>
          <CardContent className="space-y-3">
            {signatories.map((person) => <p key={person.id} className="text-sm">{person.name}{person.designation ? ` · ${person.designation}` : ""}</p>)}
            {canWriteGst && selectedRegistration && (
              <form
                className="flex gap-2"
                onSubmit={async (event) => {
                  event.preventDefault();
                  await api(`/gst-registrations/${selectedRegistration}/signatories`, {
                    method: "POST",
                    body: JSON.stringify({ name: signatoryName }),
                  });
                  setSignatoryName("");
                  setSignatories(await api(`/gst-registrations/${selectedRegistration}/signatories`));
                }}
              >
                <Input value={signatoryName} onChange={(event) => setSignatoryName(event.target.value)} placeholder="Signatory name" required />
                <Button type="submit" size="sm">Add</Button>
              </form>
            )}
            {documents.map((document) => (
              <button key={document.id} type="button" className="block text-left text-sm text-accent" onClick={() => download(document.id)}>
                {document.original_filename} · scan {document.scan_status}
              </button>
            ))}
            {canWriteGst && selectedRegistration && <Input type="file" accept="application/pdf,image/png,image/jpeg" onChange={upload} />}
          </CardContent>
        </Card>
      </div>
      <Card>
        <CardHeader><CardTitle>Financial years</CardTitle></CardHeader>
        <CardContent className="flex flex-wrap gap-2">
          {years.map((year) => <Badge key={year.id}>{year.label}</Badge>)}
        </CardContent>
      </Card>
      {canAssign && (
        <Card>
          <CardHeader><CardTitle>Assigned firm staff</CardTitle></CardHeader>
          <CardContent className="space-y-3">
            {assignments.map((assignment) => <p key={assignment.id} className="text-sm">{assignment.full_name} · {assignment.role.replaceAll("_", " ")}</p>)}
            {assignments.length === 0 && <p className="text-sm text-muted">No one is assigned. Firm admins can still open this client.</p>}
            <form
              className="flex flex-wrap gap-2"
              onSubmit={async (event) => {
                event.preventDefault();
                const data = new FormData(event.currentTarget);
                try {
                  await api(`/companies/${params.id}/assignments`, {
                    method: "POST",
                    body: JSON.stringify({ user_id: data.get("user_id"), role: data.get("role") }),
                  });
                  setAssignments(await api(`/companies/${params.id}/assignments`));
                  toast.success("Assignment saved");
                } catch (error) {
                  toast.error(error instanceof ApiError ? error.message : "Could not assign");
                }
              }}
            >
              <select name="user_id" className="h-10 rounded-md border border-line bg-surface px-3 text-sm" required>
                <option value="">Staff member</option>
                {staff.map((member) => <option key={member.user_id} value={member.user_id}>{member.full_name}</option>)}
              </select>
              <select name="role" className="h-10 rounded-md border border-line bg-surface px-3 text-sm">
                <option value="ca_accountant">CA accountant</option>
                <option value="reviewer">Reviewer</option>
                <option value="read_only">Read only</option>
              </select>
              <Button type="submit" size="sm">Assign</Button>
            </form>
          </CardContent>
        </Card>
      )}
    </div>
  );
}
