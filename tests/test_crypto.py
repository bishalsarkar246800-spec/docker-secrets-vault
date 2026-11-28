import base64
import os
import pytest
from app.crypto import CryptoService


def test_encryption_and_decryption_cycle():
    """Verify standard encrypt and decrypt produces identical plaintext."""
    service = CryptoService()
    plaintext = "super_secret_db_password_!@#$%"

    ciphertext_b64, nonce_b64 = service.encrypt(plaintext)

    assert ciphertext_b64 is not None
    assert nonce_b64 is not None
    assert ciphertext_b64 != plaintext

    # Nonce must be 12 bytes
    nonce = base64.b64decode(nonce_b64)
    assert len(nonce) == 12

    decrypted = service.decrypt(ciphertext_b64, nonce_b64)
    assert decrypted == plaintext


def test_unique_nonce_per_encryption():
    """Verify every encryption operation produces a distinct nonce and ciphertext."""
    service = CryptoService()
    plaintext = "same_plaintext_content"

    c1, n1 = service.encrypt(plaintext)
    c2, n2 = service.encrypt(plaintext)

    assert n1 != n2, "Nonce must be unique per encryption"
    assert c1 != c2, "Ciphertext must differ due to unique nonces"


def test_tamper_detection():
    """Verify tampering with ciphertext or nonce raises integrity error."""
    service = CryptoService()
    plaintext = "critical_database_token"

    ciphertext_b64, nonce_b64 = service.encrypt(plaintext)
    raw_ciphertext = bytearray(base64.b64decode(ciphertext_b64))

    # Flip one byte in ciphertext
    raw_ciphertext[0] ^= 0xFF
    tampered_ciphertext_b64 = base64.b64encode(raw_ciphertext).decode("utf-8")

    with pytest.raises(ValueError, match="integrity check failed"):
        service.decrypt(tampered_ciphertext_b64, nonce_b64)


def test_invalid_nonce_length():
    """Verify nonces with invalid lengths are rejected."""
    service = CryptoService()
    ciphertext_b64, _ = service.encrypt("payload")

    invalid_nonce_b64 = base64.b64encode(b"short").decode("utf-8")
    with pytest.raises(ValueError, match="Invalid nonce length"):
        service.decrypt(ciphertext_b64, invalid_nonce_b64)


def test_different_master_key_fails_decryption():
    """Decryption with a different master key must fail."""
    key1 = base64.b64encode(os.urandom(32)).decode()
    key2 = base64.b64encode(os.urandom(32)).decode()

    svc1 = CryptoService(master_key_raw=key1)
    svc2 = CryptoService(master_key_raw=key2)

    c, n = svc1.encrypt("confidential")
    with pytest.raises(ValueError, match="integrity check failed"):
        svc2.decrypt(c, n)
