import os
import sys
import json
import datetime
from pathlib import Path


def save_json(path: Path, data: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def main():
    trn = os.getenv("TRN", "DB-28091513")
    tracking = os.getenv("TRACKING_ID", "D1872087387637")
    uetr = os.getenv("UETR", "AUTO")
    koreid = os.getenv("KOREID", "AUTO")
    target_vault = os.getenv("TARGET_VAULT_ID", "korevaulteastus2")
    amount = os.getenv("NET_SETTLED_AMOUNT", "AUTO")
    currency = os.getenv("CURRENCY", "AUTO")
    anchor_commit_id = os.getenv("ANCHOR_COMMIT_ID", "PENDING")

    receipts = {
        "trn": trn,
        "uetr": uetr,
        "koreid": koreid,
        "tracking": tracking,
        "timestamp_utc": datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
        "lick": {"mirroring_terminated": True, "pairing_broken": True},
        "reanchor": {
            "target_vault_id": target_vault,
            "amount": amount,
            "currency": currency,
            "anchor_commit_id": anchor_commit_id,
        },
        "sentinel_ops": {
            "bindings": {"koreid": koreid, "uetr": uetr},
            "hummingbird": {"levels": ["deep"], "artifacts": []},
        },
    }

    out_dir = Path(__file__).resolve().parent.parent / "deliverables"
    out_json = (
        out_dir
        / f"{trn}_operation_receipts_{datetime.datetime.utcnow().strftime('%Y%m%dT%H%M%SZ')}.json"
    )
    save_json(out_json, receipts)
    print(
        json.dumps(
            {
                "receipts_json": str(out_json),
                "anchor_commit_id": anchor_commit_id,
                "tracking": tracking,
            }
        )
    )


if __name__ == "__main__":
    main()
