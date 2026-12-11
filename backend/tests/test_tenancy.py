from datetime import date

from app.gst.calendar import financial_year_bounds
from tests.helpers import PASSWORD, auth, register_and_login

GSTIN = "27AAPFU0939F1ZV"


def test_company_isolation(client):
    token_a = register_and_login(client, "a@example.com", organization_name="Alpha Synthetic")
    companies = client.get("/api/v1/companies", headers=auth(token_a))
    assert companies.status_code == 200
    company_a = companies.json()["items"][0]["id"]

    token_b = register_and_login(client, "b@example.com", organization_name="Beta Synthetic")
    hidden = client.get(f"/api/v1/companies/{company_a}", headers=auth(token_b))
    assert hidden.status_code == 404
    own = client.get("/api/v1/companies", headers=auth(token_b))
    assert own.json()["total"] == 1
    assert own.json()["items"][0]["legal_name"] == "Beta Synthetic"


def test_gstin_is_stored_unverified_and_rejects_a_bad_checksum(client):
    token = register_and_login(client, "gstin@example.com", organization_name="Checksum Traders", pan="AAPFU0939F")
    company_id = client.get("/api/v1/companies", headers=auth(token)).json()["items"][0]["id"]
    created = client.post(
        f"/api/v1/companies/{company_id}/gst-registrations",
        headers=auth(token),
        json={
            "gstin": GSTIN,
            "legal_name": "Checksum Traders",
            "registration_type": "regular",
        },
    )
    assert created.status_code == 201, created.text
    body = created.json()
    assert body["status"] == "unknown"
    assert body["verification_status"] == "unverified"
    assert body["state_code"] == "27"
    assert body["verification_source"] is None

    invalid = client.post(
        f"/api/v1/companies/{company_id}/gst-registrations",
        headers=auth(token),
        json={"gstin": "27AAPFU0939F1ZX", "legal_name": "Checksum Traders", "registration_type": "regular"},
    )
    assert invalid.status_code == 422

    check = client.post("/api/v1/reference/gstin/validate", json={"gstin": GSTIN})
    assert check.json()["registration_active"] is None
    assert check.json()["checksum_valid"] is True


def test_pan_must_match_gstin(client):
    token = register_and_login(
        client,
        "pan@example.com",
        organization_name="PAN Clash",
        pan="AAAAA0000A",
    )
    company_id = client.get("/api/v1/companies", headers=auth(token)).json()["items"][0]["id"]
    response = client.post(
        f"/api/v1/companies/{company_id}/gst-registrations",
        headers=auth(token),
        json={"gstin": GSTIN, "legal_name": "PAN Clash", "registration_type": "regular"},
    )
    assert response.status_code == 422


def test_ca_accountant_sees_only_assigned_clients(client):
    admin = register_and_login(
        client,
        "partner@example.com",
        account_type="ca_firm",
        organization_name="Synthetic and Co",
    )
    first = client.post(
        "/api/v1/companies",
        headers=auth(admin),
        json=_company("First Client", "560001"),
    )
    second = client.post(
        "/api/v1/companies",
        headers=auth(admin),
        json=_company("Second Client", "400001", city="Mumbai", state_code="27"),
    )
    assert first.status_code == 201, first.text
    assert second.status_code == 201, second.text

    invited = client.post(
        "/api/v1/users",
        headers=auth(admin),
        json={"email": "staff@example.com", "full_name": "Staff Member", "role": "ca_accountant"},
    )
    assert invited.status_code == 201, invited.text
    accepted = client.post(
        "/api/v1/auth/accept-invite",
        json={"token": invited.json()["dev_token"], "password": PASSWORD},
    )
    assert accepted.status_code == 200, accepted.text
    staff_login = client.post("/api/v1/auth/login", json={"email": "staff@example.com", "password": PASSWORD})
    staff = staff_login.json()["access_token"]

    before = client.get("/api/v1/companies", headers=auth(staff))
    assert before.json()["total"] == 0
    blocked = client.get(f"/api/v1/companies/{first.json()['id']}", headers=auth(staff))
    assert blocked.status_code == 404

    assignment = client.post(
        f"/api/v1/companies/{first.json()['id']}/assignments",
        headers=auth(admin),
        json={"user_id": invited.json()["user_id"], "role": "ca_accountant"},
    )
    assert assignment.status_code == 201, assignment.text
    after = client.get("/api/v1/companies", headers=auth(staff))
    assert after.json()["total"] == 1
    assert after.json()["items"][0]["legal_name"] == "First Client"
    still_hidden = client.get(f"/api/v1/companies/{second.json()['id']}", headers=auth(staff))
    assert still_hidden.status_code == 404


