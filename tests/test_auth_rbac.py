from fastapi import status


def test_health_check(client):
    """Verify health check endpoint returns 200 and database/scheduler info."""
    resp = client.get("/health")
    assert resp.status_code == status.HTTP_200_OK
    data = resp.json()
    assert data["status"] in ("healthy", "degraded")
    assert "vault_database" in data


def test_login_flow_and_audit(client):
    """Verify valid login returns JWT and invalid login returns 401."""
    # Valid login
    resp = client.post(
        "/auth/login",
        json={"username": "admin", "password": "Admin123456!"},
    )
    assert resp.status_code == status.HTTP_200_OK
    data = resp.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert data["user"]["role"] == "admin"

    # Invalid login
    resp_bad = client.post(
        "/auth/login",
        json={"username": "admin", "password": "WrongPassword!"},
    )
    assert resp_bad.status_code == status.HTTP_401_UNAUTHORIZED


def test_admin_registers_user(client, admin_token):
    """Admin can register new users with roles."""
    headers = {"Authorization": f"Bearer {admin_token}"}
    resp = client.post(
        "/auth/register",
        headers=headers,
        json={
            "username": "new_dev",
            "password": "Password123!",
            "role": "developer",
        },
    )
    assert resp.status_code == status.HTTP_201_CREATED
    assert resp.json()["username"] == "new_dev"
    assert resp.json()["role"] == "developer"


def test_developer_cannot_register_user(client, developer_token):
    """Developer role cannot register new users (403 Forbidden)."""
    headers = {"Authorization": f"Bearer {developer_token}"}
    resp = client.post(
        "/auth/register",
        headers=headers,
        json={
            "username": "unauthorized_user",
            "password": "Password123!",
            "role": "readonly",
        },
    )
    assert resp.status_code == status.HTTP_403_FORBIDDEN


def test_password_complexity_enforcement(client, admin_token):
    """Weak passwords without uppercase, digit or symbol are rejected with 422."""
    headers = {"Authorization": f"Bearer {admin_token}"}
    resp = client.post(
        "/auth/register",
        headers=headers,
        json={
            "username": "weak_user",
            "password": "simplepassword",
            "role": "developer",
        },
    )
    assert resp.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY


def test_rbac_secret_deletion(client, admin_token, developer_token, readonly_token):
    """Only admin can delete secrets; developer and readonly get 403."""
    # Create a secret first
    admin_hdr = {"Authorization": f"Bearer {admin_token}"}
    dev_hdr = {"Authorization": f"Bearer {developer_token}"}
    ro_hdr = {"Authorization": f"Bearer {readonly_token}"}

    client.post(
        "/secrets",
        headers=admin_hdr,
        json={"name": "TO_DELETE_SECRET", "value": "secret_value_123"},
    )

    # Readonly attempts delete -> 403
    ro_del = client.delete("/secrets/TO_DELETE_SECRET", headers=ro_hdr)
    assert ro_del.status_code == status.HTTP_403_FORBIDDEN

    # Developer attempts delete -> 403
    dev_del = client.delete("/secrets/TO_DELETE_SECRET", headers=dev_hdr)
    assert dev_del.status_code == status.HTTP_403_FORBIDDEN

    # Admin deletes -> 204
    adm_del = client.delete("/secrets/TO_DELETE_SECRET", headers=admin_hdr)
    assert adm_del.status_code == status.HTTP_204_NO_CONTENT
