<<<<<<< origin/main
"""Object storage abstraction for MinIO (local) and Azure Blob (prod)."""

from __future__ import annotations

import io
import json
from typing import Any

from essl_common.config import get_settings
from essl_common.logging import get_logger
from minio import Minio

logger = get_logger("storage")


class StorageClient:
    def __init__(self) -> None:
        self.settings = get_settings()
        self._client: Minio | None = None

    def _get_client(self) -> Minio:
        if self._client is None:
            self._client = Minio(
                self.settings.minio_endpoint,
                access_key=self.settings.minio_access_key,
                secret_key=self.settings.minio_secret_key,
                secure=self.settings.minio_use_ssl,
            )
            if not self._client.bucket_exists(self.settings.minio_bucket):
                self._client.make_bucket(self.settings.minio_bucket)
                logger.info("Created bucket", bucket=self.settings.minio_bucket)
        return self._client

    def upload_json(self, key: str, data: dict[str, Any] | list[Any]) -> str:
        client = self._get_client()
        payload = json.dumps(data, default=str).encode("utf-8")
        client.put_object(
            self.settings.minio_bucket,
            key,
            io.BytesIO(payload),
            len(payload),
            content_type="application/json",
        )
        logger.info("Uploaded JSON", key=key, size=len(payload))
        return f"s3://{self.settings.minio_bucket}/{key}"

    def upload_text(self, key: str, text: str, content_type: str = "text/plain") -> str:
        client = self._get_client()
        payload = text.encode("utf-8")
        client.put_object(
            self.settings.minio_bucket,
            key,
            io.BytesIO(payload),
            len(payload),
            content_type=content_type,
        )
        return f"s3://{self.settings.minio_bucket}/{key}"

    def download_json(self, key: str) -> dict[str, Any] | list[Any]:
        client = self._get_client()
        response = client.get_object(self.settings.minio_bucket, key)
        data: dict[str, Any] | list[Any] = json.loads(response.read())
        response.close()
        response.release_conn()
        return data

    def download_text(self, key: str) -> str:
        client = self._get_client()
        response = client.get_object(self.settings.minio_bucket, key)
        text = response.read().decode("utf-8")
        response.close()
        response.release_conn()
        return text

    def check_health(self) -> bool:
        try:
            client = self._get_client()
            client.bucket_exists(self.settings.minio_bucket)
            return True
        except Exception:
            return False


_storage_client: StorageClient | None = None


def get_storage() -> StorageClient:
    global _storage_client
    if _storage_client is None:
        _storage_client = StorageClient()
    return _storage_client
=======
"""Object storage abstraction for MinIO (local) and Azure Blob (prod)."""

from __future__ import annotations

import io
import json
from typing import Any

from essl_common.config import get_settings
from essl_common.logging import get_logger
from minio import Minio

logger = get_logger("storage")


class StorageClient:
    def __init__(self) -> None:
        self.settings = get_settings()
        self._client: Minio | None = None

    def _get_client(self) -> Minio:
        if self._client is None:
            self._client = Minio(
                self.settings.minio_endpoint,
                access_key=self.settings.minio_access_key,
                secret_key=self.settings.minio_secret_key,
                secure=self.settings.minio_use_ssl,
            )
            if not self._client.bucket_exists(self.settings.minio_bucket):
                self._client.make_bucket(self.settings.minio_bucket)
                logger.info("Created bucket", bucket=self.settings.minio_bucket)
        return self._client

    def upload_json(self, key: str, data: dict[str, Any] | list[Any]) -> str:
        client = self._get_client()
        payload = json.dumps(data, default=str).encode("utf-8")
        client.put_object(
            self.settings.minio_bucket,
            key,
            io.BytesIO(payload),
            len(payload),
            content_type="application/json",
        )
        logger.info("Uploaded JSON", key=key, size=len(payload))
        return f"s3://{self.settings.minio_bucket}/{key}"

    def upload_text(self, key: str, text: str, content_type: str = "text/plain") -> str:
        client = self._get_client()
        payload = text.encode("utf-8")
        client.put_object(
            self.settings.minio_bucket,
            key,
            io.BytesIO(payload),
            len(payload),
            content_type=content_type,
        )
        return f"s3://{self.settings.minio_bucket}/{key}"

    def download_json(self, key: str) -> dict[str, Any] | list[Any]:
        client = self._get_client()
        response = client.get_object(self.settings.minio_bucket, key)
        data: dict[str, Any] | list[Any] = json.loads(response.read())
        response.close()
        response.release_conn()
        return data

    def download_text(self, key: str) -> str:
        client = self._get_client()
        response = client.get_object(self.settings.minio_bucket, key)
        text = response.read().decode("utf-8")
        response.close()
        response.release_conn()
        return text

    def check_health(self) -> bool:
        try:
            client = self._get_client()
            client.bucket_exists(self.settings.minio_bucket)
            return True
        except Exception:
            return False


_storage_client: StorageClient | None = None


def get_storage() -> StorageClient:
    global _storage_client
    if _storage_client is None:
        _storage_client = StorageClient()
    return _storage_client
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