def test_read_only_cannot_create_a_client(client):
    admin = register_and_login(client, "admin@example.com", account_type="ca_firm", organization_name="Read Firm")
    invited = client.post(
        "/api/v1/users",
        headers=auth(admin),
        json={"email": "viewer@example.com", "full_name": "Viewer", "role": "read_only"},
    )
    client.post("/api/v1/auth/accept-invite", json={"token": invited.json()["dev_token"], "password": PASSWORD})
    login = client.post("/api/v1/auth/login", json={"email": "viewer@example.com", "password": PASSWORD})
    denied = client.post(
        "/api/v1/companies",
        headers=auth(login.json()["access_token"]),
        json=_company("Should Fail", "560001"),
    )
    assert denied.status_code == 403


def test_dashboard_does_not_invent_tax_figures(client):
    token = register_and_login(client, "dash@example.com")
    company_id = client.get("/api/v1/companies", headers=auth(token)).json()["items"][0]["id"]
    years = client.get(f"/api/v1/companies/{company_id}/financial-years", headers=auth(token))
    _start, _end, label = financial_year_bounds(date.today())
    labels = {item["label"] for item in years.json()}
    assert label in labels
    summary = client.get(
        "/api/v1/dashboard/summary",
        headers=auth(token),
        params={"financial_year": label, "period_from": "2026-04-01", "period_to": "2026-12-07"},
    )
    assert summary.status_code == 200, summary.text
    body = summary.json()
    assert body["company_count"] == 1
    assert body["metrics"]["eligible_itc"]["available"] is False
    assert body["metrics"]["deadlines"]["available"] is False
    assert body["registrations_by_state"] == []


def test_certificate_upload_and_cross_tenant_download(client):
    owner = register_and_login(client, "docs@example.com", organization_name="Doc Co", pan="AAPFU0939F")
    company_id = client.get("/api/v1/companies", headers=auth(owner)).json()["items"][0]["id"]
    gst = client.post(
        f"/api/v1/companies/{company_id}/gst-registrations",
        headers=auth(owner),
        json={"gstin": GSTIN, "legal_name": "Doc Co", "registration_type": "regular"},
    )
    uploaded = client.post(
        f"/api/v1/gst-registrations/{gst.json()['id']}/documents",
        headers=auth(owner),
        files={"file": ("reg.pdf", b"%PDF-1.4 synthetic", "application/pdf")},
    )
    assert uploaded.status_code == 201, uploaded.text
    assert uploaded.json()["scan_status"] == "not_configured"
    fetched = client.get(f"/api/v1/documents/{uploaded.json()['id']}/content", headers=auth(owner))
    assert fetched.status_code == 200
    assert fetched.content.startswith(b"%PDF")

    rejected = client.post(
        f"/api/v1/gst-registrations/{gst.json()['id']}/documents",
        headers=auth(owner),
        files={"file": ("note.txt", b"hello", "text/plain")},
    )
    assert rejected.status_code == 415

    other = register_and_login(client, "other-docs@example.com")
    stolen = client.get(f"/api/v1/documents/{uploaded.json()['id']}/content", headers=auth(other))
    assert stolen.status_code == 404


def test_login_requires_verification_and_refresh_rotates(client):
    created = client.post(
        "/api/v1/auth/register",
        json={
            "full_name": "Asha Mehta",
            "email": "fresh@example.com",
            "password": PASSWORD,
            "account_type": "ca_firm",
            "organization_name": "Fresh Firm",
        },
    )
    early = client.post("/api/v1/auth/login", json={"email": "fresh@example.com", "password": PASSWORD})
    assert early.status_code == 403
    client.post("/api/v1/auth/verify-email", json={"token": created.json()["dev_token"]})
    signed = client.post("/api/v1/auth/login", json={"email": "fresh@example.com", "password": PASSWORD})
    assert signed.status_code == 200
    first_cookie = client.cookies.get("gst_refresh")
    refreshed = client.post("/api/v1/auth/refresh", headers={"X-GST-Client": "web"})
    assert refreshed.status_code == 200, refreshed.text
    assert refreshed.json()["access_token"]
    assert client.cookies.get("gst_refresh") != first_cookie
    client.cookies.set("gst_refresh", first_cookie)
    replay = client.post("/api/v1/auth/refresh", headers={"X-GST-Client": "web"})
    assert replay.status_code == 401


def test_financial_year_label_uses_april(client):
    token = register_and_login(client, "fy@example.com")
    company_id = client.get("/api/v1/companies", headers=auth(token)).json()["items"][0]["id"]
    added = client.post(
        f"/api/v1/companies/{company_id}/financial-years",
        headers=auth(token),
        json={"start_year": 2024},
    )
    assert added.status_code == 201
    assert added.json()["start_date"] == date(2024, 4, 1).isoformat()
    assert added.json()["end_date"] == date(2025, 3, 31).isoformat()


def _company(name: str, pincode: str, city: str = "Bengaluru", state_code: str = "29") -> dict:
    return {
        "legal_name": name,
        "address_line1": "1 Synthetic Street",
        "city": city,
        "state_code": state_code,
        "pincode": pincode,
    }
