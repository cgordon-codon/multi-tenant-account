"""
Data encryption and cryptographic utilities.

This module provides:
- Encryption at rest for sensitive data
- Field-level encryption
- Key management
- Secure token generation
- Cryptographic utilities
"""

import os
import secrets
import base64
import hashlib
import hmac
from typing import Optional, Tuple, Dict, Any, List
from datetime import datetime, timedelta
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
import logging

from ..core import settings

logger = logging.getLogger(__name__)


class EncryptionError(Exception):
    """Custom exception for encryption errors."""
    pass


class KeyManager:
    """Manage encryption keys with rotation support."""
    
    def __init__(self, master_key: Optional[str] = None):
        self.master_key = master_key or settings.secret_key
        self.key_cache: Dict[str, bytes] = {}
        self.rotation_interval = timedelta(days=90)  # Rotate keys every 90 days
    
    def derive_key(self, purpose: str, salt: Optional[bytes] = None) -> bytes:
        """Derive a key for specific purpose using PBKDF2."""
        if purpose in self.key_cache:
            return self.key_cache[purpose]
        
        if not salt:
            salt = hashlib.sha256(purpose.encode()).digest()
        
        kdf = PBKDF2HMAC(
            algorithm=hashes.SHA256(),
            length=32,
            salt=salt,
            iterations=100000,
        )
        
        key = kdf.derive(self.master_key.encode())
        self.key_cache[purpose] = key
        return key
    
    def generate_data_key(self) -> Tuple[bytes, bytes]:
        """Generate a new data encryption key."""
        # Generate random key
        data_key = secrets.token_bytes(32)
        
        # Encrypt data key with master key
        fernet = Fernet(base64.urlsafe_b64encode(self.derive_key("data_key_encryption")))
        encrypted_key = fernet.encrypt(data_key)
        
        return data_key, encrypted_key
    
    def decrypt_data_key(self, encrypted_key: bytes) -> bytes:
        """Decrypt a data encryption key."""
        fernet = Fernet(base64.urlsafe_b64encode(self.derive_key("data_key_encryption")))
        return fernet.decrypt(encrypted_key)
    
    def rotate_key(self, old_key: bytes, new_key: bytes, data: bytes) -> bytes:
        """Rotate encryption key for data."""
        # Decrypt with old key
        old_fernet = Fernet(base64.urlsafe_b64encode(old_key))
        decrypted = old_fernet.decrypt(data)
        
        # Encrypt with new key
        new_fernet = Fernet(base64.urlsafe_b64encode(new_key))
        return new_fernet.encrypt(decrypted)


