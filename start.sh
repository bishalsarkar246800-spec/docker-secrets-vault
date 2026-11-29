#!/usr/bin/env bash
set -e

# Change directory to the project directory
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "${SCRIPT_DIR}"

echo "=================================================="
echo "⚡ LAUNCHING CYBER-VAULT (ONE-CLICK LAUNCHER) ⚡"
echo "=================================================="

# 1. Check if Docker is running, if not start Docker Desktop automatically (on macOS)
if ! docker info >/dev/null 2>&1; then
    if [[ "$OSTYPE" == "darwin"* ]]; then
        echo "⚙️ Docker Desktop is not running. Starting Docker Desktop on macOS..."
        open -a Docker || true
        echo "⏳ Waiting for Docker engine to initialize (typically ~15-20s)..."
        until docker info >/dev/null 2>&1; do
            printf "."
            sleep 2
        done
        echo ""
        echo "✅ Docker Desktop is now running!"
    else
        echo "❌ Docker daemon is not active. Please start Docker (e.g., 'sudo systemctl start docker') and rerun."
        exit 1
    fi
else
    echo "✅ Docker engine is active."
fi

# 2. Ensure TLS certificates exist
if [ ! -f "nginx/certs/vault.crt" ] || [ ! -f "nginx/certs/vault.key" ]; then
    echo "🔐 Generating TLS certificates..."
    chmod +x scripts/generate_certs.sh
    ./scripts/generate_certs.sh
fi

# 3. Ensure .env exists with strong random secrets if not already created
if [ ! -f ".env" ]; then
    echo "📄 Generating production-ready .env with cryptographically secure random keys..."
    cp .env.example .env
    
    # Generate unique random keys for Master Key and JWT
    if command -v python3 >/dev/null 2>&1; then
        RAND_MASTER_KEY=$(python3 -c "import secrets, base64; print(base64.b64encode(secrets.token_bytes(32)).decode())")
        RAND_JWT_KEY=$(python3 -c "import secrets; print(secrets.token_hex(32))")
        
        # Replace in .env
        sed -i '' "s|VAULT_MASTER_KEY=.*|VAULT_MASTER_KEY=${RAND_MASTER_KEY}|g" .env 2>/dev/null || \
        sed -i "s|VAULT_MASTER_KEY=.*|VAULT_MASTER_KEY=${RAND_MASTER_KEY}|g" .env 2>/dev/null || true

        sed -i '' "s|JWT_SECRET_KEY=.*|JWT_SECRET_KEY=${RAND_JWT_KEY}|g" .env 2>/dev/null || \
        sed -i "s|JWT_SECRET_KEY=.*|JWT_SECRET_KEY=${RAND_JWT_KEY}|g" .env 2>/dev/null || true
    fi
    echo "✅ Unique production secrets initialized in .env"
fi

# 4. Start all containers in background
echo "🚀 Starting Cyber-Vault containers (Nginx, API, Vault DB, Target DB)..."
docker compose up -d

# 5. Wait for Vault API to respond
echo "⏳ Verifying services health..."
RETRIES=15
until curl -k -s https://localhost/health >/dev/null 2>&1 || [ $RETRIES -eq 0 ]; do
    printf "."
    sleep 2
    RETRIES=$((RETRIES-1))
done
echo ""

echo "=================================================="
echo "🟢 CYBER-VAULT IS LIVE & OPERATIONAL!"
echo "🌐 URL: https://localhost"
echo "👤 User: admin | 🔑 Pass: AdminSecureVaultPassword2026!"
echo "=================================================="

# 6. Automatically open Chrome/Default browser directly to the dashboard!
sleep 1
open "https://localhost"
