import json
import os
from datetime import datetime, timezone

VAULTS = [
    {
        "file": "westpac_institutional_vault.json",
        "bank_name": "WESTPAC BANKING CORPORATION",
        "bank_address": "FLOOR 1 WESTPAC PLACE, 275 KENT STREET, SYDNEY NSW 2000 AUSTRALIA",
        "swift": "WPACAU2SXXX",
        "account_name": "PERPETUAL CORPORATE TRUST LIMITED ACF CATAPULT ASSET TRUST",
        "account_number": "032016710783",
    },
    {
        "file": "minsheng_institutional_vault.json",
        "bank_name": "CHINA MINSHENG BANKING CORP., LTD. SUZHOU BRANCH",
        "bank_address": "CMBC TOWER, HARMONY TIMES SQUARE, HUACHI STREET, SUZHOU INDUSTRIAL PARK SUZHOU, CHINA",
        "swift": "MSBCCNBJ026",
        "account_name": "GONGGU CAPITAL INTERNATIONAL ASSET MANAGEMENT CO., LTD.",
        "account_number": "N/A",
    },
    {
        "file": "bankofchina_institutional_vault.json",
        "bank_name": "BANK OF CHINA, KUNSHAN BRANCH",
        "bank_address": "NO. 306 QIANJIN MID-ROAD, KUNSHAN CITY, JIANGSU PROVINCE, CHINA",
        "swift": "BKCHCNBJ95B",
        "account_name": "GONGGU INVESTMENT CO., LTD.",
        "account_number": "4767 7651 4071 / 4598 7650 8082 / 5469 7651 7284",
    },
    {
        "file": "bangkok_institutional_vault.json",
        "bank_name": "BANGKOK BANK PUBLIC COMPANY LIMITED",
        "bank_address": "333 SILOM ROAD, BANGRUK, BANGKOK, THAILAND 10500",
        "swift": "BKKBTHBK",
        "account_name": "SAWANG PATTANA INTER GROUP CO., LTD.",
        "account_number": "1019302031",
    },
    {
        "file": "kasikorn_institutional_vault.json",
        "bank_name": "KASIKORNBANK PUBLIC COMPANY LIMITED",
        "bank_address": "1 SOI RAT BURANA 27/1, RAT BURANA ROAD, RAT BURANA DISTRICT, BANGKOK, THAILAND 10140",
        "swift": "KASITHBKXXX",
        "account_name": "SAWANG PATTANA INTER GROUP CO., LTD.",
        "account_number": "7459210886",
    },
]

VAULT_DIR = os.path.join(os.path.dirname(__file__), "institutional_vaults")

with open(os.path.join(VAULT_DIR, "vault_certificate_template.md"), "r") as f:
    cert_template = f.read()
with open(os.path.join(VAULT_DIR, "surety_bond_template.md"), "r") as f:
    bond_template = f.read()


def render(template, ctx):
    for k, v in ctx.items():
        template = template.replace(f"{{{k}}}", str(v))
    return template


def main():
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    for v in VAULTS:
        ctx = v.copy()
        ctx["date"] = today
        cert = render(cert_template, ctx)
        bond = render(bond_template, ctx)
        cert_path = os.path.join(
            VAULT_DIR, v["file"].replace(".json", "_certificate.md")
        )
        bond_path = os.path.join(
            VAULT_DIR, v["file"].replace(".json", "_surety_bond.md")
        )
        with open(cert_path, "w") as f:
            f.write(cert)
        with open(bond_path, "w") as f:
            f.write(bond)
        print(f"Generated: {cert_path}\nGenerated: {bond_path}")


if __name__ == "__main__":
    main()
