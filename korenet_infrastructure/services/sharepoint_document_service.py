"""
SharePointDocumentService — KoreNet sovereign document store.

All generated documents (pay packs, vault PDFs, KIP reports, settlements,
transactions) MUST be stored via this service going forward.
Storage target: https://4one7.sharepoint.com/sites/Docs  (docs.korenet.cloud)

Auth: Azure Managed Identity (DefaultAzureCredential) in-cluster;
      falls back to az CLI token in local dev.

Folder routing:
    pay_pack / final_pack   →  01 - Payment Packs/Approved
    settlement / sitrep     →  02 - Settlement Records/Daily SITREPs
    vault / pof             →  03 - Vault Documents/Active
    kip / kyc               →  04 - KIP Reports/Approved
    ncd                     →  05 - NCD Documents/Certificates
    compliance / audit      →  06 - Legal & Compliance/Audit Trails
    runbook / deployment    →  07 - Operations/Deployment Artifacts
    client / statement      →  08 - Client Documents/Statements
    treasury / fx           →  09 - Treasury/FX Records
    esim / iot              →  10 - eSIM & IoT/Provisioning
    transaction             →  11 - Transactions/Payment Execution
"""
from __future__ import annotations

import logging
import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests

logger = logging.getLogger(__name__)

# ── Site / Drive constants ────────────────────────────────────────────────────
_SITE_ID  = "4one7.sharepoint.com,e7b55207-7058-4a80-82de-df7e9f282616,086f00bc-5850-468a-8203-60b5ae4ef12e"
_DRIVE_ID = "b!B1K151hwgEqC3t9-nygmFrwAbwhQWIpGggNgta5O8S7_jxULDnAuTK8x1sA9QtDX"
_GRAPH    = "https://graph.microsoft.com/v1.0"
_SP_BASE  = f"{_GRAPH}/drives/{_DRIVE_ID}"


class SharePointDocumentConflictError(RuntimeError):
    """Raised when create-only or eTag-bound document writes conflict."""

# ── Folder routing map ────────────────────────────────────────────────────────
_FOLDER_MAP: dict[str, str] = {
    "pay_pack":       "01 - Payment Packs/Approved",
    "final_pack":     "01 - Payment Packs/Approved",
    "swift":          "01 - Payment Packs/SWIFT Messages",
    "deposit_slip":   "01 - Payment Packs/Deposit Slips",
    "settlement":     "02 - Settlement Records/Daily SITREPs",
    "reconciliation": "02 - Settlement Records/Reconciliation",
    "exception":      "02 - Settlement Records/Exceptions",
    "sitrep":         "02 - Settlement Records/Daily SITREPs",
    "vault":          "03 - Vault Documents/Active",
    "pof":            "03 - Vault Documents/Active",
    "custody":        "03 - Vault Documents/Custody Manifests",
    "lick":           "03 - Vault Documents/LICK Anchors",
    "kip":            "04 - KIP Reports/Approved",
    "kyc":            "04 - KIP Reports/Approved",
    "ncd":            "05 - NCD Documents/Certificates",
    "trade":          "05 - NCD Documents/Trade Documents",
    "compliance":     "06 - Legal & Compliance/Regulatory Filings",
    "audit":          "06 - Legal & Compliance/Audit Trails",
    "contract":       "06 - Legal & Compliance/Contracts",
    "pci":            "06 - Legal & Compliance/PCI-DSS",
    "runbook":        "07 - Operations/Runbooks",
    "deployment":     "07 - Operations/Deployment Artifacts",
    "incident":       "07 - Operations/Incident Reports",
    "build":          "07 - Operations/Build Logs",
    "onboarding":     "08 - Client Documents/Onboarding",
    "statement":      "08 - Client Documents/Statements",
    "kyc_client":     "08 - Client Documents/KYC",
    "treasury":       "09 - Treasury/Positions",
    "fx":             "09 - Treasury/FX Records",
    "nostro":         "09 - Treasury/Nostro Reports",
    "esim":           "10 - eSIM & IoT/Provisioning",
    "iot":            "10 - eSIM & IoT/Device Manifests",
    "billing":        "10 - eSIM & IoT/Billing Records",
    "transaction":    "11 - Transactions/Payment Execution",
    "crypto":         "11 - Transactions/Crypto",
    "approval":       "11 - Transactions/Approvals",
    "archive":        "99 - Archive/Legacy Local",
}


def _get_token() -> str:
    """Acquire a Graph API token via Managed Identity, then az CLI fallback."""
    # 1. Managed Identity (in-cluster Workload Identity)
    try:
        from azure.identity import DefaultAzureCredential  # type: ignore
        cred = DefaultAzureCredential()
        token = cred.get_token("https://graph.microsoft.com/.default")
        return token.token
    except Exception:
        pass

    # 2. az CLI fallback (local dev)
    import subprocess  # noqa: S404
    result = subprocess.run(  # noqa: S603
        ["az", "account", "get-access-token",
         "--resource", "https://graph.microsoft.com",
         "--query", "accessToken", "-o", "tsv"],
        capture_output=True, text=True, check=True,
    )
    return result.stdout.strip()


