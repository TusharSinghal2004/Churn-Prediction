import os
from cryptography.fernet import Fernet

key = os.environ.get("CREDENTIALS_ENCRYPTION_KEY")
if not key:
    if os.getenv("APP_ENV") == "production":
        raise RuntimeError("CREDENTIALS_ENCRYPTION_KEY is required in production")
    key = Fernet.generate_key().decode()

fernet = Fernet(key.encode())

def encrypt_credentials(data: str) -> str:
    return fernet.encrypt(data.encode()).decode()

def decrypt_credentials(encrypted_data: str) -> str:
    return fernet.decrypt(encrypted_data.encode()).decode()
