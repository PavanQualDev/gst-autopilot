# External integrations

Each provider sits behind an adapter. The application calls the adapter, never a vendor SDK scattered through invoice code. Adapters return a result object that includes `environment`: `sandbox` or `production`.

Phase 1 ships the storage adapter and the mail outbox. GST network adapters are specified now and built with their phases.

## Required before production filing or IRN

| Integration | Used for | Constraint |
| --- | --- | --- |
| GSTN via an authorised GSP/ASP | Ledgers, return filing, GSTR-2B pull | Written agreement and API access. The user completes any portal OTP or MFA. This software does not bypass CAPTCHA, OTP, or MFA and does not scrape gst.gov.in. |
| IRP via an authorised GSP or IRP | E-invoice IRN, signed QR, cancellation | Sandbox credentials in development. Production credentials are a separate secret. A sandbox response cannot be stored as a generated IRN. |
| GSTIN verification API | Active or cancelled status, legal name | Optional. Until it is connected, status stays `unknown` and verification stays `unverified`. |
| SMTP | Verification, reset, invites, reminders | Host, credentials, and from-address in the environment. |
| S3-compatible object storage | Invoices and certificates | Endpoint, bucket, and keys in the environment. Development can use the local filesystem adapter. |
| Malware scanner | Uploads | Interface exists. Default status is `not_configured`. Do not display "scanned" until an engine returns a real verdict. |

## Later

| Integration | Phase | Notes |
| --- | --- | --- |
| Mailbox ingestion | 2 | Authorised mailbox only, no credential scraping. Attachments become the same upload pipeline as manual files. |
| Accounting imports (Tally, Zoho Books, others) | 2–3 | Map into the invoice model. Keep the source file. |
| WhatsApp business provider | 6 | Templates and opt-in. Not a side-channel around the audit log. |
| Payment provider | 7 | Subscription billing for CA firms. No card data in Postgres. |

## Adapter rules

- Credentials live in the environment or in `integration_configs` encrypted with the application Fernet key. API responses return a masked hint, never the secret.
- Outbound calls set a timeout, a retry policy for idempotent reads, and an idempotency key for submissions.
- Request and response metadata (not PAN dumps in info logs) go to `integration_messages` once that table exists.
- Rate limits follow the provider's published limits.
- Provider downtime surfaces as a failed job the user can retry. It does not flip a return to "filed".
- Mock adapters used in tests and local development label every payload `DEMO` or `SANDBOX` and refuse the success states `irn_generated` and `filed`.

## Development stand-ins

| Concern | Phase 1 behaviour |
| --- | --- |
| Email | Row in `email_outbox`. Development UI can show the token when explicitly enabled. |
| Files | `STORAGE_BACKEND=local` writes under `var/storage`. |
| Redis | Used for rate limits when `REDIS_URL` is set. If Redis is down, the API falls back to a per-process limit and logs a warning. |
| GST portal | No client. No mock filing endpoint in Phase 1, so there is nothing that can be mistaken for a filing. |
