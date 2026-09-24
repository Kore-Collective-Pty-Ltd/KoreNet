#!/usr/bin/env python3
"""Link the 25B USD Goldman Sachs T-Bill to its J.P. Morgan backing vault.

Idempotent. Builds a validated backing link via
``korenet_infrastructure.custody.instrument_backing``, embeds a ``backing``
block into the T-Bill certificate (all existing fields, including ISIN/CUSIP
and the Santander custodian, are preserved), and writes the persisted backing
registry.

Custody is unchanged (certificate custodian stays Banco Santander). Only the
funds-backing linkage to the J.P. Morgan vault is added.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parent.parent
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from korenet_infrastructure.custody import instrument_backing as B  # noqa: E402

CERT_PATH = _REPO_ROOT / (
    "kore_collective_all_instruments_20260424_234518/treasuries/"
    "goldman_sachs_tbill_25b/"
    "goldman_sachs_tbill_25b_usd_certificate_20260424_234518.json"
)


def main() -> int:
    cert = json.loads(CERT_PATH.read_text(encoding="utf-8"))

    link = B.link_instrument_to_vault(
        instrument_id=cert["tbill_id"],
        instrument_name=cert["instrument_name"],
        isin=cert["isin"],
        principal=float(cert["principal"]),
        currency=cert["currency"],
        custodian=cert["custodian"],  # unchanged: Banco Santander, S.A.
        backing_bank="JPMorgan Chase Bank, N.A.",
        backing_bank_swift="CHASUS33",
        backing_vault_id="CHASUS33_CORRIDOR",
        backing_account_id="SOV-CHASUS33-595097828",
        backing_account_number="595097828",
        backing_currency="USD",
        backing_amount=25_000_000_000.0,
        backing_vault_total=250_000_000_000.0,
    )

    # Embed the backing block; preserve every existing certificate field.
    cert["backing"] = link.to_certificate_block()
    # Flat convenience pointers (do not touch isin/cusip/custodian).
    cert["backing_vault_id"] = link.backing_vault_id
    cert["backing_account_id"] = link.backing_account_id
    cert["backing_bank"] = link.backing_bank

    CERT_PATH.write_text(
        json.dumps(cert, indent=2, ensure_ascii=False), encoding="utf-8"
    )

    registry_path = _REPO_ROOT / B.DEFAULT_REGISTRY_PATH
    B.upsert_link(link, registry_path)

    print("=== 25B T-Bill -> J.P. Morgan backing linked ===")
    print(f"  instrument:   {link.instrument_id} ({link.instrument_name})")
    print(f"  isin:         {link.isin} (unchanged)")
    print(f"  custodian:    {link.custodian} (unchanged)")
    print(f"  principal:    {link.principal:,.0f} {link.currency}")
    print(f"  backing bank: {link.backing_bank} ({link.backing_bank_swift})")
    print(f"  backing vault:{link.backing_vault_id} / {link.backing_account_id}")
    print(f"  backing amt:  {link.backing_amount:,.0f} {link.backing_currency} "
          f"(vault total {link.backing_vault_total:,.0f})")
    print(f"  coverage:     {link.coverage_ratio:.4f} -> {link.coverage_status}")
    print(f"  link hash:    {link.link_hash}")
    print(f"  registry:     {registry_path.relative_to(_REPO_ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
