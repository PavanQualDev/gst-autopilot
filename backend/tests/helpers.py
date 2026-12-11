from fastapi.testclient import TestClient

PASSWORD = "correct-horse-9"


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def register_and_login(client: TestClient, email: str, account_type: str = "company", **extra) -> str:
    body = {
        "full_name": "Asha Mehta",
        "email": email,
        "password": PASSWORD,
        "account_type": account_type,
        "organization_name": extra.pop("organization_name", "Synthetic Traders"),
    }
    if account_type == "company":
        body.update(
            {
                "address_line1": "12 Residency Road",
                "city": "Bengaluru",
                "state_code": "29",
                "pincode": "560001",
            }
        )
    body.update(extra)
    created = client.post("/api/v1/auth/register", json=body)
    assert created.status_code == 201, created.text
    verified = client.post("/api/v1/auth/verify-email", json={"token": created.json()["dev_token"]})
    assert verified.status_code == 200, verified.text
    signed_in = client.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert signed_in.status_code == 200, signed_in.text
    return signed_in.json()["access_token"]
