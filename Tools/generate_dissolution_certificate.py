import os
import sys
import json
import datetime
from datetime import timezone
from pathlib import Path

TEMPLATE_PATH = (
    Path(__file__).resolve().parent.parent
    / "documents"
    / "vault-dissolution-certificate-template.md"
)


def load_template():
    with open(TEMPLATE_PATH, "r", encoding="utf-8") as f:
        return f.read()


def write_file(path: Path, content: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(content)


def main():
    trn = os.getenv("TRN", "DB-28091513")
    tracking = os.getenv("TRACKING_ID", "D1872087387637")
    uetr = os.getenv("UETR", "AUTO")
    koreid = os.getenv("KOREID", "AUTO")
    source_vault = os.getenv("SOURCE_VAULT_ID", "AUTO")
    target_vault = os.getenv("TARGET_VAULT_ID", "korevaulteastus2")
    amount = os.getenv("DISSOLUTION_AMOUNT", "AUTO")
    currency = os.getenv("CURRENCY", "AUTO")
    issuer = os.getenv("ISSUER", "Sentinel Ops")
    prepared_by = os.getenv("PREPARED_BY", "BW Maiden")
    prepared_stage = "Prepared for Signature & Execution"
    issue_date = datetime.datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%SZ")
    anchor_commit_id = os.getenv("ANCHOR_COMMIT_ID", "PENDING")
    escrows = os.getenv("ESCROWS", "Investec, Bank of China").split(",")
    paired_accounts = (
        os.getenv("PAIRED_ACCOUNTS").split(",")
        if os.getenv("PAIRED_ACCOUNTS")
        else []
    )
    certificate_no = os.getenv(
        "CERT_NO", f"{trn}-{int(datetime.datetime.now(timezone.utc).timestamp())}"
    )

    t = load_template()
    filled = (
        t.replace("{{CERTIFICATE_NO}}", certificate_no)
        .replace("{{ISSUE_DATE}}", issue_date)
        .replace("{{TRN}}", trn)
        .replace("{{UETR}}", uetr)
        .replace("{{KOREID}}", koreid)
        .replace("{{SOURCE_VAULT_ID}}", source_vault)
        .replace("{{TARGET_VAULT_ID}}", target_vault)
        .replace("{{AMOUNT}}", amount)
        .replace("{{CURRENCY}}", currency)
        .replace("{{ANCHOR_COMMIT_ID}}", anchor_commit_id)
        .replace("{{TRACKING_TAG}}", tracking)
        .replace("{{ISSUER}}", issuer)
        .replace("{{PREPARED_BY}}", prepared_by)
        .replace("{{PREPARED_STAGE}}", prepared_stage)
        .replace("{{ESCROWS}}", ", ".join([e.strip() for e in escrows if e.strip()]))
        .replace(
            "{{PAIRED_ACCOUNTS}}",
            ", ".join([p.strip() for p in paired_accounts if p.strip()]),
        )
    )

    out_dir = Path(__file__).resolve().parent.parent / "deliverables"
    md_path = (
        out_dir
        / f"{trn}_LICK_Dissolution_Certificate_{datetime.datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.md"
    )
    write_file(md_path, filled)

    meta = {
        "certificate_no": certificate_no,
        "issue_date": issue_date,
        "trn": trn,
        "uetr": uetr,
        "koreid": koreid,
        "source_vault_id": source_vault,
        "target_vault_id": target_vault,
        "amount": amount,
        "currency": currency,
        "anchor_commit_id": anchor_commit_id,
        "tracking": tracking,
        "escrows": [e.strip() for e in escrows if e.strip()],
        "paired_accounts": [p.strip() for p in paired_accounts if p.strip()],
        "issuer": issuer,
        "prepared_by": prepared_by,
        "prepared_stage": prepared_stage,
        "outputs": {"markdown": str(md_path)},
    }
    json_path = (
        out_dir
        / f"{trn}_LICK_Dissolution_Certificate_{datetime.datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')}.json"
    )
    write_file(json_path, json.dumps(meta, indent=2))
    print(
        json.dumps(
            {
                "markdown": str(md_path),
                "json": str(json_path),
                "certificate_no": certificate_no,
                "anchor_commit_id": anchor_commit_id,
                "tracking": tracking,
            }
        )
    )


if __name__ == "__main__":
    main()
