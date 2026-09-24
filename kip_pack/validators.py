import os
import re
from typing import Dict, List


def assert_non_blank_swift(fields: Dict[str, str]) -> None:
    required = ["20", "32A", "50K", "57A", "59", "70", "72", "121"]
    for k in required:
        v = fields.get(k, "")
        if not v or not v.strip():
            raise ValueError(f"MT103 field {k} is blank")


def assert_koreid_in_remittance(remit: str) -> None:
    # `kip_pack.pack_builder` writes the KoreID as "/KORE/<id>" in the
    # remittance lines (Field 70 / pacs.008 RmtInf), so the canonical marker
    # is `/KORE/`. The legacy `KORE-` / `KOREID` markers are still accepted
    # for back-compat with older callers that pass pre-formatted remittance
    # strings.
    if "/KORE/" not in remit and "KORE-" not in remit and "KOREID" not in remit:
        raise ValueError("KoreID missing in Field 70")


def assert_ack_in_field72(v: str) -> None:
    if "ACK/REQUEST ACKNOWLEDGMENT" not in v:
        raise ValueError("ACK request missing in Field 72")


def validate_beneficiary_account_is_numeric(acc: str) -> None:
    if not re.fullmatch(r"[0-9\-]+", acc):
        raise ValueError("Beneficiary account must be numeric or numeric with dashes")


def classify_domestic_vs_international(country_code: str) -> str:
    return "domestic" if country_code.upper() == "ZA" else "international"


def assert_format_continuity(mode: str) -> None:
    if mode not in ("swift", "iso"):
        raise ValueError("format must be swift or iso")


REQUIRED_SIGNERS = [
    "BW Maiden Governor",
    "Kore Society Sovereign DAO Cooperative",
    "General Benjii",
    "Notary Public",
]


def enforce_signers(requested: List[str] | None = None) -> List[str]:
    override_enabled = (
        os.getenv("SIGNATURE_OVERRIDE_ENABLED", "false").lower() == "true"
    )
    allowed = os.getenv("SIGNATURE_OVERRIDE_ALLOWED", "bryan,benjii").lower().split(",")
    if override_enabled and "bryan" in allowed and "benjii" in allowed:
        return ["Bryan", "General Benjii"]
    return REQUIRED_SIGNERS
