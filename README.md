# 🛡️ Containerized Secure Vault (Production Release v1.0.0)

> **Military-Grade Secret Enclave & Automated Credential Lifecycle System with Live Docker Container Hub & Hardware-Style Console.**

[![FastAPI](https://img.shields.io/badge/FastAPI-0.109-009688.svg?style=flat&logo=fastapi)](https://fastapi.tiangolo.com)
[![Docker](https://img.shields.io/badge/Docker-25.0+-2496ED.svg?style=flat&logo=docker)](https://www.docker.com)
[![Nginx](https://img.shields.io/badge/Nginx-TLS%201.3-009639.svg?style=flat&logo=nginx)](https://nginx.org)
[![Security](https://img.shields.io/badge/Crypto-AES--256--GCM-critical.svg)](#security-architecture)
[![License](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)

---

## 📖 Overview

**Containerized Secure Vault** is an open-source, enterprise-hardened Secrets Management Engine built with a retro mechanical hardware control console. It replaces vulnerable `.env` files and unencrypted databases with a zero-trust cryptographic vault that can be deployed anywhere with a single command.

### 🌟 Key Highlights
- **Cryptographic Enclave:** AES-256-GCM authenticated encryption with 96-bit randomized nonces and tamper-evident authentication tags.
- **Automated Password Lifecycle & Rotation:** Background worker dynamically rotates target database credentials without downtime or connection leakage.
- **Integrated Docker Container Hub:** Monitor, start, stop, pause, resume, restart, and spin up new microservice containers directly from the vault UI.
- **Zero-Trust Role-Based Access Control (RBAC):** Fine-grained permissions (`admin`, `developer`, `readonly`) with an immutable forensic audit ledger.
- **Tactile Retro-Mechanical Interface:** Industrial control-room dashboard featuring an animated rotary rotation selector, status LEDs, and dark terminal ledger.

---

## 🏗️ Architecture & Enclave Flow

```
+-----------------------------------------------------------------------------------+
|                              EXTERNAL NETWORK / USER CLIENTS                      |
|                      (Browsers, Microservices, Python/Node/Go Apps)               |
+-----------------------------------------------------------------------------------+
                                         |
                                         | HTTPS / TLS 1.3 (Port 443)
                                         v
+-----------------------------------------------------------------------------------+
|                        1. NGINX SECURE REVERSE PROXY                              |
|   - Rate Limiting (10 req/s, burst 20)           - TLS 1.3 / Perfect Forward Secrecy|
|   - Strict Security Headers (HSTS, CSP, nosniff) - Internal Docker Network Routing |
+-----------------------------------------------------------------------------------+
                                         |
                                         | Internal Encrypted Bridge (vault_net)
                                         v
+-----------------------------------------------------------------------------------+
|                             2. VAULT CORE API (FastAPI)                           |
|   - AES-256-GCM Enclave Engine                   - Dynamic Nonce Generator         |
|   - JWT RBAC Authenticator                       - Target DB Password Rotator      |
|   - Unix Domain Socket Docker Bridge             - Immutable Forensic Auditor      |
+-----------------------------------------------------------------------------------+
           |                                     |                         |
           | Unix Domain Socket                  | SQLAlchemy (TCP 3306)   | Direct Auth
           v                                     v                         v
+-----------------------+              +-------------------+     +------------------+
|   3. DOCKER ENGINE    |              |   4. VAULT DB     |     |   5. TARGET DB   |
| (/var/run/docker.sock)|              |   (MySQL 8.0)     |     |   (MySQL 8.0)    |
| - Microservice Hub    |              | - Ciphertext Storage|   | - Application DB |
| - Pause / Resume      |              | - Audit Trail     |     | - Automated DDL  |
| - Protected Enclaves  |              | - User Records    |     |   User Rotation  |
+-----------------------+              +-------------------+     +------------------+
```

---

## 🚀 Quick Start (Production Setup)

### Prerequisites
- [Docker](https://docs.docker.com/get-docker/) (v20.10 or higher)
- [Docker Compose](https://docs.docker.com/compose/) (v2.0 or higher)
- Unix-like environment (macOS, Linux, or Windows WSL2)

### 1-Click Launch
Clone the repository and run the automated production bootstrap:
```bash
git clone https://github.com/your-username/containerized-secure-vault.git
cd containerized-secure-vault

# Run the automated production launcher:
./start.sh
```

`start.sh` automatically:
1. Verifies the Docker engine status.
2. Generates local self-signed TLS certificates with SAN extensions.
3. Initializes `.env` with cryptographically random 256-bit Master Keys.
4. Builds and launches all 4 isolated microservices.
5. Runs health-check diagnostics until all systems report green.

### Accessing the Dashboard
- **Web Console:** Open [`https://localhost`](https://localhost) (or `https://<YOUR_LAN_IP>`)
- **Default Master Admin:**
  - **Username:** `admin`
  - **Password:** `AdminSecureVaultPassword2026!` *(Change this in `.env` for production)*

---

## 👥 How Others Can Use Your Vault

### A. Team Access Over Local Network / Wi-Fi
If your team members are on the same Wi-Fi or office network:
1. Find your machine's local IP (`ipconfig getifaddr en0` on macOS or `hostname -I` on Linux).
2. Share the URL: `https://<YOUR_LOCAL_IP>` (e.g., `https://192.168.1.50`).
3. Have users accept the self-signed SSL certificate in their browser.

### B. Creating Team Accounts (RBAC)
Administrators can register new team members with specific roles:
```bash
curl -k -X POST https://localhost/auth/register \
  -H "Authorization: Bearer <ADMIN_TOKEN>" \
  -H "Content-Type: application/json" \
  -d '{
    "username": "developer_alex",
    "password": "SecurePassword123!",
    "role": "developer"
  }'
```

| Role | Read Secrets | Add / Edit Secrets | Delete Secrets | Container Hub Controls |
|---|:---:|:---:|:---:|:---:|
| **`admin`** | ✅ | ✅ | ✅ | Full (Start, Stop, Pause, Resume, Restart, Create, Delete) |
| **`developer`** | ✅ | ✅ | ❌ | Read & Deploy only |
| **`readonly`** | ✅ | ❌ | ❌ | View only |

---

## 🔗 Connecting Your Microservices to the Vault (API Integration)

Never store raw database passwords or third-party API keys in static `.env` files. Have your microservices fetch them on startup from the Vault:

### Python Example
```python
import os
import requests

VAULT_URL = os.getenv("VAULT_URL", "https://localhost")
VAULT_USER = os.getenv("VAULT_USER", "developer_alex")
VAULT_PASS = os.getenv("VAULT_PASS", "SecurePassword123!")

# 1. Authenticate with Vault
auth_resp = requests.post(
    f"{VAULT_URL}/auth/login",
    json={"username": VAULT_USER, "password": VAULT_PASS},
    verify=False # Set to cert path in production
)
token = auth_resp.json()["access_token"]

# 2. Retrieve Decrypted Secret
headers = {"Authorization": f"Bearer {token}"}
secret_resp = requests.get(f"{VAULT_URL}/secrets/TARGET_DB_PASSWORD", headers=headers, verify=False)
db_password = secret_resp.json()["value"]

print(f"Connected to DB using live vaulted secret: {db_password}")
```

### Node.js / Express Example
```javascript
const axios = require('axios');
const https = require('https');

const agent = new https.Agent({ rejectUnauthorized: false });

async function getVaultSecret(secretKey) {
  // 1. Authenticate
  const auth = await axios.post('https://localhost/auth/login', {
    username: 'developer_alex',
    password: 'SecurePassword123!'
  }, { httpsAgent: agent });
  
  const token = auth.data.access_token;
  
  // 2. Fetch Secret
  const res = await axios.get(`https://localhost/secrets/${secretKey}`, {
    headers: { Authorization: `Bearer ${token}` },
    httpsAgent: agent
  });
  
  return res.data.value;
}
```

---

## 🐳 How Docker Container Linking Works

The Vault API communicates directly with the Docker Engine daemon via the Unix domain socket `/var/run/docker.sock`.

### 1. Connecting External Containers to Vault Network
If a team member is running another Docker container (e.g., Redis, RabbitMQ, or an API backend) and wants it inside the Vault ecosystem:
```bash
docker run -d \
  --name my_microservice \
  --network containerized-secure-vault_vault_net \
  my-app-image:latest
```
It immediately appears in the Vault dashboard's **`DOCKER ENGINE`** tab!

### 2. Launching Containers Directly From Web UI
1. Click **`+ NEW CONTAINER`** in the Connected Apps Hub.
2. Enter the Docker Image (e.g., `redis:alpine` or `postgres:15-alpine`).
3. Set desired container name and port forwarding (e.g., `6379:6379`).
4. Click **`LAUNCH CONTAINER`**. The Vault engine pulls the image and launches it automatically.

---

## 🔒 Security Architecture

1. **AES-256-GCM:** Authenticated symmetric encryption prevents both ciphertext sniffing and bit-flipping attacks.
2. **Dynamic 96-bit Nonces:** Every encryption generates a cryptographically random initialization vector via `os.urandom(12)`, stored alongside the ciphertext.
3. **Protected Core Enclave:** Critical vault infrastructure containers (`vault_api`, `vault_nginx`) are protected with strict guards to prevent accidental deletion or UI denial-of-service.
4. **Immutable Audit Ledger:** Every login, decryption, creation, deletion, rotation, and Docker event is permanently appended to the database with IP tracking and timestamping.
5. **Reverse Proxy Shield:** Nginx enforces TLS 1.3 ciphers, rate limiting (10 req/sec), and security headers (`HSTS`, `X-Frame-Options`, `X-Content-Type-Options`).

---

## 🧪 Testing & Verification

Run the full automated test suite containing 19 unit & integration tests:
```bash
PYTHONPATH=. .venv/bin/pytest -v tests/
```

Test coverage includes:
- Authentication, Password Complexity & RBAC enforcement
- AES-256-GCM encryption/decryption cycles & tamper detection
- Database password rotation & failure rollback
- Secret CRUD lifecycle & version rollback
- Audit log persistence & pagination

---

## 📄 License
This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
