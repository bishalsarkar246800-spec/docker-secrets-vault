from datetime import datetime, timezone, timedelta
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, Request
from sqlalchemy.orm import Session
from app.database import get_db
from app.models import Secret, SecretVersion, User, UserRole, AuditAction
from app.schemas import (
    SecretCreate,
    SecretUpdate,
    SecretMetadataResponse,
    SecretDetailResponse,
    SecretVersionResponse,
    SecretRollbackRequest,
)
from app.crypto import crypto_service
from app.auth import RoleChecker, get_client_ip
from app.audit import log_audit_event
from app.rotator import rotate_target_db_password

router = APIRouter(prefix="/secrets", tags=["Secrets Management"])


@router.post(
    "",
    response_model=SecretMetadataResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_secret(
    secret_req: SecretCreate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(RoleChecker([UserRole.ADMIN, UserRole.DEVELOPER])),
):
    """Creates a new secret and encrypts its initial version (v1)."""
    ip_addr = get_client_ip(request)

    # Check for duplicate secret name
    existing = db.query(Secret).filter(Secret.name == secret_req.name).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=f"Secret with name '{secret_req.name}' already exists.",
        )

    # Encrypt the initial secret value
    ciphertext_b64, nonce_b64 = crypto_service.encrypt(secret_req.value)

    next_rotation = None
    if secret_req.rotation_enabled and secret_req.rotation_interval_days:
        next_rotation = datetime.now(timezone.utc) + timedelta(days=secret_req.rotation_interval_days)

    new_secret = Secret(
        name=secret_req.name,
        description=secret_req.description,
        owner_id=current_user.id,
        rotation_enabled=secret_req.rotation_enabled,
        rotation_interval_days=secret_req.rotation_interval_days,
        next_rotation_at=next_rotation,
    )
    db.add(new_secret)
    db.flush()  # Flush to obtain new_secret.id

    first_version = SecretVersion(
        secret_id=new_secret.id,
        version_num=1,
        encrypted_value=ciphertext_b64,
        nonce=nonce_b64,
        is_active=True,
    )
    db.add(first_version)

    log_audit_event(
        db=db,
        action=AuditAction.CREATE,
        ip_address=ip_addr,
        status="SUCCESS",
        user_id=current_user.id,
        secret_id=new_secret.id,
        secret_name=new_secret.name,
        details="Initial secret created (version 1)",
        commit=False,
    )

    db.commit()
    db.refresh(new_secret)
    return new_secret


@router.get("", response_model=List[SecretMetadataResponse])
def list_secrets(
    search: Optional[str] = None,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        RoleChecker([UserRole.ADMIN, UserRole.DEVELOPER, UserRole.READONLY])
    ),
):
    """Lists secret metadata with optional search filter (Decrypted values strictly excluded)."""
    query = db.query(Secret)
    if search:
        query = query.filter(Secret.name.ilike(f"%{search}%"))
    secrets = query.order_by(Secret.created_at.desc()).all()
    return secrets


@router.get("/export/env")
def export_secrets_as_dotenv(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(RoleChecker([UserRole.ADMIN])),
):
    """
    Enterprise Feature: Exports all active secrets as a standard .env format string.
    Solves the #1 developer complaint of having to manually copy 20 individual keys.
    """
    ip_addr = get_client_ip(request)
    secrets = db.query(Secret).all()
    env_lines = []

    for sec in secrets:
        active_v = (
            db.query(SecretVersion)
            .filter(SecretVersion.secret_id == sec.id, SecretVersion.is_active.is_(True))
            .first()
        )
        if active_v:
            try:
                decrypted = crypto_service.decrypt(active_v.encrypted_value, active_v.nonce)
                env_lines.append(f"{sec.name}={decrypted}")
            except Exception:
                env_lines.append(f"# {sec.name}=ERROR_DECRYPTING")

    log_audit_event(
        db=db,
        action=AuditAction.READ,
        ip_address=ip_addr,
        status="SUCCESS",
        user_id=current_user.id,
        details=f"Admin exported {len(env_lines)} secrets as .env format",
    )

    content = "\n".join(env_lines) + "\n"
    from fastapi.responses import PlainTextResponse
    return PlainTextResponse(content=content, media_type="text/plain")


