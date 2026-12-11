"""Builtin connector specifications for the KoreNet Connector Hub.

These are *catalogue* entries only — the hub routes no traffic and holds no
credentials. They advertise the AkoPay payment-provider connectors so the
mesh can discover capabilities, dependencies, and event contracts.

Two connectors are declared:

- ``akopay.korenet-outbound`` — the KoreNet -> AkoPay leg: payout
  submission, status polling, beneficiary validation, and inbound callback
  ingestion for payments KoreNet originates.
- ``akopay.usettl-settlement`` — the USettle Node Desk -> AkoPay leg:
  settlement payout submission for USETTL desk crossings. Depends on the
  outbound connector because every USettle-originated payout still
  terminates at the same AkoPay API credential and callback surface.
"""

from __future__ import annotations

from typing import Iterable

from .models import (
    AuthType,
    Capability,
    ConnectorSpec,
    Direction,
    EventContract,
    Ownership,
    SecurityScope,
)
from .registry import ConnectorHub

AKOPAY_OUTBOUND_KEY = "akopay.korenet-outbound"
AKOPAY_USETTL_KEY = "akopay.usettl-settlement"

AKOPAY_API_SECRET_REF = "keyvault:AKOPAY-API-KEY"
AKOPAY_WEBHOOK_SECRET_REF = "keyvault:AKOPAY-WEBHOOK-SECRET"


def akopay_connector_specs() -> tuple[ConnectorSpec, ConnectorSpec]:
    """Return the canonical AkoPay connector specifications."""
    outbound = ConnectorSpec(
        key=AKOPAY_OUTBOUND_KEY,
        version="1.0.0",
        kind="payment-provider",
        auth_type=AuthType.API_KEY,
        endpoint="https://api.akopay.io/v1",
        capabilities=(
            Capability(
                name="payout",
                version="1.0.0",
                operations=("create", "status", "list", "cancel"),
                description="Submit and track payouts to the AkoPay rail",
            ),
            Capability(
                name="beneficiary",
                version="1.0.0",
                operations=("validate",),
                description="Validate beneficiary destinations on AkoPay",
            ),
            Capability(
                name="callback",
                version="1.0.0",
                operations=("ingest", "verify"),
                description="Verify and ingest AkoPay webhook callbacks",
            ),
            Capability(
                name="balance",
                version="1.0.0",
                operations=("read",),
                description="Read AkoPay account balance",
            ),
        ),
        event_contracts=(
            EventContract(
                topic="akopay.payment.submitted",
                direction=Direction.OUTBOUND,
                schema_ref="korenet.payment.PayoutSubmitted/v1",
            ),
            EventContract(
                topic="akopay.payment.status",
                direction=Direction.INBOUND,
                schema_ref="korenet.payment.PayoutStatus/v1",
            ),
            EventContract(
                topic="akopay.callback.received",
                direction=Direction.INBOUND,
                schema_ref="korenet.payment.AkoPayCallback/v1",
            ),
        ),
        security=SecurityScope(
            scopes=frozenset({"payments:write", "payments:read", "callbacks:verify"}),
            secret_refs=(AKOPAY_API_SECRET_REF, AKOPAY_WEBHOOK_SECRET_REF),
        ),
        ownership=Ownership(team="payments", tier="standard"),
        metadata={
            "provider": "akopay",
            "sourceSystems": ["korenet"],
            "env": {
                "baseUrl": "AKOPAY_BASE_URL",
                "apiKey": "AKOPAY_API_KEY",
                "apiKeyEnv": "AKOPAY_API_KEY_ENV",
                "authStyle": "AKOPAY_AUTH_STYLE",
                "webhookSecret": "AKOPAY_WEBHOOK_SECRET",
            },
        },
    )

    usettl = ConnectorSpec(
        key=AKOPAY_USETTL_KEY,
        version="1.0.0",
        kind="settlement-rail",
        auth_type=AuthType.API_KEY,
        endpoint="https://api.akopay.io/v1",
        capabilities=(
            Capability(
                name="settlement",
                version="1.0.0",
                operations=("submit", "status"),
                description="Submit USETTL desk-crossing settlements via AkoPay",
            ),
            Capability(
                name="crossing",
                version="1.0.0",
                operations=("validate-members",),
                description="Validate USETTL member standing before payout",
            ),
        ),
        event_contracts=(
            EventContract(
                topic="usettl.crossing.settled",
                direction=Direction.OUTBOUND,
                schema_ref="usettl.crossing.Settled/v1",
            ),
            EventContract(
                topic="akopay.payment.status",
                direction=Direction.INBOUND,
                schema_ref="korenet.payment.PayoutStatus/v1",
            ),
        ),
        security=SecurityScope(
            scopes=frozenset({"settlements:write", "settlements:read"}),
            secret_refs=(AKOPAY_API_SECRET_REF,),
        ),
        ownership=Ownership(team="node-desk", tier="standard"),
        dependencies=(AKOPAY_OUTBOUND_KEY,),
        metadata={
            "provider": "akopay",
            "sourceSystems": ["usettl", "node-desk"],
            "memberGate": "both crossing counterparties must be USETTL members in good standing",
        },
    )
    return outbound, usettl


def register_akopay_connectors(hub: ConnectorHub) -> Iterable[str]:
    """Register the AkoPay connector specs on a hub; returns registered keys."""
    keys = []
    for spec in akopay_connector_specs():
        hub.register(spec)
        keys.append(spec.key)
    return keys


__all__ = [
    "AKOPAY_OUTBOUND_KEY",
    "AKOPAY_USETTL_KEY",
    "akopay_connector_specs",
    "register_akopay_connectors",
]
