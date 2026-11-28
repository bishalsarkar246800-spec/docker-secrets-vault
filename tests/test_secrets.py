from fastapi import status


def test_secret_lifecycle_crud_versioning(client, admin_token, readonly_token):
    """Full lifecycle: CREATE -> LIST -> READ -> UPDATE (v2) -> ROLLBACK (v1) -> AUDIT."""
    admin_hdr = {"Authorization": f"Bearer {admin_token}"}
    ro_hdr = {"Authorization": f"Bearer {readonly_token}"}

    secret_name = "STRIPE_API_KEY"

    # 1. CREATE Secret
    create_resp = client.post(
        "/secrets",
        headers=admin_hdr,
        json={
            "name": secret_name,
            "value": "sk_live_initial_token_123",
            "description": "Production Stripe API Key",
            "rotation_enabled": False,
        },
    )
    assert create_resp.status_code == status.HTTP_201_CREATED
    data = create_resp.json()
    assert data["name"] == secret_name
    assert "value" not in data  # Decrypted value never in creation/metadata response

    # 2. LIST Secrets (Metadata only)
    list_resp = client.get("/secrets", headers=ro_hdr)
    assert list_resp.status_code == status.HTTP_200_OK
    secrets_list = list_resp.json()
    found = next((s for s in secrets_list if s["name"] == secret_name), None)
    assert found is not None
    assert "value" not in found

    # 3. READ Secret (Decrypted in memory)
    read_resp = client.get(f"/secrets/{secret_name}", headers=ro_hdr)
    assert read_resp.status_code == status.HTTP_200_OK
    read_data = read_resp.json()
    assert read_data["value"] == "sk_live_initial_token_123"
    assert read_data["version_num"] == 1

    # 4. UPDATE Secret (creates v2)
    update_resp = client.put(
        f"/secrets/{secret_name}",
        headers=admin_hdr,
        json={"value": "sk_live_updated_token_456"},
    )
    assert update_resp.status_code == status.HTTP_200_OK

    # 5. READ updated secret (must return v2)
    read_v2 = client.get(f"/secrets/{secret_name}", headers=admin_hdr)
    assert read_v2.status_code == status.HTTP_200_OK
    assert read_v2.json()["value"] == "sk_live_updated_token_456"
    assert read_v2.json()["version_num"] == 2

    # 6. Check Versions history
    vers_resp = client.get(f"/secrets/{secret_name}/versions", headers=admin_hdr)
    assert vers_resp.status_code == status.HTTP_200_OK
    versions = vers_resp.json()
    assert len(versions) == 2
    # Active version is 2
    v2 = next(v for v in versions if v["version_num"] == 2)
    v1 = next(v for v in versions if v["version_num"] == 1)
    assert v2["is_active"] is True
    assert v1["is_active"] is False

    # 7. ROLLBACK to version 1
    rb_resp = client.post(f"/secrets/{secret_name}/rollback/1", headers=admin_hdr)
    assert rb_resp.status_code == status.HTTP_200_OK

    # 8. READ after rollback (must return v1 plaintext)
    read_rb = client.get(f"/secrets/{secret_name}", headers=admin_hdr)
    assert read_rb.status_code == status.HTTP_200_OK
    assert read_rb.json()["value"] == "sk_live_initial_token_123"
    assert read_rb.json()["version_num"] == 1


def test_audit_logs_recorded_and_paginated(client, admin_token, developer_token):
    """Verify that audit logs are recorded for actions and accessible by admin."""
    admin_hdr = {"Authorization": f"Bearer {admin_token}"}
    dev_hdr = {"Authorization": f"Bearer {developer_token}"}

    # Perform an audited action in this test session
    client.post(
        "/secrets",
        headers=admin_hdr,
        json={"name": "AUDIT_TEST_SECRET", "value": "sk_live_audit_test_value"},
    )

    # Query audit logs
    logs_resp = client.get("/audit-logs?limit=50", headers=admin_hdr)
    assert logs_resp.status_code == status.HTTP_200_OK
    logs_data = logs_resp.json()
    assert "total" in logs_data
    assert "logs" in logs_data
    assert len(logs_data["logs"]) > 0

    # Ensure details never contain plaintext passwords/tokens
    for entry in logs_data["logs"]:
        if entry["details"]:
            assert "sk_live" not in entry["details"]

    # Developer cannot view audit logs
    dev_resp = client.get("/audit-logs", headers=dev_hdr)
    assert dev_resp.status_code == status.HTTP_403_FORBIDDEN


def test_export_dotenv_and_backup(client, admin_token, developer_token):
    """Test enterprise .env export and encrypted backup generation."""
    admin_hdr = {"Authorization": f"Bearer {admin_token}"}
    dev_hdr = {"Authorization": f"Bearer {developer_token}"}

    # Create secret
    client.post(
        "/secrets",
        headers=admin_hdr,
        json={"name": "DATABASE_HOST", "value": "production-cluster.internal"},
    )

    # Export .env
    env_resp = client.get("/secrets/export/env", headers=admin_hdr)
    assert env_resp.status_code == status.HTTP_200_OK
    assert "DATABASE_HOST=production-cluster.internal" in env_resp.text

    # Developer cannot export all secrets as .env (Admin only)
    dev_export = client.get("/secrets/export/env", headers=dev_hdr)
    assert dev_export.status_code == status.HTTP_403_FORBIDDEN

    # Export disaster recovery backup
    backup_resp = client.get("/secrets/export/backup", headers=admin_hdr)
    assert backup_resp.status_code == status.HTTP_200_OK
    data = backup_resp.json()
    assert "vault_backup" in data
    assert data["count"] > 0


def test_search_secrets(client, admin_token):
    """Test secret filtering via query parameter."""
    admin_hdr = {"Authorization": f"Bearer {admin_token}"}

    client.post(
        "/secrets",
        headers=admin_hdr,
        json={"name": "SEARCHABLE_SECRET_ALPHA", "value": "val1"},
    )
    client.post(
        "/secrets",
        headers=admin_hdr,
        json={"name": "ANOTHER_SECRET_BETA", "value": "val2"},
    )

    # Search for ALPHA
    res = client.get("/secrets?search=ALPHA", headers=admin_hdr)
    assert res.status_code == status.HTTP_200_OK
    names = [s["name"] for s in res.json()]
    assert "SEARCHABLE_SECRET_ALPHA" in names
    assert "ANOTHER_SECRET_BETA" not in names