class DataEncryptor:
    """Encrypt and decrypt data with various algorithms."""
    
    def __init__(self, key_manager: Optional[KeyManager] = None):
        self.key_manager = key_manager or KeyManager()
    
    def encrypt_field(self, value: str, field_name: str) -> Dict[str, str]:
        """Encrypt a field value with field-specific key."""
        if not value:
            return {"encrypted": "", "nonce": "", "tag": ""}
        
        # Derive field-specific key
        key = self.key_manager.derive_key(f"field:{field_name}")
        
        # Use AES-GCM for authenticated encryption
        aesgcm = AESGCM(key)
        nonce = os.urandom(12)
        
        # Encrypt and authenticate
        ciphertext = aesgcm.encrypt(nonce, value.encode(), field_name.encode())
        
        return {
            "encrypted": base64.b64encode(ciphertext).decode(),
            "nonce": base64.b64encode(nonce).decode(),
            "version": "1"  # For future algorithm changes
        }
    
    def decrypt_field(self, encrypted_data: Dict[str, str], field_name: str) -> str:
        """Decrypt a field value."""
        if not encrypted_data.get("encrypted"):
            return ""
        
        try:
            # Derive field-specific key
            key = self.key_manager.derive_key(f"field:{field_name}")
            
            # Decode from base64
            ciphertext = base64.b64decode(encrypted_data["encrypted"])
            nonce = base64.b64decode(encrypted_data["nonce"])
            
            # Decrypt and verify
            aesgcm = AESGCM(key)
            plaintext = aesgcm.decrypt(nonce, ciphertext, field_name.encode())
            
            return plaintext.decode()
            
        except Exception as e:
            logger.error(f"Field decryption error: {e}")
            raise EncryptionError(f"Failed to decrypt field {field_name}")
    
    def encrypt_pii(self, data: Dict[str, Any], pii_fields: List[str]) -> Dict[str, Any]:
        """Encrypt PII fields in a data dictionary."""
        encrypted_data = data.copy()
        
        for field in pii_fields:
            if field in data and data[field]:
                encrypted_data[f"{field}_encrypted"] = self.encrypt_field(
                    str(data[field]),
                    field
                )
                # Remove original field
                del encrypted_data[field]
        
        return encrypted_data
    
    def decrypt_pii(self, data: Dict[str, Any], pii_fields: List[str]) -> Dict[str, Any]:
        """Decrypt PII fields in a data dictionary."""
        decrypted_data = data.copy()
        
        for field in pii_fields:
            encrypted_field = f"{field}_encrypted"
            if encrypted_field in data:
                decrypted_data[field] = self.decrypt_field(
                    data[encrypted_field],
                    field
                )
                # Remove encrypted field
                del decrypted_data[encrypted_field]
        
        return decrypted_data
    
    def encrypt_file(self, file_data: bytes, file_name: str) -> Tuple[bytes, Dict[str, str]]:
        """Encrypt file data."""
        # Generate file-specific key
        file_key, encrypted_key = self.key_manager.generate_data_key()
        
        # Encrypt file
        fernet = Fernet(base64.urlsafe_b64encode(file_key))
        encrypted_data = fernet.encrypt(file_data)
        
        # Create metadata
        metadata = {
            "encrypted_key": base64.b64encode(encrypted_key).decode(),
            "file_name": file_name,
            "encrypted_at": datetime.utcnow().isoformat(),
            "algorithm": "fernet"
        }
        
        return encrypted_data, metadata
    
    def decrypt_file(self, encrypted_data: bytes, metadata: Dict[str, str]) -> bytes:
        """Decrypt file data."""
        try:
            # Decrypt file key
            encrypted_key = base64.b64decode(metadata["encrypted_key"])
            file_key = self.key_manager.decrypt_data_key(encrypted_key)
            
            # Decrypt file
            fernet = Fernet(base64.urlsafe_b64encode(file_key))
            return fernet.decrypt(encrypted_data)
            
        except Exception as e:
            logger.error(f"File decryption error: {e}")
            raise EncryptionError("Failed to decrypt file")


class SecureTokenGenerator:
    """Generate secure tokens for various purposes."""
    
    def __init__(self):
        self.token_chars = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
    
    def generate_token(self, length: int = 32) -> str:
        """Generate a secure random token."""
        return secrets.token_urlsafe(length)
    
    def generate_numeric_code(self, length: int = 6) -> str:
        """Generate numeric code (e.g., for MFA)."""
        return ''.join(secrets.choice('0123456789') for _ in range(length))
    
    def generate_secure_code(self, length: int = 8) -> str:
        """Generate alphanumeric code."""
        return ''.join(secrets.choice(self.token_chars) for _ in range(length))
    
    def generate_api_key(self, length: int = 64) -> str:
        """Generate API key with prefix."""
        prefix = "sk_live_" if settings.environment == "production" else "sk_test_"
        token = self.generate_token(length - len(prefix))
        return f"{prefix}{token}"
    
    def generate_api_secret(self, length: int = 128) -> str:
        """Generate API secret."""
        return self.generate_token(length)
    
    def generate_session_id(self) -> str:
        """Generate secure session ID."""
        return f"sess_{self.generate_token(48)}"
    
    def generate_token_id(self) -> str:
        """Generate unique token ID for JWT."""
        timestamp = int(datetime.utcnow().timestamp())
        random_part = self.generate_token(16)
        return f"{timestamp}_{random_part}"
    
    def hash_token(self, token: str, salt: Optional[str] = None) -> str:
        """Create secure hash of token."""
        if salt:
            token = f"{salt}:{token}"
        return hashlib.sha256(token.encode()).hexdigest()
    
    def verify_token_hash(self, token: str, hash: str, salt: Optional[str] = None) -> bool:
        """Verify token against hash."""
        return self.hash_token(token, salt) == hash


