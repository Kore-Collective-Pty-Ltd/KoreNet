import os
from typing import Optional
from azure.identity import DefaultAzureCredential
from azure.keyvault.secrets import SecretClient


def get_secret(vault_name: str, secret_name: str) -> Optional[str]:
    url = f"https://{vault_name}.vault.azure.net"
    cred = DefaultAzureCredential()
    client = SecretClient(vault_url=url, credential=cred)
    try:
        return client.get_secret(secret_name).value
    except Exception:
        return None
