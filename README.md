# GST Autopilot

Multi-tenant SaaS foundation for Indian GST operations: firms and companies, GSTIN checks, roles, and an audit trail. Invoice processing, GSTR-2B reconciliation, return preparation, and e-invoice IRN come in later phases. This build does not file returns and does not invent tax totals.

The design notes are in `docs/`:

- [Architecture](docs/ARCHITECTURE.md)
- [Database](docs/DATABASE.md)
- [API](docs/API.md)
- [Roadmap](docs/ROADMAP.md)
- [GST rules that still need a source](docs/GST_RULES.md)
- [Integrations](docs/INTEGRATIONS.md)
- [Risks](docs/RISKS.md)

## Local setup

Requirements: Docker, Python 3.12, Node 22.

```bash
cp .env.example backend/.env
docker compose up -d postgres redis
cd backend
python3 -m venv .venv
. .venv/bin/activate
pip install -r requirements-dev.txt
alembic upgrade head
uvicorn app.main:app --reload
```

In another shell:

```bash
cd frontend
npm install
npm run dev
```

API: http://localhost:8000/docs  
App: http://localhost:3000

The web app calls `/api` on its own origin. In development, Next.js proxies that to `API_PROXY_TARGET` (default `http://127.0.0.1:8000`). Set `NEXT_PUBLIC_API_URL` only when the browser should call the API host directly.

`EXPOSE_DEV_TOKENS=true` is for development only. Registration and invite responses then include `dev_token`, and the screens show it. Production startup refuses that flag. The sample `SECRET_KEY` is refused in production as well.

Postgres also creates `gst_autopilot_test`. From `backend/`:

```bash
pytest
```

`docker compose up` starts the API, worker, and web UI as well. Compose points the API at the `postgres` service even if `.env` says localhost.

## Phase 1 behaviour worth knowing

- A GSTIN checksum does not mark the registration active. Status stays `unknown` and verification stays `unverified`.
- A CA accountant sees a client only after an assignment.
- Company data for one tenant is not returned to another; out-of-scope ids are 404.
- The dashboard counts companies and GSTINs from the database. Output tax, ITC, reconciliation, deadlines, and e-invoice status are reported as not available.
- `gst_rule_sets` is empty. Tax maths is not hardcoded while the rules are unverified.
- Uploaded certificates are stored under a generated key. `scan_status` is `not_configured` until a malware scanner is connected. That is not a clean verdict.

## Tests

Authentication, tenant isolation, assignment scope, GSTIN checksum (including `27AAPFU0939F1ZV`), PAN mismatch, financial years, certificate upload, and refresh-token rotation.
# gst-autopilot
