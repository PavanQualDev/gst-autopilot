# HTTP API

Base URL: `/api/v1`. Interactive schema: `/docs`. Liveness: `GET /health`.

Authenticated routes require `Authorization: Bearer <access-token>` and the header `X-GST-Client: web` on cookie refresh and logout (the browser client always sends it).

## Errors

```json
{ "error": { "code": "gstin_invalid", "message": "GSTIN checksum does not match.", "details": null } }
```

| Code | HTTP | When |
| --- | --- | --- |
| `validation_error` | 422 | Request body failed Pydantic or a field rule. |
| `unauthenticated` | 401 | Missing, expired, or revoked session. |
| `mfa_required` | 401 | Password was accepted and TOTP is still required. Body includes `mfa_token`. |
| `email_unverified` | 403 | Login before email verification. |
| `forbidden` | 403 | Authenticated, outside role. |
| `not_found` | 404 | Missing or outside the caller's tenant scope. |
| `conflict` | 409 | Duplicate email, GSTIN, or financial year. |
| `rate_limited` | 429 | Auth throttle. |
| `payload_too_large` | 413 | Upload over 10 MB. |
| `unsupported_file` | 415 | Not a PDF, JPEG, or PNG, or magic bytes disagree. |

Out-of-scope resources look like `not_found`.

## Auth

| Method | Path | Auth | Purpose |
| --- | --- | --- | --- |
| POST | `/auth/register` | No | Create a company or CA firm and its first admin. |
| POST | `/auth/login` | No | Password login. Sets refresh cookie unless MFA is on. |
| POST | `/auth/mfa/verify` | MFA token | Complete login. |
| POST | `/auth/refresh` | Cookie | Rotate refresh token, return access token. |
| POST | `/auth/logout` | Cookie | Revoke refresh token. |
| POST | `/auth/verify-email` | No | Consume verification token. |
| POST | `/auth/resend-verification` | No | Always 202. |
| POST | `/auth/forgot-password` | No | Always 202. |
| POST | `/auth/reset-password` | No | Consume reset token. |
| POST | `/auth/accept-invite` | No | Set password and activate an invited user. |
| GET | `/auth/me` | Yes | Profile, active tenant, role. |
| PATCH | `/auth/me` | Yes | Update full name. |
| POST | `/auth/mfa/setup` | Yes | Start TOTP. Returns the secret once. |
| POST | `/auth/mfa/enable` | Yes | Confirm the first code. |
| POST | `/auth/mfa/disable` | Yes | Password plus current code. |
| GET | `/auth/tenants` | Yes | Tenants this user may enter. |
| POST | `/auth/switch-tenant` | Yes | Issue an access token for another allowed tenant. |

`POST /auth/register`

```json
{
  "full_name": "Asha Mehta",
  "email": "asha@example.com",
  "password": "correct-horse-9",
  "account_type": "ca_firm",
  "organization_name": "Mehta and Co"
}
```

`account_type` is `company` or `ca_firm`. Companies also require address fields (`address_line1`, `city`, `state_code`, `pincode`) and may include an optional first GSTIN.

In development and test, when `EXPOSE_DEV_TOKENS=true`, register, resend, forgot-password, and invite responses include `dev_token`. Production refuses to boot with that flag.