class CryptoUtils:
    """Cryptographic utility functions."""
    
    @staticmethod
    def constant_time_compare(a: str, b: str) -> bool:
        """Compare two strings in constant time to prevent timing attacks."""
        return hmac.compare_digest(a.encode(), b.encode())
    
    @staticmethod
    def generate_salt() -> str:
        """Generate a random salt."""
        return secrets.token_hex(32)
    
    @staticmethod
    def hash_with_salt(value: str, salt: str) -> str:
        """Hash value with salt using SHA256."""
        return hashlib.sha256(f"{salt}:{value}".encode()).hexdigest()
    
    @staticmethod
    def generate_hmac(key: str, message: str) -> str:
        """Generate HMAC for message authentication."""
        return hmac.new(
            key.encode(),
            message.encode(),
            hashlib.sha256
        ).hexdigest()
    
    @staticmethod
    def verify_hmac(key: str, message: str, signature: str) -> bool:
        """Verify HMAC signature."""
        expected = CryptoUtils.generate_hmac(key, message)
        return hmac.compare_digest(expected, signature)
    
    @staticmethod
    def mask_sensitive_data(value: str, visible_chars: int = 4) -> str:
        """Mask sensitive data for logging."""
        if len(value) <= visible_chars * 2:
            return "*" * len(value)
        
        return f"{value[:visible_chars]}{'*' * (len(value) - visible_chars * 2)}{value[-visible_chars:]}"
    
    @staticmethod
    def anonymize_email(email: str) -> str:
        """Anonymize email address."""
        if "@" not in email:
            return CryptoUtils.mask_sensitive_data(email)
        
        local, domain = email.split("@", 1)
        return f"{CryptoUtils.mask_sensitive_data(local, 2)}@{domain}"
    
    @staticmethod
    def anonymize_ip(ip: str) -> str:
        """Anonymize IP address."""
        parts = ip.split(".")
        if len(parts) == 4:
            # IPv4: Keep first two octets
            return f"{parts[0]}.{parts[1]}.xxx.xxx"
        else:
            # IPv6 or other: mask half
            return CryptoUtils.mask_sensitive_data(ip, len(ip) // 4)


# Global instances
key_manager = KeyManager()
data_encryptor = DataEncryptor(key_manager)
token_generator = SecureTokenGenerator()
crypto_utils = CryptoUtils()


# Convenience functions

def encrypt_data(data: str, purpose: str = "general") -> Dict[str, str]:
    """Encrypt data with purpose-specific key."""
    return data_encryptor.encrypt_field(data, purpose)


def decrypt_data(encrypted_data: Dict[str, str], purpose: str = "general") -> str:
    """Decrypt data with purpose-specific key."""
    return data_encryptor.decrypt_field(encrypted_data, purpose)


def generate_secure_token(length: int = 32) -> str:
    """Generate a secure random token."""
    return token_generator.generate_token(length)


def hash_api_key(api_key: str) -> str:
    """Hash API key for storage."""
    salt = key_manager.derive_key("api_key_salt").hex()
    return crypto_utils.hash_with_salt(api_key, salt)


def verify_api_key_hash(api_key: str, hash: str) -> bool:
    """Verify API key against stored hash."""
    salt = key_manager.derive_key("api_key_salt").hex()
    return crypto_utils.hash_with_salt(api_key, salt) == hash