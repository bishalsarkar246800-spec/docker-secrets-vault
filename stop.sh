#!/usr/bin/env bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "${SCRIPT_DIR}"

echo "=================================================="
echo "🛑 STOPPING CYBER-VAULT..."
echo "=================================================="

docker compose down

echo "✅ All vault containers have been safely stopped."
echo "=================================================="
