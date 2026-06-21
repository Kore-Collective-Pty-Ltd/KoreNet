"""OneLake / Fabric staging for curated feedback datasets.

Uploads the curated dataset file to OneLake via the ADLS Gen2 DataLake API
using Workload Identity. Azure SDKs are imported lazily.
"""

from __future__ import annotations

import logging
import os
from typing import Callable

from .config import FeedbackLoopSettings

logger = logging.getLogger("korenet.ml_feedback.onelake")


class OneLakeStager:
    """Uploads a local dataset file to a OneLake filesystem path."""

    def __init__(
        self,
        settings: FeedbackLoopSettings,
        credential_factory: Callable[[], object] | None = None,
    ) -> None:
        self._settings = settings
        self._credential_factory = credential_factory

    def _credential(self) -> object:
        if self._credential_factory is not None:
            return self._credential_factory()
        from azure.identity import DefaultAzureCredential  # lazy

        return DefaultAzureCredential()

    def upload(self, local_path: str, *, remote_name: str | None = None) -> str:
        """Upload ``local_path`` into ``onelake_dataset_path``.

        Returns the full OneLake path of the uploaded file.
        """
        from azure.storage.filedatalake import DataLakeServiceClient  # lazy

        s = self._settings
        if not s.onelake_filesystem:
            raise RuntimeError(
                "ONELAKE_FILESYSTEM is not configured; cannot stage dataset to OneLake"
            )
        remote_name = remote_name or os.path.basename(local_path)
        remote_path = f"{s.onelake_dataset_path.rstrip('/')}/{remote_name}"

        service = DataLakeServiceClient(
            account_url=s.onelake_account_url, credential=self._credential()  # type: ignore[arg-type]
        )
        file_system = service.get_file_system_client(s.onelake_filesystem)
        file_client = file_system.get_file_client(remote_path)

        with open(local_path, "rb") as fh:
            data = fh.read()
        file_client.upload_data(data, overwrite=True)

        full_path = f"{s.onelake_filesystem}/{remote_path}"
        logger.info("staged curated dataset to OneLake: %s (%d bytes)", full_path, len(data))
        return full_path
