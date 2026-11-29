"""
Docker Management Routes for Cyber-Vault.
Provides direct control over Docker containers:
- List all containers with state, ports, status
- Start, Stop, and Restart containers
- Create and run new containers
- Admin-protected RBAC endpoints
"""
import http.client
import json
import logging
import os
import socket
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from app.models import User, UserRole, AuditAction
from app.auth import get_current_user
from app.audit import log_audit_event
from app.database import get_db
from sqlalchemy.orm import Session

logger = logging.getLogger("vault.docker")

router = APIRouter(prefix="/docker", tags=["Docker Engine Control"])

DOCKER_SOCK_PATH = os.getenv("DOCKER_SOCK_PATH", "/var/run/docker.sock")


class UnixHTTPConnection(http.client.HTTPConnection):
    """HTTP client over Unix Domain Socket for Docker Engine API."""
    def __init__(self, sock_path: str):
        super().__init__("localhost")
        self.sock_path = sock_path

    def connect(self):
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(15.0)
        self.sock.connect(self.sock_path)


def docker_request(method: str, path: str, body: Optional[dict] = None) -> tuple[int, Any]:
    """Sends a raw HTTP request to the Docker Engine Unix Socket."""
    if not os.path.exists(DOCKER_SOCK_PATH):
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=f"Docker socket not mounted at {DOCKER_SOCK_PATH}."
        )

    try:
        conn = UnixHTTPConnection(DOCKER_SOCK_PATH)
        headers = {"Host": "localhost", "Content-Type": "application/json"}
        payload = json.dumps(body) if body is not None else None
        conn.request(method, path, body=payload, headers=headers)
        res = conn.getresponse()
        raw_data = res.read().decode("utf-8", errors="replace")
        conn.close()

        parsed_data = None
        if raw_data:
            try:
                parsed_data = json.loads(raw_data)
            except Exception:
                parsed_data = raw_data

        return res.status, parsed_data
    except Exception as exc:
        logger.error(f"Docker API call failed [{method} {path}]: {exc}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to communicate with Docker Engine: {str(exc)}"
        )


class CreateContainerRequest(BaseModel):
    image: str
    name: Optional[str] = None
    ports: Optional[Dict[str, str]] = None  # e.g. {"80/tcp": "8080"}
    env: Optional[List[str]] = None  # e.g. ["FOO=bar"]


@router.get("/containers")
def list_containers(current_user: User = Depends(get_current_user)):
    """List all containers (running and stopped) with metadata."""
    code, data = docker_request("GET", "/containers/json?all=1")
    if code != 200:
        raise HTTPException(status_code=code, detail=f"Docker API error: {data}")

    formatted = []
    for c in data:
        names = [n.lstrip("/") for n in c.get("Names", [])]
        name = names[0] if names else c.get("Id", "")[:12]
        
        # Parse ports
        ports_list = []
        for p in c.get("Ports", []):
            pub = p.get("PublicPort")
            priv = p.get("PrivatePort")
            ptype = p.get("Type", "tcp")
            if pub:
                ports_list.append(f"{pub}:{priv}/{ptype}")
            elif priv:
                ports_list.append(f"{priv}/{ptype}")

        formatted.append({
            "id": c.get("Id", "")[:12],
            "name": name,
            "image": c.get("Image", ""),
            "state": c.get("State", ""),  # running, exited, paused
            "status": c.get("Status", ""),  # e.g. Up 2 hours
            "ports": ", ".join(ports_list) if ports_list else "None",
            "created": c.get("Created", 0)
        })

    return {"containers": formatted}