@router.get("/export/backup")
def export_encrypted_vault_backup(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(RoleChecker([UserRole.ADMIN])),
):
    """
    Enterprise Feature: Exports an encrypted JSON backup file of all secret versions & metadata.
    Does NOT expose plaintext secrets—exports ciphertext + nonces for disaster recovery.
    """
    ip_addr = get_client_ip(request)
    secrets = db.query(Secret).all()
    backup_data = []

    for sec in secrets:
        versions = (
            db.query(SecretVersion)
            .filter(SecretVersion.secret_id == sec.id)
            .order_by(SecretVersion.version_num.asc())
            .all()
        )
        backup_data.append({
            "name": sec.name,
            "description": sec.description,
            "rotation_enabled": sec.rotation_enabled,
            "rotation_interval_days": sec.rotation_interval_days,
            "versions": [
                {
                    "version_num": v.version_num,
                    "encrypted_value": v.encrypted_value,
                    "nonce": v.nonce,
                    "is_active": v.is_active,
                    "created_at": v.created_at.isoformat() if v.created_at else None,
                }
                for v in versions
            ]
        })

    log_audit_event(
        db=db,
        action=AuditAction.READ,
        ip_address=ip_addr,
        status="SUCCESS",
        user_id=current_user.id,
        details=f"Admin generated disaster recovery backup for {len(backup_data)} secrets",
    )

    from fastapi.responses import JSONResponse
    return JSONResponse(content={"vault_backup": backup_data, "count": len(backup_data)})


@router.get("/{name}", response_model=SecretDetailResponse)
def get_secret(
    name: str,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(
        RoleChecker([UserRole.ADMIN, UserRole.DEVELOPER, UserRole.READONLY])
    ),
):
    """Retrieves and decrypts the currently active version of a secret in memory."""
    ip_addr = get_client_ip(request)
    secret = db.query(Secret).filter(Secret.name == name).first()
    if not secret:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Secret '{name}' not found.",
        )

    # Query active secret version
    active_version = (
        db.query(SecretVersion)
        .filter(SecretVersion.secret_id == secret.id, SecretVersion.is_active.is_(True))
        .first()
    )
    if not active_version:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"No active version found for secret '{name}'.",
        )

    # Decrypt in memory
    try:
        plaintext = crypto_service.decrypt(
            ciphertext_b64=active_version.encrypted_value,
            nonce_b64=active_version.nonce,
        )
    except Exception as exc:
        log_audit_event(
            db=db,
            action=AuditAction.READ,
            ip_address=ip_addr,
            status="FAILURE",
            user_id=current_user.id,
            secret_id=secret.id,
            secret_name=secret.name,
            details="Cryptographic decryption error or corrupted ciphertext",
        )
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to decrypt secret value.",
        )

    log_audit_event(
        db=db,
        action=AuditAction.READ,
        ip_address=ip_addr,
        status="SUCCESS",
        user_id=current_user.id,
        secret_id=secret.id,
        secret_name=secret.name,
        details=f"Read active secret (version {active_version.version_num})",
    )

    return SecretDetailResponse(
        id=secret.id,
        name=secret.name,
        description=secret.description,
        owner_id=secret.owner_id,
        rotation_enabled=secret.rotation_enabled,
        rotation_interval_days=secret.rotation_interval_days,
        next_rotation_at=secret.next_rotation_at,
        created_at=secret.created_at,
        updated_at=secret.updated_at,
        value=plaintext,
        version_num=active_version.version_num,
    )


