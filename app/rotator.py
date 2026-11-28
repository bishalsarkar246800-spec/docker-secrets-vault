import logging
import re
import secrets
import string
from datetime import datetime, timezone, timedelta
from typing import Optional
import pymysql
import pymysql.converters
from sqlalchemy.orm import Session
from app.config import settings
from app.crypto import crypto_service
from app.models import Secret, SecretVersion, AuditAction
from app.audit import log_audit_event

logger = logging.getLogger("vault.rotator")

# Safe identifier pattern for MySQL usernames and databases (alphanumeric and underscore)
SAFE_IDENTIFIER_PATTERN = re.compile(r"^[a-zA-Z0-9_]{1,64}$")


def validate_identifier(name: str, field_name: str = "identifier") -> str:
    """Strictly validates MySQL identifiers to prevent SQL injection in DDL queries."""
    if not name or not SAFE_IDENTIFIER_PATTERN.match(name):
        raise ValueError(f"Invalid characters or length in MySQL {field_name}: '{name}'")
    return name


def generate_secure_password(length: int = 32) -> str:
    """
    Generates a cryptographically strong 32-character password
    containing letters, digits, and safe special characters.
    """
    safe_symbols = "!@#$%^&*()-_=+[]{}<>"
    alphabet = string.ascii_letters + string.digits + safe_symbols
    while True:
        password = "".join(secrets.choice(alphabet) for _ in range(length))
        # Ensure it contains at least one lowercase, uppercase, digit, and symbol
        if (
            any(c.islower() for c in password)
            and any(c.isupper() for c in password)
            and any(c.isdigit() for c in password)
            and any(c in safe_symbols for c in password)
        ):
            return password


