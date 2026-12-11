export type ActiveTenant = {
  tenant_id: string;
  name: string;
  kind: string;
  role: string;
  via: string;
};

export type Me = {
  id: string;
  email: string;
  full_name: string;
  mfa_enabled: boolean;
  email_verified: boolean;
  active_tenant: ActiveTenant;
};

export type Page<T> = {
  items: T[];
  total: number;
  limit: number;
  offset: number;
};

export type Company = {
  id: string;
  tenant_id: string;
  legal_name: string;
  trade_name: string | null;
  pan: string | null;
  constitution: string | null;
  email: string | null;
  phone: string | null;
  address_line1: string;
  address_line2: string | null;
  city: string;
  state_code: string;
  state_name: string | null;
  pincode: string;
  gst_registration_count: number;
};

export type GstRegistration = {
  id: string;
  company_id: string;
  tenant_id: string;
  gstin: string;
  legal_name: string;
  trade_name: string | null;
  state_code: string;
  state_name: string | null;
  registration_type: string;
  status: string;
  verification_status: string;
  verification_source: string | null;
  address_line1: string | null;
  city: string | null;
  pincode: string | null;
};

export type Signatory = {
  id: string;
  gst_registration_id: string;
  name: string;
  designation: string | null;
  pan: string | null;
  email: string | null;
  din: string | null;
};

export type StoredDocument = {
  id: string;
  gst_registration_id: string | null;
  kind: string;
  original_filename: string;
  content_type: string;
  size_bytes: number;
  sha256: string;
  scan_status: string;
  created_at: string;
};

export type FinancialYear = {
  id: string;
  company_id: string;
  label: string;
  start_date: string;
  end_date: string;
};

export type Membership = {
  membership_id: string;
  user_id: string;
  email: string;
  full_name: string;
  role: string;
  status: string;
  dev_token?: string | null;
};

export type Assignment = {
  id: string;
  user_id: string;
  email: string;
  full_name: string;
  role: string;
};

export type ModuleInfo = {
  key: string;
  name: string;
  phase: number;
  status: "available" | "planned";
};

export type DashboardSummary = {
  context: string;
  active_tenant_name: string;
  company_count: number;
  gst_registration_count: number;
  unverified_gstin_count: number;
  financial_year: string | null;
  period_from: string | null;
  period_to: string | null;
  registrations_by_state: { state_code: string; state_name: string; count: number }[];
  metrics: Record<string, { available: boolean; phase: number; reason: string }>;
  recent_activity: { id: string; action: string; entity_type: string; entity_id: string | null; created_at: string }[];
};

export type AuditRow = {
  id: string;
  action: string;
  entity_type: string;
  entity_id: string | null;
  details: Record<string, unknown>;
  created_at: string;
};

export type StateOption = { code: string; name: string };

export type TenantContext = ActiveTenant;
