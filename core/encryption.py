"""
Privacy-Preserving Encryption Utilities
Uses Fernet symmetric encryption for data privacy.
"""
import os
import hashlib
import base64
from pathlib import Path
from cryptography.fernet import Fernet


def get_or_create_key(key_file_path):
    """Load existing key or generate a new one."""
    key_path = Path(key_file_path)
    if key_path.exists():
        with open(key_path, 'rb') as f:
            return f.read()
    else:
        key = Fernet.generate_key()
        with open(key_path, 'wb') as f:
            f.write(key)
        return key


def get_cipher():
    from django.conf import settings
    key = get_or_create_key(settings.ENCRYPTION_KEY_FILE)
    return Fernet(key)


def encrypt_data(plaintext: str) -> str:
    """Encrypt string data, return base64 string."""
    cipher = get_cipher()
    encrypted = cipher.encrypt(plaintext.encode('utf-8'))
    return encrypted.decode('utf-8')


def decrypt_data(ciphertext: str) -> str:
    """Decrypt base64 string, return plaintext."""
    cipher = get_cipher()
    decrypted = cipher.decrypt(ciphertext.encode('utf-8'))
    return decrypted.decode('utf-8')


def hash_data(data: str) -> str:
    """SHA-256 hash for blockchain integrity verification."""
    return hashlib.sha256(data.encode('utf-8')).hexdigest()


def generate_anonymous_id(user_id: int, salt: str = "mcs_salt") -> str:
    """Generate anonymous pseudonym for privacy-preserving identity."""
    raw = f"{user_id}{salt}mcs_consortium"
    return "ANON_" + hashlib.sha256(raw.encode()).hexdigest()[:12].upper()