class SharePointDocumentService:
    """Upload KoreNet documents to the sovereign SharePoint document store."""

    def __init__(self) -> None:
        self._token: str | None = None

    def _headers(self) -> dict[str, str]:
        if not self._token:
            self._token = _get_token()
        return {
            "Authorization": f"Bearer {self._token}",
            "Content-Type": "application/octet-stream",
        }

    def _refresh_token(self) -> None:
        self._token = _get_token()

    def _sp_folder(self, doc_type: str) -> str:
        key = doc_type.lower().replace("-", "_").replace(" ", "_")
        return _FOLDER_MAP.get(key, "99 - Archive/Legacy Local")

    def upload_file(
        self,
        file_path: str | Path,
        doc_type: str,
        *,
        sp_folder: str | None = None,
        remote_filename: str | None = None,
        correlation_id: str | None = None,
    ) -> dict[str, Any]:
        """Upload a file from disk to SharePoint."""
        path = Path(file_path)
        with open(path, "rb") as f:
            content = f.read()
        return self.upload_bytes(
            content,
            doc_type,
            filename=remote_filename or path.name,
            sp_folder=sp_folder,
            correlation_id=correlation_id,
        )

    def upload_bytes(
        self,
        content: bytes,
        doc_type: str,
        filename: str,
        *,
        sp_folder: str | None = None,
        correlation_id: str | None = None,
        expected_etag: str | None = None,
        create_only: bool = False,
    ) -> dict[str, Any]:
        """Upload bytes to SharePoint, returning the file URL and metadata."""
        folder   = sp_folder or self._sp_folder(doc_type)
        cid      = correlation_id or str(uuid.uuid4())
        enc_path = folder.replace(" ", "%20").replace("&", "%26").replace("+", "%2B")
        url      = f"{_SP_BASE}/root:/{enc_path}/{filename}:/content"

        for attempt in range(2):
            try:
                hdrs = self._headers()
                if expected_etag:
                    hdrs["If-Match"] = expected_etag
                elif create_only:
                    hdrs["If-None-Match"] = "*"
                resp = requests.put(url, headers=hdrs, data=content, timeout=60)
                if resp.status_code == 401 and attempt == 0:
                    self._refresh_token()
                    continue
                if resp.status_code in {409, 412}:
                    raise SharePointDocumentConflictError(
                        "SharePoint document version conflict"
                    )
                resp.raise_for_status()
                item = resp.json()
                sp_url = item.get("webUrl", "")
                logger.info(
                    "SharePoint upload OK",
                    extra={
                        "correlationId": cid,
                        "severity": "INFO",
                        "source": "SharePointDocumentService",
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                        "file": filename,
                        "folder": folder,
                        "spUrl": sp_url,
                        "bytes": len(content),
                        "docType": doc_type,
                    },
                )
                return {
                    "success": True,
                    "spUrl": sp_url,
                    "spItemId": item.get("id"),
                    "eTag": item.get("eTag"),
                    "folder": folder,
                    "filename": filename,
                    "bytes": len(content),
                    "correlationId": cid,
                    "uploadedAt": datetime.now(timezone.utc).isoformat(),
                }
            except SharePointDocumentConflictError:
                raise
            except Exception as exc:
                logger.error(
                    "SharePoint upload failed: %s", exc,
                    extra={"correlationId": cid, "severity": "HIGH",
                           "source": "SharePointDocumentService",
                           "timestamp": datetime.now(timezone.utc).isoformat()},
                )
                if attempt == 0:
                    self._refresh_token()
                else:
                    raise
        return {"success": False, "correlationId": cid}


# ── Module-level singleton ───────────────────────────────────────────────────
_svc: SharePointDocumentService | None = None


def get_sharepoint_service() -> SharePointDocumentService:
    global _svc
    if _svc is None:
        _svc = SharePointDocumentService()
    return _svc


def upload_to_sharepoint(
    file_path_or_bytes: str | Path | bytes,
    doc_type: str,
    filename: str | None = None,
    *,
    sp_folder: str | None = None,
    correlation_id: str | None = None,
) -> dict[str, Any]:
    """
    Convenience function — call this from any document generator.

    Examples:
        upload_to_sharepoint(pdf_path, "pay_pack")
        upload_to_sharepoint(pdf_bytes, "vault", filename="custody_manifest.pdf")
        upload_to_sharepoint(pdf_path, "kip", sp_folder="04 - KIP Reports/Pending")
    """
    svc = get_sharepoint_service()
    if isinstance(file_path_or_bytes, bytes):
        assert filename, "filename required when uploading bytes"
        return svc.upload_bytes(
            file_path_or_bytes, doc_type, filename,
            sp_folder=sp_folder, correlation_id=correlation_id,
        )
    return svc.upload_file(
        file_path_or_bytes, doc_type,
        sp_folder=sp_folder, remote_filename=filename,
        correlation_id=correlation_id,
    )
