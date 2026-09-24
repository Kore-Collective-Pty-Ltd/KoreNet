"""4ONE7 phase-2 dispatch router (FNB/Standard Bank H2H, or KoreSwiftNet)."""

from __future__ import annotations

from typing import Any, Dict, Optional


def dispatch_live_payment(
    env: Dict[str, str],
    *,
    runbook_id: str,
    hmac_key: bytes,
    correlation_id: Optional[str] = None,
    require_ready: bool = True,
) -> Dict[str, Any]:
    channel = (env.get("FOURONE7_DISPATCH_CHANNEL") or "FNB_H2H").strip().upper()

    if channel in ("IBAN_AMD", "IBANAMD", "IBAN-AMD"):
        from korenet_infrastructure.sovereign.fourone7_iban_amd_dispatch import (  # noqa: WPS433
            transmit_iban_amd,
        )

        return transmit_iban_amd(
            env,
            runbook_id=runbook_id,
            hmac_key=hmac_key,
            correlation_id=correlation_id,
            require_ready=require_ready,
        )

    if channel in ("FNB_H2H", "FNB", "FNB-API"):
        from korenet_infrastructure.sovereign.fourone7_fnb_h2h_dispatch import (  # noqa: WPS433
            transmit_fnb_h2h,
        )

        return transmit_fnb_h2h(
            env,
            runbook_id=runbook_id,
            hmac_key=hmac_key,
            correlation_id=correlation_id,
            require_ready=require_ready,
        )

    if channel in (
        "STANDARD_BANK_H2H",
        "STANDBANK_H2H",
        "STANDARD_BANK",
        "STANDBANK",
        "SB_H2H",
        "SB",
    ):
        from korenet_infrastructure.sovereign.fourone7_standard_bank_h2h_dispatch import (  # noqa: WPS433
            transmit_standard_bank_h2h,
        )

        return transmit_standard_bank_h2h(
            env,
            runbook_id=runbook_id,
            hmac_key=hmac_key,
            correlation_id=correlation_id,
            require_ready=require_ready,
        )

    from korenet_infrastructure.sovereign.fourone7_live_swift_dispatch import (  # noqa: WPS433
        transmit_live_swift,
    )

    return transmit_live_swift(
        env,
        runbook_id=runbook_id,
        hmac_key=hmac_key,
        correlation_id=correlation_id,
        require_ready=require_ready,
    )
