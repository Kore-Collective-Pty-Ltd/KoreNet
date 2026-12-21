"""SWIFT gpi Tracker pull client (optional, read-only, fail-closed).

Given our outward UETR, query the gpi Tracker for the payment's transaction
status and the beneficiary/account-servicer confirmation reference. Only a
configured tracker URL activates this path; otherwise it returns ``None`` and
captures nothing (never a fabricated confirmation).
"""

from __future__ import annotations

import json
import logging
import urllib.error
import urllib.request
from typing import Optional

from .config import Settings
from .models import AckSource, BankRole, InwardConfirmation

logger = logging.getLogger("ici.gpi")


class GpiTrackerClient:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings

    @property
    def enabled(self) -> bool:
        return self._settings.gpi_configured

    def poll(self, uetr: str) -> Optional[InwardConfirmation]:
        """Return a captured confirmation for ``uetr`` if the Tracker reports a
        real credit confirmation, else ``None``. Fail-closed on any error."""
        uetr = (uetr or "").strip().lower()
        if not uetr:
            return None
        if not self.enabled:
            logger.info(
                json.dumps(
                    {
                        "severity": "LOW",
                        "source": "ici.gpi",
                        "message": "gpi Tracker not configured; poll is a no-op.",
                    }
                )
            )
            return None

        base = self._settings.gpi_tracker_url.rstrip("/")
        url = f"{base}/tracker/v4/payments/{uetr}/transactions"
        req = urllib.request.Request(url, method="GET")
        req.add_header("Accept", "application/json")
        if self._settings.gpi_tracker_api_key:
            req.add_header(
                "Authorization", f"Bearer {self._settings.gpi_tracker_api_key}"
            )
        try:
            with urllib.request.urlopen(
                req, timeout=self._settings.gpi_timeout_s
            ) as resp:
                if resp.status != 200:
                    return None
                body = json.loads(resp.read().decode("utf-8"))
        except (urllib.error.URLError, TimeoutError, ValueError) as exc:
            logger.error(
                json.dumps(
                    {
                        "severity": "HIGH",
                        "topic": self._settings.infra_error_topic,
                        "source": "ici.gpi.poll",
                        "message": f"gpi Tracker unreachable (fail-closed): {exc}",
                        "uetr": uetr,
                    }
                )
            )
            return None

        return self._map(uetr, body)

    def _map(self, uetr: str, body: dict) -> Optional[InwardConfirmation]:
        confirmed = {
            s.strip().upper()
            for s in self._settings.gpi_confirmed_statuses.split(",")
            if s.strip()
        }
        txns = body.get("transactionInfos") or body.get("transactions") or []
        for tx in txns:
            status = str(tx.get("transactionStatus") or tx.get("status") or "").upper()
            if status not in confirmed:
                continue
            # The beneficiary/account-servicer confirmation reference.
            ref = (
                tx.get("confirmedAmount", {}).get("reference")
                if isinstance(tx.get("confirmedAmount"), dict)
                else None
            )
            ref = ref or tx.get("beneficiaryReference") or tx.get("uetr") or uetr
            amt_obj = tx.get("confirmedAmount") or tx.get("instructedAmount") or {}
            return InwardConfirmation(
                uetr=uetr,
                bank_reference=str(ref),
                source=AckSource.GPI,
                swift=tx.get("beneficiaryBank") or tx.get("receiverBic"),
                bank_role=BankRole.BENEFICIARY,
                amount=(str(amt_obj.get("amount")) if amt_obj.get("amount") else None),
                currency=amt_obj.get("currency"),
                ack_status=status,
                evidence_ref=f"gpi:{status}:{ref}",
            )
        return None
