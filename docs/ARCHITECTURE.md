# GST Autopilot — system architecture

GST Autopilot is a multi-tenant SaaS for Indian GST operations: company and GSTIN master data, invoice intake, purchase reconciliation against GSTR-2B, return preparation, e-invoice payload management, and compliance tracking.

Phase 1 (this repository state) is the foundation only: identity, tenancy, company and GSTIN management, audit, and an honest dashboard. Later modules are specified here so they plug into the same boundaries. They are not simulated.

## Principles

1. **Tenant isolation is a security control.** Every business row carries `tenant_id`. Queries go through an access resolver. A missing scope returns 404, not another tenant's data.
2. **GST calculations are deterministic.** AI and OCR may propose invoice fields. Tax, ITC eligibility, and return totals are computed in backend rules code from versioned rule sets. AI must not invent missing amounts or decide ITC.
3. **Format checks are not registration checks.** A valid GSTIN checksum does not mean the registration is active. `verification_status` stays `unverified` until an authorised source says otherwise.
4. **Government submissions are never faked.** Mock GSP/IRP adapters, when they exist, are labelled sandbox. They cannot return a successful IRN or filing acknowledgement.
5. **Rates, due dates, and eligibility are data.** They live in `gst_rule_sets` with effective dates. The table ships empty on purpose. Unverified rates are not seeded as active law.
6. **Money is `NUMERIC`.** No floating-point money types, in the database or in calculation code.
7. **Source documents stay.** Uploads are stored as originals. Extracted fields, when built, keep confidence and page references.

## Runtime

```text
Browser (Next.js)
    |  HTTPS, bearer access token, httpOnly refresh cookie
FastAPI  /api/v1
    |-- PostgreSQL   system of record
    |-- Redis        rate limit, Celery broker (jobs from Phase 2)
    |-- Object storage   local disk in development, S3-compatible later
    |-- Celery worker    email delivery now; OCR and imports later
```

Local orchestration is Docker Compose: Postgres, Redis, MinIO, API, worker, web.

## Modules and owners

| Module | Boundary | Phase |
| --- | --- | --- |
| Identity and RBAC | `app/services/auth_service.py`, `app/gst/permissions.py` | 1 |
| Tenant access | `app/services/access.py` | 1 |
| Companies, GSTINs, signatories, certificates | `app/services/organisation.py` | 1 |
| Dashboard read model | `app/services/dashboard.py` | 1, extended later |
| GSTIN format and checksum | `app/gst/gstin.py` | 1 |
| Versioned GST rules | `gst_rule_sets` plus `app/gst/rules.py` | 1 shell, used from Phase 2 |
| Sales and purchase invoices, OCR review | future `app/invoices`, `app/documents` | 2 |
| GSTR-2B reconciliation | future `app/reconciliation` | 3 |
| GSTR-1 and GSTR-3B preparation | future `app/returns` | 4 |
| E-invoice payloads and IRP adapter | future `app/einvoice` | 5 |
| Due dates and notifications | future `app/compliance` | 6 |
| Authorised GSP/IRP credentials | future `app/integrations` | 7 |

The web app is a client of the API. It does not implement tax rules.

## Tenancy model

A **tenant** is the isolation boundary.

| Kind | What it is |
| --- | --- |
| `platform` | Operator. Holds the bootstrap super admin. |
| `ca_firm` | A CA firm account. Holds staff memberships. Holds no client invoices itself. |
| `company` | One legal entity's data boundary. GSTINs hang off the company. |

A person is a `users` row. Access is a **membership** on a tenant or an **engagement assignment** from a CA firm onto a client company.

- Company users see only their company tenant.
- A CA firm admin sees every client company linked by an active engagement.
- A CA accountant or reviewer sees only clients explicitly assigned to them.
- A firm-level read-only member can view all clients of that firm and cannot write.
- Super admin is reserved for the operator and is created only from environment bootstrap, never from self-serve registration.

Switching company issues a new access token whose `tid` is the selected tenant. Permissions are re-resolved from the database on every request. Revoking an engagement or membership invalidates the next call even if the token has not expired. The role claim must still match the database role.

Effective roles when a firm user works inside a client:

