import base64
import binascii
import os
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from app.config import settings


class CryptoService:
    """Production-grade AES-256-GCM encryption and decryption service."""

    def __init__(self, master_key_raw: str | None = None):
        key_input = master_key_raw or settings.VAULT_MASTER_KEY
        self._key = self._parse_master_key(key_input)
        self._aesgcm = AESGCM(self._key)

    @staticmethod
    def _parse_master_key(key_str: str) -> bytes:
        if not key_str:
            raise ValueError("VAULT_MASTER_KEY is not configured.")

        # Try base64 decoding first
        try:
            decoded = base64.b64decode(key_str, validate=True)
            if len(decoded) == 32:
                return decoded
        except Exception:
            pass

        # Try hex decoding
        try:
            decoded = bytes.fromhex(key_str)
            if len(decoded) == 32:
                return decoded
        except Exception:
            pass

        # Check if raw bytes string length matches 32 bytes
        raw_bytes = key_str.encode("utf-8")
        if len(raw_bytes) == 32:
            return raw_bytes

        raise ValueError(
            "Invalid VAULT_MASTER_KEY length or encoding. "
            "Master key must be exactly 32 bytes (256 bits), encoded in Base64 or Hex."
        )

    def encrypt(self, plaintext: str) -> tuple[str, str]:
        """
        Encrypts plaintext string using AES-256-GCM.
        Generates a fresh 12-byte (96-bit) cryptographic nonce.
        
        Returns:
            tuple[str, str]: (ciphertext_b64, nonce_b64)
        """
        if plaintext is None:
            raise ValueError("Plaintext cannot be None.")

        # 12-byte nonce recommended for AES-GCM
        nonce = os.urandom(12)
        plaintext_bytes = plaintext.encode("utf-8")
        
        # AESGCM automatically appends the 16-byte authentication tag to ciphertext
        ciphertext = self._aesgcm.encrypt(nonce, plaintext_bytes, None)

        ciphertext_b64 = base64.b64encode(ciphertext).decode("utf-8")
        nonce_b64 = base64.b64encode(nonce).decode("utf-8")

        return ciphertext_b64, nonce_b64

    def decrypt(self, ciphertext_b64: str, nonce_b64: str) -> str:
        """
        Decrypts base64 encoded ciphertext and 12-byte nonce.
        Validates authentication tag to detect any tampering.
        
        Returns:
            str: Decrypted plaintext string.
        """
        try:
            ciphertext = base64.b64decode(ciphertext_b64, validate=True)
            nonce = base64.b64decode(nonce_b64, validate=True)
        except (binascii.Error, ValueError) as exc:
            raise ValueError("Corrupted or malformed base64 ciphertext/nonce.") from exc

        if len(nonce) != 12:
            raise ValueError(f"Invalid nonce length: expected 12 bytes, got {len(nonce)}.")

        try:
            decrypted_bytes = self._aesgcm.decrypt(nonce, ciphertext, None)
            return decrypted_bytes.decode("utf-8")
        except Exception as exc:
            # Cryptographic failure (tampered ciphertext, invalid tag, or incorrect key)
            raise ValueError("Decryption failed: integrity check failed or corrupted ciphertext.") from exc


# Singleton instance
crypto_service = CryptoService()
