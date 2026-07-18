import datetime
from datetime import timezone
import json
import os
import sys
from pathlib import Path


def save_json(path: Path, data: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)


def main():
    trn = os.environ["TRN"]
    tracking = os.environ["TRACKING_ID"]
    uetr = os.environ["UETR"]
    koreid = os.environ["KOREID"]
    target_vault = os.environ["TARGET_VAULT_ID"]
    amount = os.environ["NET_SETTLED_AMOUNT"]
    currency = os.environ["CURRENCY"]
    anchor_commit_id = os.environ.get("ANCHOR_COMMIT_ID", "PENDING")

    receipts = {
        "trn": trn,
        "uetr": uetr,
        "koreid": koreid,
        "tracking": tracking,
        "timestamp_utc": datetime.datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "lick": {
            "mirroring_terminated": True,
            "pairing_broken": True,
        },
        "reanchor": {
            "target_vault_id": target_vault,
            "amount": amount,
            "currency": currency,
            "anchor_commit_id": anchor_commit_id,
        },
        "sentinel_ops": {
            "bindings": {"koreid": koreid, "uetr": uetr},
            "hummingbird": {
                "levels": ["deep"],
                "artifacts": [],
            },
        },
    }

    out_dir = Path(__file__).resolve().parent.parent / "deliverables"
    out_json = (
        out_dir
        / f"{trn}_operation_receipts_{datetime.datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.json"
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