| Firm relationship | Effective role on the client |
| --- | --- |
| CA firm admin | `company_admin` |
| Assigned CA accountant | `company_accountant` |
| Assigned reviewer | `reviewer` |
| Assigned or firm-wide read-only | `read_only` |

Client data remains stored under the company tenant, not copied into the firm tenant.

## Identity

- Passwords: Argon2id.
- Access token: JWT (HS256), about 15 minutes, `Authorization: Bearer`.
- Refresh token: random, stored as SHA-256, httpOnly cookie scoped to `/api/v1/auth`, rotated on use.
- Email verification, password reset, and invite tokens: random, stored as SHA-256, single use.
- MFA: optional TOTP. The shared secret is encrypted with Fernet before storage. Login stops at a short-lived MFA token until the code is accepted.
- Development can return verification and reset tokens in the JSON body only when `APP_ENV` is `development` or `test` **and** `EXPOSE_DEV_TOKENS=true`. Production startup refuses that combination.
- Mail is written to `email_outbox`. SMTP delivery is a worker concern. The outbox is not a government channel.

## Authorisation

Roles are fixed. Permissions are a table in code (`app/gst/permissions.py`), not scattered conditionals and not copied into the JWT. Adding a module means adding permissions and granting them deliberately.

| Role | Phase 1 capability |
| --- | --- |
| Super admin | Operator access across tenants. Audited. |
| CA firm admin | Create client companies, invite firm staff, assign staff, manage clients. |
| CA accountant | Work assigned clients. Cannot invite or create clients. |
| Company admin | Maintain that company, GSTINs, and company users. |
| Company accountant | Maintain GSTINs and read the company. Cannot manage users. |
| Reviewer / approver | Read. Approval actions arrive with returns in Phase 4. |
| Read-only | Read within scope. |

Self-serve registration creates either a company admin on a new company tenant or a CA firm admin on a new firm tenant.

## GST domain boundary

`app/gst/gstin.py` checks structure only:

- 15 characters.
- First two digits are a known state or centre code.
- Characters 3–12 are a PAN, including the holder-type character.
- Character 13 is the entity code.
- Character 14 is `Z`.
- Character 15 matches the mod-36 checksum.

State codes live in `app/gst/states.py` as geographic reference data, not as tax rates. The registration's state must match the GSTIN state code. The record is stored as `verification_status=unverified` and `status=unknown`.

`app/gst/rules.py` loads the active row from `gst_rule_sets` for a rule code and a date. If nothing has been verified, it returns no rule. Callers must fail closed. Phase 1 has no tax calculation caller yet, so there is nothing to hardcode.

Dashboard invoice totals, ITC, and filing deadlines are **not estimated**. The summary reports company and GSTIN counts from SQL, and reports later metrics as unavailable with the phase that will own them. Due dates are not hardcoded to the 11th or the 20th.

## Document storage

Registration certificates upload through the API. The storage key is a UUID path, not the user's filename. PDF, JPEG, and PNG are checked by declared type and magic bytes. Size limit is 10 MB. `MalwareScanner` is a protocol; the default implementation returns `not_configured` and never reports a file as clean.

## Audit

Security and master-data changes write `audit_logs` (actor, tenant, action, entity, details, IP). The audit screen reads that table. It is append-only from the application.

## API shape

- Prefix `/api/v1`.
- Errors: `{"error": {"code", "message", "details"}}`.
- Identifiers are UUIDs.
- Lists accept `q`, `limit`, and `offset`.
- OpenAPI is served at `/docs` in every environment. It documents the API surface; it is not a filing channel.

## Frontend

Next.js App Router, TypeScript, Tailwind, shadcn-style primitives, React Hook Form, Zod, TanStack Table, Recharts, Lucide.

The access token stays in memory. A reload calls `POST /api/v1/auth/refresh` with the httpOnly cookie. Sidebar entries for unbuilt modules link to a status page fed by `GET /api/v1/meta/modules`. Those pages do not render action buttons that pretend to save invoices or file returns.

## What Phase 1 deliberately leaves unfinished

Sales invoices, purchase OCR, GSTR-2B matching, GSTR-1, GSTR-3B, IRN, the due-date engine, WhatsApp, and billing. Their tables are specified in `docs/DATABASE.md` and are not migrated yet, so the foundation schema does not pretend those workflows exist.
