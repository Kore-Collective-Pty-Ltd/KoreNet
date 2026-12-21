import uuid
import hashlib
from datetime import datetime, timezone
from typing import Dict


def settlement_tx_id() -> str:
    return f"KESF-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:8].upper()}"


def compliance_certificate() -> str:
    return f"CC-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"


def release_id() -> str:
    return datetime.now(timezone.utc).strftime("REL-%Y%m%d%H%M%S")


def pid_codes() -> Dict[str, str]:
    return {
        "primary": f"PID-{uuid.uuid4().hex[:8].upper()}",
        "secondary": f"PID-{uuid.uuid4().hex[:8].upper()}",
    }


def verification_hash(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()