@router.put("/{name}", response_model=SecretMetadataResponse)
def update_secret(
    name: str,
    secret_update: SecretUpdate,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(RoleChecker([UserRole.ADMIN, UserRole.DEVELOPER])),
):
    """Encrypts new value as version_num + 1 and deactivates prior versions."""
    ip_addr = get_client_ip(request)
    secret = db.query(Secret).filter(Secret.name == name).first()
    if not secret:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Secret '{name}' not found.",
        )

    # Encrypt new secret value
    ciphertext_b64, nonce_b64 = crypto_service.encrypt(secret_update.value)

    # Get highest version
    latest_version = (
        db.query(SecretVersion)
        .filter(SecretVersion.secret_id == secret.id)
        .order_by(SecretVersion.version_num.desc())
        .first()
    )
    next_ver = (latest_version.version_num + 1) if latest_version else 1

    # Mark old versions inactive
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

    # Update metadata if provided
    if secret_update.description is not None:
        secret.description = secret_update.description
    if secret_update.rotation_enabled is not None:
        secret.rotation_enabled = secret_update.rotation_enabled
    if secret_update.rotation_interval_days is not None:
        secret.rotation_interval_days = secret_update.rotation_interval_days
        if secret.rotation_enabled:
            secret.next_rotation_at = datetime.now(timezone.utc) + timedelta(
                days=secret_update.rotation_interval_days
            )

    secret.updated_at = datetime.now(timezone.utc)

    log_audit_event(
        db=db,
        action=AuditAction.UPDATE,
        ip_address=ip_addr,
        status="SUCCESS",
        user_id=current_user.id,
        secret_id=secret.id,
        secret_name=secret.name,
        details=f"Updated secret value to version {next_ver}",
        commit=False,
    )

    db.commit()
    db.refresh(secret)
    return secret


@router.post("/{name}/rotate")
def rotate_secret_endpoint(
    name: str,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(RoleChecker([UserRole.ADMIN])),
):
    """Immediately triggers live rotation for the specified secret."""
    ip_addr = get_client_ip(request)
    secret = db.query(Secret).filter(Secret.name == name).first()
    if not secret:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Secret '{name}' not found.",
        )

    success, message = rotate_target_db_password(
        db=db,
        secret_name=name,
        user_id=current_user.id,
        ip_address=ip_addr,
    )

    if not success:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Secret rotation failed: {message}",
        )

    return {"message": message, "secret": name}


@router.post("/{name}/rollback/{version}", response_model=SecretMetadataResponse)
def rollback_secret_version(
    name: str,
    version: int,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(RoleChecker([UserRole.ADMIN])),
):
    """Reactivates a previous version of a secret and deactivates current version."""
    ip_addr = get_client_ip(request)
    secret = db.query(Secret).filter(Secret.name == name).first()
    if not secret:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Secret '{name}' not found.",
        )

    target_version = (
        db.query(SecretVersion)
        .filter(SecretVersion.secret_id == secret.id, SecretVersion.version_num == version)
        .first()
    )
    if not target_version:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Version {version} not found for secret '{name}'.",
        )

    # Deactivate all versions and activate target
    db.query(SecretVersion).filter(SecretVersion.secret_id == secret.id).update(
        {"is_active": False}
    )
    target_version.is_active = True
    secret.updated_at = datetime.now(timezone.utc)

    log_audit_event(
        db=db,
        action=AuditAction.ROLLBACK,
        ip_address=ip_addr,
        status="SUCCESS",
        user_id=current_user.id,
        secret_id=secret.id,
        secret_name=secret.name,
        details=f"Rolled back active secret to version {version}",
        commit=False,
    )

    db.commit()
    db.refresh(secret)
    return secret


@router.get("/{name}/versions", response_model=List[SecretVersionResponse])
def get_secret_versions(
    name: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(RoleChecker([UserRole.ADMIN, UserRole.DEVELOPER])),
):
    """Returns version history metadata (version numbers, timestamps, active flag — NO plaintext)."""
    secret = db.query(Secret).filter(Secret.name == name).first()
    if not secret:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Secret '{name}' not found.",
        )

    versions = (
        db.query(SecretVersion)
        .filter(SecretVersion.secret_id == secret.id)
        .order_by(SecretVersion.version_num.desc())
        .all()
    )
    return versions


@router.delete("/{name}", status_code=status.HTTP_204_NO_CONTENT)
def delete_secret(
    name: str,
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(RoleChecker([UserRole.ADMIN])),
):
    """Deletes secret and versions, records immutable audit log."""
    ip_addr = get_client_ip(request)
    secret = db.query(Secret).filter(Secret.name == name).first()
    if not secret:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Secret '{name}' not found.",
        )

    sec_id = secret.id
    sec_name = secret.name

    db.delete(secret)

    log_audit_event(
        db=db,
        action=AuditAction.DELETE,
        ip_address=ip_addr,
        status="SUCCESS",
        user_id=current_user.id,
        secret_id=sec_id,
        secret_name=sec_name,
        details=f"Secret '{sec_name}' deleted by admin",
        commit=False,
    )

    db.commit()
    return None
