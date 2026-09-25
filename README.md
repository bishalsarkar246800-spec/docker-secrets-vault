<div align="center">

# Containerized Secure Vault

**Zero-Trust Secrets Management Enclave, Automated Database Credential Rotation & Live Docker Container Hub.**  
*Built with FastAPI, AES-256-GCM, MySQL 8.0, Nginx TLS 1.3, and Docker Compose.*

[![FastAPI](https://img.shields.io/badge/FastAPI-0.110%2B-009688?style=flat&logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Python](https://img.shields.io/badge/Python-3.11-3776AB?style=flat&logo=python&logoColor=white)](https://www.python.org/)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?style=flat&logo=docker&logoColor=white)](https://www.docker.com/)
[![Nginx](https://img.shields.io/badge/Nginx-TLS%201.3-009639?style=flat&logo=nginx&logoColor=white)](https://nginx.org/)
[![Crypto](https://img.shields.io/badge/Crypto-AES--256--GCM-critical?style=flat)](#tech-stack--architecture)
[![Status](https://img.shields.io/badge/Release-v1.0.0-10B981?style=flat)](#)

</div>

---

## Overview & Key Features

**Containerized Secure Vault** is a hardened, self-hosted secrets management system designed to replace plaintext `.env` files with a containerized cryptographic enclave, automated credential rotation, and a retro hardware-style web console.

- **AES-256-GCM Cryptographic Enclave (`app/crypto.py`):** Authenticated encryption using 96-bit randomized nonces and tamper-evident authentication tags powered by `cryptography`.
- **JWT RBAC & Secret Versioning (`app/auth.py`):** Role-based access control using `PyJWT` and `bcrypt` password hashing, with full secret version history and rollback support.
- **Zero-Downtime Credential Rotation (`app/rotator.py`):** Background `APScheduler` worker automatically rotates credentials on a target MySQL 8.0 database (`target_db`) with forensic audit trails (`app/audit.py`).
- **Integrated Docker Container Hub (`app/routes/docker_routes.py`):** Monitor, start, stop, pause, resume, and restart containers directly from the web console.
- **Hardened Multi-Container Deployment:** Multi-stage non-root `python:3.11-slim` Docker image (`vaultuser`), Nginx TLS 1.3 reverse proxy with rate limiting, and one-click macOS/Linux launchers.

---

## Tech Stack & Architecture

| Layer | Technologies |
| :--- | :--- |
| **API & Scheduler** | Python 3.11, FastAPI, Uvicorn, Pydantic v2, APScheduler |
| **Cryptography & Auth** | `cryptography` (AES-256-GCM), `PyJWT` (HS256), `passlib[bcrypt]` |
| **Data & Persistence** | SQLAlchemy 2.0, PyMySQL, MySQL 8.0 (`vault_db` + simulated `target_db`) |
| **Edge & Orchestration** | Docker (multi-stage non-root), Docker Compose, Nginx (TLS 1.3) |
| **Testing** | `pytest`, `pytest-asyncio`, `httpx` |

---

## Project Structure

```text
containerized-secure-vault/
├── app/
│   ├── main.py                  # FastAPI entry point & healthcheck
│   ├── config.py                # Pydantic settings & master key config
│   ├── crypto.py                # AES-256-GCM encryption enclave
│   ├── auth.py                  # JWT issuance & RBAC guards
│   ├── audit.py                 # Forensic audit log writer
│   ├── rotator.py               # Automated DB credential rotation worker
│   ├── database.py / models.py / schemas.py
│   ├── routes/                  # auth, secret, audit, docker, system endpoints
│   └── static/index.html        # Retro hardware control console UI
├── nginx/
│   └── nginx.conf               # TLS 1.3 reverse proxy & rate limiting
├── scripts/
│   └── generate_certs.sh        # Self-signed TLS certificate generator
├── tests/                       # pytest suite (auth RBAC, crypto, rotation, secrets)
├── Dockerfile                   # Multi-stage hardened non-root runtime
├── docker-compose.yml           # vault_db, target_db, vault_api, nginx
├── .env.example                 # Environment template
├── start.sh / stop.sh           # One-click Linux/macOS orchestration scripts
└── START_VAULT.command          # Double-click macOS launcher
```

---

## Getting Started / Local Setup

### Prerequisites
- **Docker** and **Docker Compose**
- **Python 3.11+** (optional, for running `pytest` locally)

### One-Click Launch (Recommended)

```bash
git clone https://github.com/bishalsarkar246800-spec/containerized-secure-vault.git
cd containerized-secure-vault
chmod +x start.sh stop.sh
./start.sh
```

`start.sh` verifies Docker is running, generates TLS certificates via `scripts/generate_certs.sh`, provisions `.env` from `.env.example`, and launches the full multi-container stack.

### Running Tests Locally

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
pytest -v
```

### Stopping the Stack

```bash
./stop.sh
```

---

## Author

**Bishal Sarkar**  
GitHub: [@bishalsarkar246800-spec](https://github.com/bishalsarkar246800-spec)
