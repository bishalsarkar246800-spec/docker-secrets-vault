# 📖 Complete Beginner's Master Guide: Containerized Secret Vault

> **Welcome!** If you feel confused about what was done, what this project does, why it exists, or how every piece fits together—take a deep breath. This document was written assuming **zero prior background in coding, cybersecurity, or DevOps**.
>
> By reading this from top to bottom, you will clearly understand the entire project, why it is built, who uses it, how the website works, and how every single file and technology contributes to the system.

---

## Table of Contents
1. [The Big Picture: What is this Project & Why Does it Exist?](#1-the-big-picture-what-is-this-project--why-does-it-exist)
2. [Target Audience: Who Actually Needs and Uses This?](#2-target-audience-who-actually-needs-and-uses-this)
3. [The Real-World Problem We Are Solving](#3-the-real-world-problem-we-are-solving)
4. [Complete Architecture & Flow (How it Works Step-by-Step)](#4-complete-architecture--flow-how-it-works-step-by-step)
5. [Why Did We Build the Website (Dashboard)?](#5-why-did-we-build-the-website-dashboard)
6. [Technology Stack Explained in Simple Language](#6-technology-stack-explained-in-simple-language)
7. [The Two MySQL Databases: Why Two?](#7-the-two-mysql-databases-why-two)
8. [Automated Secret Rotation: What is it & How Does it Work?](#8-automated-secret-rotation-what-is-it--how-does-it-work)
9. [File-by-File Breakdown (Every Single File Explained)](#9-file-by-file-breakdown-every-single-file-explained)
10. [Quick Cheatsheet for Viva / Interviews](#10-quick-cheatsheet-for-viva--interviews)

---

## 1. The Big Picture: What is this Project & Why Does it Exist?

### The Bank Locker Analogy
Imagine you own a precious piece of gold or diamond.
* **Bad Practice:** You write down your house key location on a piece of paper and tape it to your front door for everyone to see. Anyone passing by can steal everything.
* **Good Practice:** You store your valuables inside an authorized **Bank Strongroom / Locker**. 
  - There is an armed security guard outside checking government IDs.
  - Inside, each locker has a heavy digital combination lock.
  - A bank clerk logs every visit: *Who opened which locker, at what exact second, and whether it was successful.*
  - Every 30 days, the bank automatically resets the combination lock so even if someone peeked at an old key, it is completely useless today.

### In the Software World:
In real companies (like Netflix, Uber, or Amazon), applications need "secrets" to run:
* Database passwords (to read customer orders)
* Payment gateway API keys (Stripe, PayPal, Razorpay)
* Third-party access tokens

Our project, **Containerized Secret Vault**, is that digital bank strongroom. It is a secure, private, containerized vault where applications and developers store their most sensitive credentials safely instead of writing them in plain text files.

---

## 2. Target Audience: Who Actually Needs and Uses This?

This system is built for:

1. **Software Engineering Teams:** Developers who need database passwords or API keys to run applications without hardcoding passwords in their GitHub repositories.
2. **DevOps & Cloud Engineers:** Engineers managing microservices who need automated, centralized credential distribution without manual human intervention.
3. **Cybersecurity & Compliance Officers:** Security teams who require strict adherence to standards (such as SOC2, ISO 27001, PCI-DSS) demanding that:
   - All passwords must be encrypted at rest.
   - Credentials must rotate regularly (every 30 to 90 days).
   - An immutable, tamper-proof audit trail must record every access event.

---

## 3. The Real-World Problem We Are Solving

Without a system like this, companies suffer from four major security disasters:

| The Problem | How It Usually Causes Disasters | How Our Vault Solves It |
| :--- | :--- | :--- |
| **1. Hardcoded Credentials** | Developers put passwords in `.env` files and accidentally push them to public GitHub repositories. Hackers run automated bots that find these passwords within seconds. | Secrets are never stored in repositories; they are stored encrypted inside the Vault. |
| **2. Stale, Never-Expiring Passwords** | A database password created in 2021 remains the same in 2026. An employee who left the company 2 years ago can still log in and steal data. | **Automated Rotation:** The vault changes passwords automatically every 30 days without any human having to do it manually. |
| **3. Lack of Accountability** | A database is leaked, but nobody knows who leaked it, when it happened, or which computer IP accessed it. | **Immutable Audit Logs:** Every time someone reads, creates, rotates, or deletes a secret, an unchangeable journal records their IP, role, and timestamp. |
| **4. Database Exposure** | MySQL ports are left open to the internet, allowing attackers to brute-force usernames and passwords. | **Network Isolation:** MySQL databases sit inside an internal private Docker network (`vault_net`) and are completely hidden from the public internet. |

---

## 4. Complete Architecture & Flow (How it Works Step-by-Step)

Here is what happens when someone interacts with the system:

```text
[ Browser / User ]
       │
       │ (1) Sends HTTPS request on Port 443
       ▼
┌────────────────────────────────────────────────────────┐
│ NGINX REVERSE PROXY                                    │
│ - Terminates TLS encryption                            │
│ - Enforces rate limiting (10 req/sec)                  │
│ - Adds security headers (HSTS, CSP, X-Frame-Options)   │
└───────────────────────────┬────────────────────────────┘
                            │ (2) Forwards to internal port 8000
                            ▼
┌────────────────────────────────────────────────────────┐
│ FASTAPI BACKEND (Python 3.11)                          │
│ - Checks JWT Token & Role (Admin / Developer)          │
│ - Calls Cryptographic Service                          │
│ - Triggers Background Rotation Engine                  │
└─────────────┬────────────────────────────┬─────────────┘
              │ (3) Save encrypted data    │ (4) Alter live password
              ▼                            ▼
┌───────────────────────────┐ ┌──────────────────────────┐
│ vault_db (MySQL 8.0)      │ │ target_db (MySQL 8.0)    │
│ Stores:                   │ │ Simulated company app DB:│
│ - Encrypted secrets       │ │ Stores `app_user` whose  │
│ - Version history         │ │ password is automatically│
│ - Users & Audit logs      │ │ rotated on schedule      │
└───────────────────────────┘ └──────────────────────────┘
```

### When a User Reads a Secret:
1. The user logs in via the browser and receives a **JWT token** (a temporary digital ID pass).
2. The user clicks **"DECRYPT"** on a secret cassette.
3. The request hits Nginx, which checks for spam/rate limits and passes it to FastAPI.
4. FastAPI checks the token: *"Is this person an Admin or Developer?"*
5. FastAPI fetches the encrypted blob and the 12-byte random number (**Nonce**) from `vault_db`.
6. Inside the server's RAM (memory), the **AES-256-GCM** engine uses the Master Key to restore the plaintext.
7. An audit log is permanently recorded: *"Admin read secret 'TARGET_DB_PASSWORD' - SUCCESS"*.
8. The decrypted password is sent back to the browser screen.

---

## 5. Why Did We Build the Website (Dashboard)?

In its raw form, an API is just invisible code that receives terminal commands (`curl` or `Postman`). 

We built the **Vault-01 Retro Hardware Dashboard** so that:
1. **Any Human Can Use It:** Non-technical operators, administrators, or clients can view secrets, rotate passwords, and inspect audit logs with visual buttons instead of writing command-line code.
2. **Immediate Visual Feedback:**
   - Secrets are masked with dots (`••••••••`) until you click **DECRYPT**.
   - Clicking **ROTATE** triggers live database credential alterations right before your eyes.
   - The **Audit Journal** at the bottom updates live, proving that security events are recorded in real-time.
3. **Distinct Aesthetic:** Instead of a generic template, it uses an authentic warm-cream mechanical hardware design inspired by classic Dieter Rams / Braun audio equipment.

---

## 6. Technology Stack Explained in Simple Language

| Technology | What is it? | Why did we use it here? |
| :--- | :--- | :--- |
| **Python 3.11+** | Modern programming language | Fast, reliable, and has the world's best cryptographic and scheduling libraries. |
| **FastAPI** | Modern web framework | High-performance asynchronous API framework that automatically validates inputs and generates API docs. |
| **SQLAlchemy 2.0** | Object-Relational Mapper (ORM) | Allows Python code to speak to MySQL databases using clean Python classes instead of writing raw SQL queries. |
| **Cryptography (`AESGCM`)** | Military-grade encryption library | Provides **AES-256-GCM**, which encrypts text and generates an authentication tag that detects any data tampering. |
| **PyJWT & Passlib** | Authentication & Hashing | Passwords are saved as one-way Bcrypt hashes; sessions are validated with signed JWT tokens. |
| **APScheduler** | Advanced Python Scheduler | A background timer running inside FastAPI that wakes up every 60 seconds to check for expired secrets. |
| **MySQL 8.0** | Relational Database | Battle-tested, ACID-compliant database to safely store secret versions and audit records. |
| **Nginx** | High-performance web server | Acts as the front-door gatekeeper: handles HTTPS certificates, stops spam attacks (rate limiting), and shields backend services. |
| **Docker & Compose** | Container virtualization | Bundles the entire multi-service stack (2 databases, 1 API, 1 proxy) into lightweight, portable, identical boxes. |

---

## 7. The Two MySQL Databases: Why Two?

Beginners often ask: *"Why are there two separate databases in this project?"*

This is the key to understanding the project:

1. **`vault_db` (The Vault's Internal Memory):**
   - This is the vault's private notebook.
   - It stores who the users are, the encrypted secret versions, and the unchangeable audit journal.
   
2. **`target_db` (The Simulated Application Database):**
   - This represents an external company database (like an e-commerce order database) where a user named `app_user` works.
   - Our vault exists to manage and rotate this user's password automatically.

By separating them, we simulate a **real enterprise environment**: the credential vault runs on one system, and the application database it manages runs on another.

---

## 8. Automated Secret Rotation: What is it & How Does it Work?

**Rotation** means changing a password on a schedule so that old passwords die and security breaches are prevented.

Here is the exact cycle that occurs:
1. **Timer Wakes Up:** Every 60 seconds, `APScheduler` scans `vault_db` to check: *"Are there any secrets where `next_rotation_at <= now`?"* (or an Admin clicks the **ROTATE** button).
2. **Generate Strong Password:** Python's `secrets` module generates an unguessable 32-character string with mixed uppercase, lowercase, numbers, and symbols (e.g., `k9$mQ2!vL8#xP0...`).
3. **Change Live Target User:** The Vault logs into `target_db` as root and runs:
   ```sql
   ALTER USER `app_user`@'%' IDENTIFIED BY '<new_password>';
   FLUSH PRIVILEGES;
   ```
4. **Verification Step (Crucial):** Before saving anything, the vault tests logging in to `target_db` with the new password.
   - **If test succeeds:** The vault encrypts the new password with a fresh 12-byte nonce, stores it as `version_num + 1` in `vault_db`, marks the old version inactive, updates `next_rotation_at`, and writes a `ROTATE - SUCCESS` audit log.
   - **If test fails:** The vault triggers a clean rollback, keeps the old secret active so business applications do not crash, and writes a `ROTATE - FAILURE` audit log.

---

## 9. File-by-File Breakdown (Every Single File Explained)

### 📁 Root Directory
* **`Dockerfile`**: The blueprint that builds the Python environment: installs system dependencies, sets up unprivileged user `vaultuser` (UID 10001), copies code, and starts Uvicorn.
* **`docker-compose.yml`**: The master conductor that starts all 4 containers (`vault_nginx`, `vault_api`, `vault_db`, `target_db`), joins them on the private `vault_net` network, and sets up health checks.
* **`requirements.txt`**: The list of Python libraries needed (FastAPI, SQLAlchemy, PyMySQL, Cryptography, etc.).
* **`.env` / `.env.example`**: Configuration variables (Master key, JWT secret, database usernames, and passwords).
* **`start.sh` / `stop.sh`**: One-click terminal scripts to start or stop the entire stack.
* **`START_VAULT.command` / `STOP_VAULT.command`**: Native macOS double-clickable desktop shortcuts to run the vault without opening a terminal.

### 📁 Application Core (`app/`)
* **`app/main.py`**: The entry point. Initializes FastAPI, creates database tables on startup, seeds the default admin user, starts the APScheduler background worker, and serves the frontend dashboard.
* **`app/config.py`**: Reads `.env` settings using Pydantic, providing strongly typed settings to the rest of the application.
* **`app/database.py`**: Manages the SQLAlchemy connection pool and creates request-scoped database sessions (`get_db`).
* **`app/models.py`**: Defines the database schema: `User`, `Secret`, `SecretVersion`, and `AuditLog`.
* **`app/schemas.py`**: Pydantic models for input validation (e.g., verifying that passwords contain uppercase, lowercase, numbers, and symbols).
* **`app/crypto.py`**: The cryptographic engine. Implements AES-256-GCM encryption with fresh 12-byte nonces and tamper-detection verification.
* **`app/auth.py`**: Handles password hashing (Bcrypt), JWT token creation, and Role-Based Access Control (`RoleChecker`).
* **`app/audit.py`**: Helper function that writes immutable, scrubbed audit entries into the `audit_logs` table.
* **`app/rotator.py`**: Connects to `target_db`, validates SQL identifiers against DDL injection, alters user credentials, tests the new connection, and handles rollbacks.

### 📁 Routes (`app/routes/`)
* **`app/routes/auth_routes.py`**: Endpoints for `/auth/login` and `/auth/register`.
* **`app/routes/secret_routes.py`**: Endpoints to create, list, read, update, rotate, rollback, and delete secrets.
* **`app/routes/audit_routes.py`**: Admin-only endpoint to view paginated audit logs.

### 📁 Frontend UI (`app/static/`)
* **`app/static/index.html`**: The complete single-page application dashboard featuring:
  - **Full-Width Widescreen Layout:** Utilizes entire display viewport for maximum visibility without cramped margins.
  - **3-Column Mechanical Architecture:**
    1. *Analog Controls & Rotary Dial:* Tactile Apple-style liquid glass inertia knob with magnetic snap points for setting rotation cycles (14, 30, 60, 90 days), LCD hardware status, and instant action triggers.
    2. *Active Key Cassettes Rack:* Live decrypted secrets with search filter, instant reveal, on-demand rotation, and one-click `.env` export.
    3. *Connected Apps Hub:* Multi-app integration panel with live status of linked services (FastAPI, Nginx, Vault DB, Target DB), active API clients (backends, payment workers, CI/CD runners), an embedded app web viewer iframe, and an instant cryptographic password generator tool.
  - **Live Audit Receipt Ledger:** Bottom mechanical printer paper receipt showing immutable logs with real local browser time (IST).

### 📁 Nginx & Scripts
* **`nginx/nginx.conf`**: The reverse proxy configuration: sets up TLS certificates, rate limits requests to 10/second, and defines security headers.
* **`scripts/generate_certs.sh`**: Generates local 2048-bit RSA self-signed TLS certificates (`vault.crt` and `vault.key`).

### 📁 Test Suite (`tests/`)
* **`tests/conftest.py`**: Sets up temporary in-memory/SQLite testing databases and mock authentication tokens.
* **`tests/test_crypto.py`**: Tests encryption, decryption, nonce freshness, and tamper detection.
* **`tests/test_auth_rbac.py`**: Tests login flow, password complexity checks, and role enforcement.
* **`tests/test_secrets.py`**: Tests secret lifecycle: create, read, update versioning, and rollback.
* **`tests/test_rotation.py`**: Tests password generator, rotation logic, and failure recovery.

---

## 10. Industry Comparison: Real-World Problems Other Vaults Have & How We Beat Them

When developers and companies discuss self-hosted secret managers (like HashiCorp Vault, OpenBao, Infisical) on Reddit, YouTube, and GitHub, they consistently complain about 5 major pain points. Here is how our **Containerized Secret Vault** fixes every single one of them:

| Common Pain Point on Reddit / YouTube | Why It Frustrates Developers in Other Vaults | How OUR Containerized Vault Solves It |
| :--- | :--- | :--- |
| **1. The "Unseal" Nightmare** | In HashiCorp Vault, every time a server restarts, the vault locks down and stays dead until 3 engineers manually type Shamir master keys (unsealing). | **Zero-Downtime Auto-Init:** Our vault starts automatically inside Docker without human unseal blocking, reading the master key securely from environment memory. |
| **2. Painful Dev Setup (.env Export)** | In other vaults, developers must click 30 times or write custom scripts just to get their secrets into their local project `.env` file. | **1-Click `.env` Export:** One click on the dashboard (or `GET /secrets/export/env`) downloads all active keys directly into a ready-to-run `.env` file. |
| **3. Complex ACL & Policy Scripting** | Setting up access in enterprise vaults requires writing 50-line HCL/JSON policy documents, turning DevOps into a ticket bottleneck. | **Turnkey RBAC:** Out-of-the-box roles (`admin`, `developer`, `readonly`) with simple JWT tokens. No complex policy coding required. |
| **4. Lack of Live Database Rotation** | Most vaults only store static text; they don't actually log into MySQL and change live passwords on a schedule. | **Built-in Target DB Rotator:** Connects via pymysql, tests the connection before committing, and automatically rolls back if the target database fails. |
| **5. Clunky, Intimidating UI** | Most security tools have either no UI (CLI only) or ugly, complicated dashboards that non-DevOps engineers cannot understand. | **Authentic Warm Minimal Retro UI:** An intuitive, tactile audio-hardware-style console (inspired by Dieter Rams & Teenage Engineering) that anyone can use. |

---

## 11. Quick Cheatsheet for Viva / Interviews

If someone asks you about this project, here is your 30-second summary:

> *"This project is a production-grade **Containerized Secret Vault** built with **FastAPI, Python 3.11, and Docker**. It solves the security problem of hardcoded credentials by storing secrets encrypted at rest using **AES-256-GCM** with fresh **12-byte nonces**. It features **Role-Based Access Control (RBAC)** using JWT tokens, an **immutable audit trail** that logs every access attempt with origin IPs, and an **automated secret rotation engine** using APScheduler that changes live MySQL credentials on a scheduled basis with automated rollback verification. The entire stack runs in isolated Docker containers behind an **Nginx TLS reverse proxy** with rate limiting and security headers."*

---

### Key Commands Reference
* **Start Vault:** Double-click `CyberVault` on Desktop, or run `vault` in terminal, or run `./start.sh`
* **Stop Vault:** Run `vault-stop` in terminal, or run `./stop.sh`
* **Run Tests:** `PYTHONPATH=. .venv/bin/pytest -v tests/`
* **Access Dashboard:** Open `https://localhost` in any web browser.
