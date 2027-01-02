import hashlib
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from cryptography.fernet import Fernet, InvalidToken

_hasher = PasswordHasher()


class EncryptionConfigError(RuntimeError):
    """Raised when OPENTICK_ENCRYPTION_KEY is missing or invalid."""


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    try:
        return _hasher.verify(password_hash, password)
    except VerificationError, InvalidHashError:
        return False


def generate_opaque_token() -> str:
    return secrets.token_urlsafe(32)


def hash_token(raw_token: str) -> bytes:
    return hashlib.sha256(raw_token.encode("utf-8")).digest()


def generate_encryption_key() -> str:
    return Fernet.generate_key().decode("ascii")


def _get_fernet(encryption_key: str) -> Fernet:
    key = encryption_key.strip()
    if not key:
        raise EncryptionConfigError("OPENTICK_ENCRYPTION_KEY is not configured on this server.")
    try:
        return Fernet(key.encode("ascii"))
    except (ValueError, TypeError) as exc:
        raise EncryptionConfigError("OPENTICK_ENCRYPTION_KEY is not a valid Fernet key.") from exc


def encrypt_secret(plaintext: str, encryption_key: str) -> bytes:
    return _get_fernet(encryption_key).encrypt(plaintext.encode("utf-8"))


def decrypt_secret(ciphertext: bytes, encryption_key: str) -> str:
    fernet = _get_fernet(encryption_key)
    try:
        return fernet.decrypt(ciphertext).decode("utf-8")
    except InvalidToken as exc:
        raise EncryptionConfigError(
            "Stored API key could not be decrypted with the current OPENTICK_ENCRYPTION_KEY."
        ) from exc


def mask_secret_hint(secret: str) -> str:
    cleaned = secret.strip()
    if len(cleaned) <= 4:
        return "••••"
    return f"...{cleaned[-4:]}"