def rotate_target_db_password(
    db: Session,
    secret_name: str = "TARGET_DB_PASSWORD",
    user_id: Optional[int] = None,
    ip_address: str = "127.0.0.1",
) -> tuple[bool, str]:
    """
    Executes live rotation of the simulated application database user password:
    1. Generates fresh secure 32-character password.
    2. Connects to target_db as root/admin.
    3. Runs ALTER USER 'app_user'@'%' IDENTIFIED BY '<new_password>'; FLUSH PRIVILEGES;
    4. Connects to target_db as app_user with new password to verify.
    5. Saves new encrypted version in vault_db and deactivates old versions.
    6. Logs ROTATE audit log (or FAILURE upon error) with rollback.
    """
    secret = db.query(Secret).filter(Secret.name == secret_name).first()
    if not secret:
        msg = f"Secret '{secret_name}' does not exist in vault."
        logger.error(msg)
        return False, msg

    new_password = generate_secure_password(32)
    target_host = settings.TARGET_DB_HOST
    target_port = settings.TARGET_DB_PORT
    admin_user = settings.TARGET_DB_ADMIN_USER
    admin_pass = settings.TARGET_DB_ADMIN_PASSWORD
    app_user = settings.TARGET_DB_APP_USER
    target_db_name = settings.TARGET_DB_NAME

    # Validate identifiers against SQL injection before running DDL
    try:
        validated_app_user = validate_identifier(app_user, "app_user")
    except ValueError as val_err:
        err_msg = str(val_err)
        logger.error(err_msg)
        return False, err_msg

    # Step 1: Connect to target_db as admin and alter user password
    try:
        admin_conn = pymysql.connect(
            host=target_host,
            port=target_port,
            user=admin_user,
            password=admin_pass,
            database=target_db_name,
            connect_timeout=10,
        )
        with admin_conn.cursor() as cursor:
            # Safely alter password for target user with double escaping
            escaped_pass = pymysql.converters.escape_string(new_password)
            cursor.execute(f"ALTER USER `{validated_app_user}`@'%' IDENTIFIED BY '{escaped_pass}';")
            cursor.execute("FLUSH PRIVILEGES;")
        admin_conn.commit()
        admin_conn.close()
    except Exception as exc:
        err_msg = f"Failed to alter password on target_db: {str(exc)}"
        logger.error(err_msg)
        log_audit_event(
            db=db,
            action=AuditAction.ROTATE,
            ip_address=ip_address,
            status="FAILURE",
            user_id=user_id,
            secret_id=secret.id,
            secret_name=secret.name,
            details=f"Target DB password update failed: {type(exc).__name__}",
        )
        return False, err_msg

    # Step 2: Verify target connection with new password
    try:
        test_conn = pymysql.connect(
            host=target_host,
            port=target_port,
            user=app_user,
            password=new_password,
            database=target_db_name,
            connect_timeout=10,
        )
        with test_conn.cursor() as cursor:
            cursor.execute("SELECT 1;")
        test_conn.close()
    except Exception as exc:
        err_msg = f"Verification of rotated password failed on target_db: {str(exc)}"
        logger.critical(err_msg)
        log_audit_event(
            db=db,
            action=AuditAction.ROTATE,
            ip_address=ip_address,
            status="FAILURE",
            user_id=user_id,
            secret_id=secret.id,
            secret_name=secret.name,
            details="Password verification failed after ALTER USER",
        )
        return False, err_msg

    # Step 3: Encrypt and persist new version in vault_db
    try:
        ciphertext_b64, nonce_b64 = crypto_service.encrypt(new_password)

        # Determine next version number
        latest_version = (
            db.query(SecretVersion)
            .filter(SecretVersion.secret_id == secret.id)
            .order_by(SecretVersion.version_num.desc())
            .first()
        )
        next_ver = (latest_version.version_num + 1) if latest_version else 1

        # Mark all previous versions inactive
        db.query(SecretVersion).filter(SecretVersion.secret_id == secret.id).update(
            {"is_active": False}
        )

        new_version = SecretVersion(
            secret_id=secret.id,
            version_num=next_ver,
            encrypted_value=ciphertext_b64,
            nonce=nonce_b64,
            is_active=True,
        )
        db.add(new_version)

        # Update rotation timestamp using timezone-aware UTC
        now_utc = datetime.now(timezone.utc)
        interval = secret.rotation_interval_days or 30
        secret.next_rotation_at = now_utc + timedelta(days=interval)
        secret.updated_at = now_utc

        log_audit_event(
            db=db,
            action=AuditAction.ROTATE,
            ip_address=ip_address,
            status="SUCCESS",
            user_id=user_id,
            secret_id=secret.id,
            secret_name=secret.name,
            details=f"Rotated to version {next_ver}. Next rotation in {interval} days.",
            commit=False,
        )

        db.commit()
        logger.info(f"Successfully rotated secret '{secret.name}' to version {next_ver}.")
        return True, f"Successfully rotated to version {next_ver}."
    except Exception as exc:
        db.rollback()
        err_msg = f"Failed to persist rotated secret in vault_db: {str(exc)}"
        logger.error(err_msg)
        log_audit_event(
            db=db,
            action=AuditAction.ROTATE,
            ip_address=ip_address,
            status="FAILURE",
            user_id=user_id,
            secret_id=secret.id,
            secret_name=secret.name,
            details="Vault DB persistence failure during rotation",
        )
        return False, err_msg


def check_and_run_scheduled_rotations(db_session_factory):
    """
    Scheduled job executed periodically by APScheduler.
    Inspects all secrets with rotation_enabled = True and next_rotation_at <= UTC now.
    """
    db = db_session_factory()
    try:
        now = datetime.now(timezone.utc)
        expired_secrets = (
            db.query(Secret)
            .filter(Secret.rotation_enabled.is_(True), Secret.next_rotation_at <= now)
            .all()
        )

        for sec in expired_secrets:
            logger.info(f"Running automated rotation for secret '{sec.name}'...")
            rotate_target_db_password(
                db=db,
                secret_name=sec.name,
                user_id=None,
                ip_address="system-scheduler",
            )
    except Exception as exc:
        logger.error(f"Error in scheduled rotation runner: {exc}", exc_info=True)
    finally:
        db.close()
