# Technical risks

| Risk | Impact | Mitigation in this design |
| --- | --- | --- |
| Tenant filter forgotten on a new query | Cross-client data leak. This is the highest product risk. | One access resolver. Routes take a scope. Tests cover company A versus B and unassigned staff. New invoice tables must include `tenant_id` and a test that a second tenant gets 404. |
| GST law encoded as constants | Silent wrong returns after a notification. | `gst_rule_sets` with effective dates. Empty until verified. Calculators fail closed. See `docs/GST_RULES.md`. |
| GSTR-2B match treated as ITC | Excess credit claimed. | Separate fields. Reconciliation cannot set an "ITC claimed" flag. |
| Mock IRN or mock ARN shown as real | A user believes a filing happened. | No filing endpoint in Phase 1. Later sandbox adapters are forbidden from writing success states. UI must show sandbox. |
| OCR fills in missing totals | Books and returns drift from the document. | Extractors may return null. Confidence below the threshold goes to review. Totals recomputed with `Decimal`. |
| Portal automation that breaks CAPTCHA or OTP | Illegal access to a government system, and brittle. | Prohibited. Authorised GSP or ASP only. |
| Secrets committed | Account takeover, storage access. | `.env` is gitignored. Production boot rejects the sample secret and dev token exposure. |
| Upload of active content | Malware stored and later opened by staff. | Type and magic-byte allowlist, UUID keys, scanner hook that will not claim "clean" by default. |
| Float rounding on tax | Paise differences and false mismatches. | `NUMERIC` in the database. `Decimal` in Python. Not used for money yet because Phase 1 stores no amounts; the types are the rule for the next schema. |
| Refresh cookie theft | Session hijack. | httpOnly, rotated, hashed at rest, revocable. Access token is memory-only in the browser. |
| Open self-serve registration | Junk tenants and mailbox abuse. | Rate limit. Email verification before login. Super admin is not self-serve. |
| Role stored only in the JWT | Revocation waits for expiry. | Every request reloads membership or engagement and requires the role claim to match. |
| Schema big-bang | Unreviewable migration, fake modules. | Phase 1 tables only. Later tables are documented, not migrated. |
| Due dates hardcoded to the 11th or 20th | Wrong reminders in a month with an extension. | Dashboard reports deadlines as unavailable until the calendar module loads verified dates. |
| Operator super admin | Broad access if the bootstrap password leaks. | No default password in the image. Bootstrap runs only when both env vars are set and no platform admin exists. Actions are audited. |
| Multi-worker rate limit without Redis | Weaker throttle. | Compose includes Redis. Fallback is logged. |

## Dependencies to watch

- Authorised GSP/ASP and IRP contracts. Nothing in Phases 5 or 7 can go live on a sandbox key.
- A decision on the OCR provider and whether invoice text leaves India. That is a contractual and DPDP question, not only a library choice.
- Statutory retention versus a customer's deletion request. Needs a written policy before tenant purge exists.
- Current e-invoice schema version (the IRP JSON schema moves). The payload builder must pin a schema version in configuration.
