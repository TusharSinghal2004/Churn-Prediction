import os
from cryptography.fernet import Fernet

key = os.environ.get("CREDENTIALS_ENCRYPTION_KEY")
if not key:
    key = Fernet.generate_key().decode()

fernet = Fernet(key.encode())

def encrypt_credentials(data: str) -> str:
    return fernet.encrypt(data.encode()).decode()

def decrypt_credentials(encrypted_data: str) -> str:
    return fernet.decrypt(encrypted_data.encode()).decode()
