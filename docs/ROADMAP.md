# Development roadmap

Build one phase at a time. A phase is done when its exit checks pass and the previous phase's tests still pass. Do not stub a government acknowledgement to make a screen look finished.

## Phase 1 — Foundation (in progress)

Architecture, Postgres schema, Alembic, identity, MFA, RBAC, CA-firm to client engagements, company and GSTIN management, certificate upload, audit, dashboard, navigation.

Exit checks:

- Backend tests cover GSTIN checksum, auth, tenant isolation, assignment scope, and permissions.
- `alembic upgrade head` applies on an empty database.
- Frontend production build succeeds.
- A company user cannot read another company.
- An unassigned CA accountant cannot open a client.
- GSTIN validation never marks a registration active.
- Dashboard does not invent invoice, ITC, or due-date figures.
- Secrets stay in the environment.

## Phase 2 — Invoice automation

Sales invoices (manual, CSV, Excel, JSON), purchase intake (PDF, image, CSV, Excel), customer and supplier masters, HSN/SAC catalogue, versioned tax rates, credit and debit notes, duplicate detection, extraction confidence, human review queue.

Rules:

- OCR and the model provider sit behind interfaces.
- Low confidence or missing fields go to review. Missing numbers stay null.
- Tax totals are recomputed in Python with `Decimal` from the active rule set.
- Original files remain addressable from the invoice.

Exit checks: extraction tests on synthetic invoices, duplicate tests, calculation tests for CGST+SGST versus IGST, review queue for low confidence.

## Phase 3 — GSTR-2B reconciliation

Import GSTR-2B JSON and Excel and the purchase register. Matching engine with explicit rules: exact, normalised invoice number, GSTIN plus number, date tolerance, value tolerance, tax mismatch, possible duplicate, credit or debit note. Approximate matches stay unconfirmed until a person matches them.

Each result stores status, confidence, difference, reason, both source ids, and a recommended action. Categories include matched, partially matched, missing on either side, value mismatch, tax mismatch, number mismatch, GSTIN mismatch, duplicate, credit-note mismatch, and needs review.

Exports: Excel reconciliation, mismatch list, supplier-wise, period-wise, ITC exceptions. ITC exception means "do not treat 2B presence as a claim".

Exit checks: synthetic books versus 2B fixtures for every category; manual match and unmatch; no auto-claim flag.

## Phase 4 — GST returns

GSTR-1 sections that the verified rule set knows how to prepare (B2B, B2C, notes, exports, SEZ, HSN summary, documents, amendments). GSTR-3B summary from the same source rows: outward supplies, zero-rated, exempt, reverse charge, eligible ITC, reversals, interest and late fee as entered figures, liability, payment worksheet.

Validation report, draft, reviewer approval, export in the portal's JSON shape, filing status. Calculation worksheets cite source invoice ids and the rule set version.

Exit checks: a prepared total can be rebuilt from source lines; validation blocks export when mandatory fields are absent; approval is permissioned.

## Phase 5 — E-invoice

Decide which invoices require e-invoicing from the verified threshold rule. Build the IRP payload, validate it locally, and send it only through an IRP adapter. Development adapter is sandbox and cannot mint an IRN. Production adapter requires credentials and records request and response bodies in `integration_messages`. Cancellation is rejected outside the configured window. QR content comes from signed IRP data, never from an invented IRN.

## Phase 6 — Compliance automation

Configurable obligation calendar. Official extensions are new effective-dated rows, not code edits. In-app and email reminders. WhatsApp only through a nominated provider. CA firm home shows every assigned client's filing status, missing documents, and approvals. Document requests are messages, not access grants.

## Phase 7 — Production

Authorised GSP/ASP and IRP credentials, rate limits, retries, idempotency keys, secret storage, downtime behaviour. Security test of tenant isolation. Load test against thousands of invoices per tenant. Backups and a restore drill. Monitoring and structured logs. No scraping of the government portal and no bypass of CAPTCHA, OTP, or MFA.

## Commercial CA features

Phase 1 already lets a firm hold many clients and assign staff. Subscription limits, client billing, and a consolidated filing board arrive in Phases 6 and 7. "Unlimited clients" is a plan attribute, not a reason to skip isolation.

## Definition of done for every phase

- Tests for the new business rules.
- Migrations apply and roll forward from the previous head.
- Frontend build.
- README or the relevant doc updated.
- Completed work, remaining work, and external dependencies called out in the phase note.
