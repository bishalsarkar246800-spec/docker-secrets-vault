#!/usr/bin/env bash
set -euo pipefail

CERT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)/nginx/certs"
mkdir -p "${CERT_DIR}"

KEY_FILE="${CERT_DIR}/vault.key"
CRT_FILE="${CERT_DIR}/vault.crt"

if [ -f "${KEY_FILE}" ] && [ -f "${CRT_FILE}" ]; then
  echo "TLS certificates already exist at ${CERT_DIR}."
  exit 0
fi

echo "Generating self-signed TLS certificates for Containerized Secure Vault..."
openssl req -x509 -nodes -days 365 -newkey rsa:2048 \
  -keyout "${KEY_FILE}" \
  -out "${CRT_FILE}" \
  -subj "/C=US/ST=Security/L=Vault/O=SecureVault/CN=localhost" \
  -addext "subjectAltName=DNS:localhost,IP:127.0.0.1"

chmod 600 "${KEY_FILE}"
chmod 644 "${CRT_FILE}"

echo "Certificates successfully generated:"
echo " - Private Key: ${KEY_FILE}"
echo " - Certificate: ${CRT_FILE}"
