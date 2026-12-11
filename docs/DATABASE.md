# Database design

PostgreSQL is the system of record. Schema changes ship as Alembic revisions. The first revision creates the Phase 1 model from SQLAlchemy metadata. Later revisions must be explicit `op` changes so production upgrades stay reviewable.

Monetary columns, when introduced, use `NUMERIC(18, 2)` for rupee amounts and `NUMERIC(9, 4)` for rates. Never `FLOAT` or `DOUBLE PRECISION`.

Primary keys are UUIDs. Timestamps are `timestamptz`. Soft delete uses `deleted_at` on tenants, companies, GST registrations, and signatories. Unique GSTINs are partial: unique where `deleted_at` is null.

## Phase 1 ERD

```mermaid
erDiagram
    tenants ||--o{ memberships : has
    users ||--o{ memberships : has
    users ||--o{ refresh_tokens : has
    users ||--o{ auth_tokens : has
    users ||--o| mfa_factors : has
    tenants ||--o| ca_firms : profiles
    tenants ||--o| companies : profiles
    companies ||--o{ gst_registrations : has
    companies ||--o{ financial_years : has
    gst_registrations ||--o{ authorised_signatories : has
    gst_registrations ||--o{ stored_documents : has
    tenants ||--o{ engagements : "ca firm"
    tenants ||--o{ engagements : "client company"
    engagements ||--o{ engagement_assignments : has
    users ||--o{ engagement_assignments : assigned
    tenants ||--o{ audit_logs : scopes
    users ||--o{ audit_logs : acts
    gst_rule_sets {
        uuid id
        string code
        string version
        date effective_from
        date effective_to
        string status
        jsonb definition
    }
```

## Phase 1 tables

### Identity

| Table | Purpose | Notes |
| --- | --- | --- |
| `users` | Person | Unique email. `platform_role` set only for the operator bootstrap. |
| `memberships` | Role on a tenant | Unique `(user_id, tenant_id)`. Status `invited`, `active`, `revoked`. |
| `refresh_tokens` | Session | Store SHA-256 only. Rotate on refresh. |
| `auth_tokens` | Verify, reset, invite | Store SHA-256 only. Single use. |
| `mfa_factors` | TOTP secret | Fernet-encrypted secret. |
| `email_outbox` | Outbound mail | Worker delivers when SMTP is configured. |

### Tenancy and master data

| Table | Purpose | Notes |
| --- | --- | --- |
| `tenants` | Isolation root | `platform`, `ca_firm`, `company`. |
| `ca_firms` | Firm profile | PK is `tenant_id`. |
| `companies` | Legal entity | One company per company-tenant (`tenant_id` unique). |
| `gst_registrations` | GSTIN | Checksum validated in the app. `verification_status` defaults to `unverified`. `status` defaults to `unknown`. |
| `authorised_signatories` | Signatory | PAN format-checked when present. |
| `financial_years` | Indian FY | 1 Apr–31 Mar. Label like `2026-27`. |
| `stored_documents` | Certificate files | Storage key is server-generated. `scan_status` defaults to `not_configured`. |
| `engagements` | Firm to client link | Unique `(ca_firm_tenant_id, company_tenant_id)`. |
| `engagement_assignments` | Staff to client | Unique `(engagement_id, user_id)`. |
| `audit_logs` | Audit trail | Append-only from the app. `details` is JSONB. |
| `gst_rule_sets` | Versioned law inputs | Empty until a rule is reviewed. Unique `(code, version)`. |

Indexes that matter: `users.email`, `memberships (user_id, tenant_id)`, `companies.tenant_id`, partial unique `gst_registrations.gstin`, `engagements (ca_firm_tenant_id, company_tenant_id)`, `audit_logs (tenant_id, created_at)`.

## Migration strategy

1. Change the SQLAlchemy model.
2. Add a new file under `backend/alembic/versions/` with `down_revision` pointing at the current head. Do not edit an already-applied revision.
3. Prefer explicit column operations after `0001_foundation`.
4. Expand, then contract: add a nullable column, backfill, then enforce `NOT NULL` in a later revision if a table already holds data.
5. `alembic upgrade head` runs in deploy before the new API tasks take traffic.
6. Rollbacks must be rehearsed on a copy. `downgrade` for the foundation revision drops the Phase 1 tables.

Tests build the schema from metadata against `gst_autopilot_test`. They do not run against the development database.

## Planned tables (not migrated)

These are the target model for later phases. Names are stable so services can be designed against them. They are not created yet.

| Area | Tables |
| --- | --- |
| Parties and catalogue | `customers`, `suppliers`, `products`, `hsn_sac_codes`, `tax_rates` (rates reference `gst_rule_sets`, they are not constants in code) |
| Sales | `sales_invoices`, `sales_invoice_items`, `credit_notes`, `debit_notes` |
| Purchases | `purchase_invoices`, `purchase_invoice_items` |
| Documents | `uploaded_documents`, `ocr_extractions`, `ocr_fields` (value, confidence, page, source text; null if unread) |
| GSTR-2B | `gstr2b_imports`, `gstr2b_records`, `reconciliation_jobs`, `reconciliation_results` |
| Returns | `gst_returns`, `gst_return_lines`, `filing_records` |
| E-invoice | `einvoice_records`, `integration_messages` |
| Compliance | `compliance_obligations`, `notifications` |
| Commercial | `subscription_plans`, `subscriptions`, `payments` |
| Integrations | `integration_configs` (credentials encrypted, never returned in full) |

Every one of those tables includes `tenant_id` and a foreign key to `tenants`. Invoice and return lines store amounts as `NUMERIC`. A return line must reference the source invoice lines it summarised so a total can be traced.

### Reconciliation result (Phase 3 contract)

A result row will store match status, confidence, difference amount, mismatch reason, source invoice id, GSTR-2B record id, and a recommended action. Approximate matches are never written as confirmed matches. ITC eligibility is a separate determination from "present in GSTR-2B".

## Retention

Master data and filed-period artefacts follow the customer's statutory retention needs (commonly eight years for GST records) and the contract. The deletion policy is not implemented in Phase 1 beyond soft delete. A later job must define what "delete a tenant" means for object storage and backups. Backups are a Phase 7 operational requirement: daily base backup, point-in-time recovery, restore rehearsal.