@router.post("/containers/{container_id}/start")
def start_container(
    container_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Start an existing stopped container."""
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Admin role required for Docker container actions.")

    code, data = docker_request("POST", f"/containers/{container_id}/start")
    if code not in (204, 304):
        raise HTTPException(status_code=code, detail=f"Could not start container: {data}")

    log_audit_event(
        db=db,
        user_id=current_user.id,
        action=AuditAction.DOCKER_START,
        status="SUCCESS",
        ip_address="internal",
        details=f"Started container {container_id}"
    )
    return {"message": f"Container {container_id} started successfully"}


@router.post("/containers/{container_id}/stop")
def stop_container(
    container_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Stop a running container."""
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Admin role required for Docker container actions.")

    code, data = docker_request("POST", f"/containers/{container_id}/stop?t=5")
    if code not in (204, 304):
        raise HTTPException(status_code=code, detail=f"Could not stop container: {data}")

    log_audit_event(
        db=db,
        user_id=current_user.id,
        action=AuditAction.DOCKER_STOP,
        status="SUCCESS",
        ip_address="internal",
        details=f"Stopped container {container_id}"
    )
    return {"message": f"Container {container_id} stopped successfully"}


@router.post("/containers/{container_id}/pause")
def pause_container(
    container_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Pause a running container (freeze execution state)."""
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Admin role required for Docker container actions.")

    code, data = docker_request("POST", f"/containers/{container_id}/pause")
    if code != 204:
        raise HTTPException(status_code=code, detail=f"Could not pause container: {data}")

    log_audit_event(
        db=db,
        user_id=current_user.id,
        action=AuditAction.DOCKER_PAUSE,
        status="SUCCESS",
        ip_address="internal",
        details=f"Paused container {container_id}"
    )
    return {"message": f"Container {container_id} paused successfully"}


@router.post("/containers/{container_id}/unpause")
def unpause_container(
    container_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Unpause / Resume a paused container."""
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Admin role required for Docker container actions.")

    code, data = docker_request("POST", f"/containers/{container_id}/unpause")
    if code != 204:
        raise HTTPException(status_code=code, detail=f"Could not unpause container: {data}")

    log_audit_event(
        db=db,
        user_id=current_user.id,
        action=AuditAction.DOCKER_UNPAUSE,
        status="SUCCESS",
        ip_address="internal",
        details=f"Resumed container {container_id}"
    )
    return {"message": f"Container {container_id} resumed successfully"}


@router.post("/containers/{container_id}/restart")
def restart_container(
    container_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """Restart a container."""
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Admin role required for Docker container actions.")

    code, data = docker_request("POST", f"/containers/{container_id}/restart?t=5")
    if code != 204:
        raise HTTPException(status_code=code, detail=f"Could not restart container: {data}")

    log_audit_event(
        db=db,
        user_id=current_user.id,
        action=AuditAction.DOCKER_RESTART,
        status="SUCCESS",
        ip_address="internal",
        details=f"Restarted container {container_id}"
    )
    return {"message": f"Container {container_id} restarted successfully"}


@router.post("/containers/create")
def create_container(
    req: CreateContainerRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Creates and immediately runs a new Docker container from an image.
    Pulls image if not present.
    """
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Admin role required for Docker creation.")

    # 1. Inspect image, pull if not present locally
    img_name = req.image
    insp_code, _ = docker_request("GET", f"/images/{img_name}/json")
    if insp_code != 200:
        logger.info(f"Image {img_name} not local, pulling...")
        pull_url = f"/images/create?fromImage={img_name}"
        if ":" in img_name:
            repo, tag = img_name.split(":", 1)
            pull_url = f"/images/create?fromImage={repo}&tag={tag}"
        pull_code, pull_data = docker_request("POST", pull_url)
        if pull_code != 200:
            logger.warning(f"Image pull status: {pull_code} - {pull_data}")

    # 2. Build Container Config
    config: Dict[str, Any] = {
        "Image": req.image,
        "Env": req.env or [],
    }

    if req.ports:
        port_bindings = {}
        exposed_ports = {}
        for container_p, host_p in req.ports.items():
            if "/" not in container_p:
                container_p += "/tcp"
            exposed_ports[container_p] = {}
            port_bindings[container_p] = [{"HostPort": str(host_p)}]
        config["ExposedPorts"] = exposed_ports
        config["HostConfig"] = {"PortBindings": port_bindings}

    # 3. Create Container
    query = f"?name={req.name}" if req.name else ""
    code, data = docker_request("POST", f"/containers/create{query}", body=config)
    if code != 201:
        raise HTTPException(status_code=code, detail=f"Failed to create container: {data}")

    new_id = data.get("Id")

    # 4. Start Container
    start_code, start_data = docker_request("POST", f"/containers/{new_id}/start")
    if start_code not in (204, 304):
        logger.warning(f"Created container {new_id} but failed to start immediately: {start_data}")

    log_audit_event(
        db=db,
        user_id=current_user.id,
        action=AuditAction.DOCKER_CREATE,
        status="SUCCESS",
        ip_address="internal",
        details=f"Created container {req.name or new_id[:12]} from {req.image}"
    )

    return {
        "id": new_id[:12],
        "name": req.name or new_id[:12],
        "image": req.image,
        "status": "Created and running"
    }


@router.delete("/containers/{container_id}")
def delete_container(
    container_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """
    Stops (if running) and permanently removes/deletes a container.
    Core vault containers cannot be deleted.
    """
    if current_user.role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Admin role required for Docker deletion.")

    # 1. Inspect container name to protect core system
    insp_code, insp_data = docker_request("GET", f"/containers/{container_id}/json")
    if insp_code == 200:
        c_name = insp_data.get("Name", "").lstrip("/")
        if c_name in ("vault_api", "vault_nginx", "vault_db"):
            raise HTTPException(status_code=400, detail="Cannot delete core Vault infrastructure containers.")

    # 2. Force remove container
    code, data = docker_request("DELETE", f"/containers/{container_id}?force=1")
    if code not in (204, 404):
        raise HTTPException(status_code=code, detail=f"Failed to delete container: {data}")

    log_audit_event(
        db=db,
        user_id=current_user.id,
        action=AuditAction.DOCKER_DELETE,
        status="SUCCESS",
        ip_address="internal",
        details=f"Deleted container {container_id}"
    )

    return {"message": f"Container {container_id} removed permanently"}
