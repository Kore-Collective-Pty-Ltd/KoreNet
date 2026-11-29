"""Connector specifications published to the KoreNet Connector Hub.

Each ``*_connector_specs`` factory returns the ``ConnectorSpec`` entries a
provider advertises. Specs carry secret *references* only — never credential
material — and declare dependencies so the hub can order activation and
publish an accurate dependency graph.
"""

from __future__ import annotations

from .models import AuthType, Capability, ConnectorSpec, Ownership, SecurityScope


def akopay_connector_specs() -> tuple[ConnectorSpec, ConnectorSpec]:
    """AkoPay rail specs: KoreNet outbound payouts plus the USETTL settlement leg.

    The settlement connector depends on the outbound connector because every
    USETTL settlement leg is executed as an AkoPay payout.
    """
    outbound = ConnectorSpec(
        key="akopay.korenet-outbound",
        version="1.0.0",
        kind="payment_rail",
        auth_type=AuthType.API_KEY,
        endpoint="https://api.akopay.io/v1",
        capabilities=(
            Capability(
                name="payments.outbound",
                operations=("initiate", "status", "cancel"),
                description="Submit and track KoreNet outbound payouts on the AkoPay rail.",
            ),
            Capability(
                name="receipts.slips",
                operations=("capture",),
                description="Capture provider confirmation artifacts for payouts.",
            ),
            Capability(
                name="statements.retrieval",
                operations=("fetch",),
                description="Fetch provider statements (gated by AKOPAY_STATEMENTS_ENABLED).",
            ),
        ),
        security=SecurityScope(
            secret_refs=("env:AKOPAY_API_KEY", "env:AKOPAY_HMAC_KEY"),
        ),
        ownership=Ownership(team="payments", contact="payments@korenet.cloud"),
        metadata={"provider": "akopay", "bic": "AKOPUS33XXX"},
    )
    usettl = ConnectorSpec(
        key="akopay.usettl-settlement",
        version="1.0.0",
        kind="settlement",
        auth_type=AuthType.API_KEY,
        endpoint="https://api.akopay.io/v1",
        capabilities=(
            Capability(
                name="settlement.usettl",
                operations=("execute", "status"),
                description="USETTL settlement leg executed over the AkoPay outbound rail.",
            ),
        ),
        security=SecurityScope(
            secret_refs=("env:AKOPAY_API_KEY", "env:AKOPAY_WEBHOOK_SECRET"),
        ),
        ownership=Ownership(team="settlement", contact="settlement@korenet.cloud"),
        dependencies=("akopay.korenet-outbound",),
        metadata={"provider": "akopay", "consortium": "USETTL"},
    )
    return outbound, usettl