## Reference

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/reference/states` | State and centre codes used on GSTINs. |
| POST | `/reference/gstin/validate` | Format and checksum. Does not claim the GSTIN is active. |
| GET | `/meta/modules` | Which product modules are available or still planned. |

`POST /reference/gstin/validate` response:

```json
{
  "gstin": "27AAPFU0939F1ZV",
  "format_valid": true,
  "checksum_valid": true,
  "state_code": "27",
  "state_name": "Maharashtra",
  "pan": "AAPFU0939F",
  "registration_active": null,
  "message": "Format and checksum are valid. This does not confirm the GSTIN is active."
}
```

## Companies and GSTINs

All routes require the matching permission and a tenant scope.

| Method | Path | Permission |
| --- | --- | --- |
| GET | `/companies` | `company:read` |
| POST | `/companies` | `company:write` (CA firm admin or super admin) |
| GET | `/companies/{company_id}` | `company:read` |
| PATCH | `/companies/{company_id}` | `company:write` |
| DELETE | `/companies/{company_id}` | `company:write` |
| GET | `/companies/{company_id}/gst-registrations` | `gstin:read` |
| POST | `/companies/{company_id}/gst-registrations` | `gstin:write` |
| GET | `/gst-registrations` | `gstin:read` |
| PATCH | `/gst-registrations/{id}` | `gstin:write` |
| DELETE | `/gst-registrations/{id}` | `gstin:write` |
| GET, POST | `/gst-registrations/{id}/signatories` | read / write |
| DELETE | `/signatories/{id}` | `gstin:write` |
| GET, POST | `/gst-registrations/{id}/documents` | read / write |
| GET | `/documents/{id}/content` | `gstin:read` |
| GET, POST | `/companies/{company_id}/financial-years` | read / `company:write` |

Creating a GSTIN rejects a bad checksum, an unknown state code, a state that disagrees with the GSTIN, a PAN that disagrees with the company PAN, and a duplicate live GSTIN. The saved row stays `verification_status=unverified` and `status=unknown`.

GSTIN itself cannot be edited. Delete the row and create another. Soft-deleted GSTINs free the unique value.

Certificate upload is `multipart/form-data` field `file`. Allowed types: `application/pdf`, `image/jpeg`, `image/png`, up to 10 MB, magic-byte checked. The response includes `scan_status: "not_configured"` until a scanner is configured. That status does not mean "clean".

## People

| Method | Path | Purpose |
| --- | --- | --- |
| GET | `/users` | Memberships in the active tenant. |
| POST | `/users` | Invite a user into the active tenant. Role must be allowed for that tenant kind and not higher than the actor. |
| PATCH | `/memberships/{id}` | Change role or revoke. |
| GET, POST | `/companies/{company_id}/assignments` | Firm staff assigned to a client. CA firm admin only. |
| DELETE | `/assignments/{id}` | Remove an assignment. |

A company tenant accepts `company_admin`, `company_accountant`, `reviewer`, `read_only`. A CA firm accepts `ca_firm_admin`, `ca_accountant`, `reviewer`, `read_only`. `super_admin` cannot be invited.

## Dashboard and audit

`GET /dashboard/summary?financial_year=2026-27&company_id=<uuid>&period_from=2026-04-01&period_to=2026-12-07`

Returns real counts for companies, GST registrations, unverified GSTINs, and registrations by state, plus recent audit rows. Invoice, ITC, reconciliation, and deadline blocks are objects with `available: false` and the phase that will compute them. They are not zero-filled business results.

`GET /audit-logs?limit=50&offset=0` returns the active tenant's audit, or the operator's cross-tenant view for super admin.

## Later phases (not implemented)

These routes will be added with their modules. They are listed so clients do not invent paths.

| Phase | Representative routes |
| --- | --- |
| 2 | `/sales-invoices`, `/purchase-invoices`, `/documents/extractions`, `/review-queue` |
| 3 | `/gstr2b/imports`, `/reconciliations`, `/reconciliations/{id}/matches` |
| 4 | `/returns/gstr1`, `/returns/gstr3b`, `/returns/{id}/approve`, `/returns/{id}/export` |
| 5 | `/einvoices`, `/einvoices/{id}/payload`, sandbox IRP under `/integrations/irp` |
| 6 | `/compliance/obligations`, `/notifications` |
| 7 | `/integrations/gstn` with real credentials, still no CAPTCHA or OTP bypass |

Sandbox IRP and GSP adapters must set `environment` to `sandbox` on every response. A sandbox call cannot set `irn_status=generated`.
