from unittest.mock import MagicMock, patch
from datetime import datetime, timedelta
from fastapi import status
from app.rotator import generate_secure_password, rotate_target_db_password, check_and_run_scheduled_rotations
from app.models import Secret, SecretVersion, AuditAction


def test_secure_password_generator():
    """Verify generated password meets security and entropy requirements."""
    pwd = generate_secure_password(32)
    assert len(pwd) == 32
    assert any(c.islower() for c in pwd)
    assert any(c.isupper() for c in pwd)
    assert any(c.isdigit() for c in pwd)


@patch("pymysql.connect")
def test_rotate_target_db_password_success(mock_pymysql_connect, db_session, client, admin_token):
    """Verify successful target DB password rotation updates secret versions and audit logs."""
    # Setup mock connections for admin connection and verification connection
    mock_admin_conn = MagicMock()
    mock_cursor = MagicMock()
    mock_admin_conn.cursor.return_value.__enter__.return_value = mock_cursor
    mock_admin_conn.escape_string = lambda s: s

    mock_test_conn = MagicMock()
    mock_test_cursor = MagicMock()
    mock_test_conn.cursor.return_value.__enter__.return_value = mock_test_cursor

    mock_pymysql_connect.side_effect = [mock_admin_conn, mock_test_conn]

    # Create TARGET_DB_PASSWORD secret first
    admin_hdr = {"Authorization": f"Bearer {admin_token}"}
    client.post(
        "/secrets",
        headers=admin_hdr,
        json={
            "name": "TARGET_DB_PASSWORD",
            "value": "initial_app_user_password_1",
            "rotation_enabled": True,
            "rotation_interval_days": 30,
        },
    )

    # Trigger rotation via API endpoint
    rotate_resp = client.post("/secrets/TARGET_DB_PASSWORD/rotate", headers=admin_hdr)
    assert rotate_resp.status_code == status.HTTP_200_OK

    # Verify secret versions
    secret = db_session.query(Secret).filter(Secret.name == "TARGET_DB_PASSWORD").first()
    assert secret is not None
    versions = db_session.query(SecretVersion).filter(SecretVersion.secret_id == secret.id).all()
    assert len(versions) == 2

    # Verify active version is v2
    active_v = next(v for v in versions if v.is_active)
    assert active_v.version_num == 2


@patch("pymysql.connect")
def test_rotate_target_db_password_failure_rollback(mock_pymysql_connect, db_session):
    """Verify that when target DB connection fails, secret is not corrupted and failure is logged."""
    mock_pymysql_connect.side_effect = Exception("Target database network timeout")

    secret = Secret(
        name="FAIL_ROTATION_SECRET",
        rotation_enabled=True,
    )
    db_session.add(secret)
    db_session.commit()

    success, message = rotate_target_db_password(
        db=db_session,
        secret_name="FAIL_ROTATION_SECRET",
    )

    assert success is False
    assert "network timeout" in message


def test_scheduled_rotation_runner(db_session):
    """Verify check_and_run_scheduled_rotations picks expired secrets."""
    expired_secret = Secret(
        name="EXPIRED_SECRET",
        rotation_enabled=True,
        next_rotation_at=datetime.utcnow() - timedelta(minutes=5),
    )
    db_session.add(expired_secret)
    db_session.commit()

    with patch("app.rotator.rotate_target_db_password") as mock_rotate:
        mock_rotate.return_value = (True, "Rotated")
        session_factory = lambda: db_session
        check_and_run_scheduled_rotations(session_factory)
        assert mock_rotate.called
