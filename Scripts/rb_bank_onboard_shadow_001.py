#!/usr/bin/env python3
"""Shared governed, shadow-only bank onboarding / activation handler.

Serves the spec-driven onboarding family:
  RB-ONBOARD-SDSBSZMB-001   (Swazi Bank, SDSBSZMB)
  RB-ACTIVATE-SBSWSZMB-001  (SBS Bank Eswatini, SBSWSZMB - populate pre-existing EMPTY namespace)
  RB-ONBOARD-SBICSZMX-001   (Standard Bank Eswatini, SBICSZMX)
  RB-ONBOARD-REVOGB21-001   (Revolut Ltd, REVOGB21)
  RB-ONBOARD-BBVAESMM-001   (Banco Bilbao Vizcaya Argentaria, S.A., BBVAESMM)

Steps (all real, none stubbed):
  1. validate parameters: digest-pinned immutable images, Service Bus FQDN,
     DNS zone resource id, CSI secret bindings, execution intent
  2. acquire AKS user kubeconfig via workload identity (never admin creds)
  3. namespace: create (ONBOARD) or verify exists AND empty (ACTIVATE)
  4. verify required secrets exist (CSI-hydrated; never reads values)
  5. apply the two declared shadow workloads (server-side dry-run first),
     rollout status, EndpointSlice ready addresses, health
  6. publish A record for <slug>.edge.korenet.cloud via Azure DNS ARM API
     (transactional: read -> PUT -> verify; rolled back on failure)
  7. insert railsync.bank_agent_node rows through the rails-provisioning
     service HTTP endpoint ONLY (directSqlForbidden); production_enabled=false
  8. emit evidence event; on any failure after mutation, exact rollback
     (manifest delete, DNS record delete, newly-created namespace delete)

Fail-closed:
  - KORENET_* env contract required; confirmation phrase verified by executor
  - dry-run default: execute=true required for any mutation
  - productionEnabledFlipForbidden: no code path sets production_enabled=true
  - bank-side endpoint_host/credentials stay NULL until supplied by the bank
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import time
from base64 import b64decode
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

import yaml

AZURE_MANAGEMENT_SCOPE = "https://management.azure.com/.default"
AZURE_MANAGEMENT_ENDPOINT = "https://management.azure.com"
AKS_API_VERSION = "2024-10-01"
AZURE_DNS_API_VERSION = "2018-05-01"
DEFAULT_SUBSCRIPTION_ID = "5ebb02ce-71f3-409b-91d3-e33bd7352b03"
DEFAULT_RESOURCE_GROUP = "rg-korenet-banks-southafricanorth"
DEFAULT_CLUSTER_NAME = "aks-korenet-banks-southafricanorth"

# runbookId -> bank descriptor. Every onboarding spec in this family declares
# the same workload pair: bank-agent-node deployment + edge-gateway deployment.
BANKS: dict[str, dict[str, Any]] = {
    "RB-ONBOARD-SDSBSZMB-001": {
        "slug": "sdsbszmb", "bic": "SDSBSZMB", "bankCode": "SDS_SZ",
        "agentBankKey": "SDS",
        "edgeNodeId": "sdsbszmb-swazi-bank-agent-node",
        "pairingManifest": "config/usettl/pairing-manifests/sdsbszmb-swazi-bank.json",
        "legalName": "Eswatini Development and Savings Bank (Swazi Bank)",
        "namespace": "bank-sdsbszmb", "createNamespace": True,
        "gatewayHost": "sdsbszmb.edge.korenet.cloud",
        "requestedAction": "ONBOARD_SDSBSZMB_SHADOW",
        "sbSubscription": "sdsbszmb-ledger-sync",
        "tlsSecret": "swazi-bank-edge-tls",
        "clientCaSecret": "swazi-bank-client-ca",
        "nodeIds": [
            "edge.sdsbszmb.production.southafricanorth",
            "bankface.sdsbszmb.production.southafricanorth",
            "korenet.bank-rail.sdsbszmb.production.southafricanorth",
        ],
    },
    "RB-ACTIVATE-SBSWSZMB-001": {
        "slug": "sbswszmb", "bic": "SBSWSZMB", "bankCode": "SBS_SZ",
        "agentBankKey": "SBS",
        "edgeNodeId": "sbs-eswatini-agent-node",
        "pairingManifest": "config/usettl/pairing-manifests/sbs-eswatini.json",
        "legalName": "SBS Bank Eswatini (formerly Swaziland Building Society)",
        "namespace": "bank-sbswszmb", "createNamespace": False,
        "gatewayHost": "sbs.edge.korenet.cloud",
        "requestedAction": "ACTIVATE_SBSWSZMB_SHADOW",
        "sbSubscription": "sbswszmb-ledger-sync",
        "tlsSecret": "sbs-eswatini-edge-tls",
        "clientCaSecret": "sbs-eswatini-client-ca",
        "nodeIds": [
            "edge.sbswszmb.production.southafricanorth",
            "bankface.sbswszmb.production.southafricanorth",
            "korenet.bank-rail.sbswszmb.production.southafricanorth",
        ],
    },
    "RB-ONBOARD-SBICSZMX-001": {
        "slug": "sbicszmx", "bic": "SBICSZMX", "bankCode": "STANDARD_BANK_SZ",
        "agentBankKey": "SBES",
        "edgeNodeId": "standard-bank-eswatini-agent-node",
        "pairingManifest": "config/usettl/pairing-manifests/standard-bank-eswatini.json",
        "legalName": "Standard Bank Eswatini",
        "namespace": "bank-sbicszmx", "createNamespace": True,
        "gatewayHost": "sbicszmx.edge.korenet.cloud",
        "requestedAction": "ONBOARD_SBICSZMX_SHADOW",
        "sbSubscription": "sbicszmx-ledger-sync",
        "tlsSecret": "sbicszmx-client-cert",
        "clientCaSecret": "sbicszmx-client-cert",
        "nodeIds": [
            "edge.sbicszmx.production.southafricanorth",
            "bankface.sbicszmx.production.southafricanorth",
            "korenet.bank-rail.sbicszmx.production.southafricanorth",
        ],
    },
    "RB-ONBOARD-IBKLINBB-001": {
        "slug": "ibklinbb",
        "bic": "IBKLINBB",
        "bankCode": "IDBI",
        "agentBankKey": "IDBI",
        "edgeNodeId": "agent-idbi",
        "pairingManifest": "config/usettl/pairing-manifests/idbi.json",
        "legalName": "IDBI Bank Limited",
        "namespace": "bank-ibklinbb",
        "createNamespace": True,
        "gatewayHost": "ibklinbb.edge.korenet.cloud",
        "requestedAction": "ONBOARD_IBKLINBB_SHADOW",
        "sbSubscription": "idbi-ledger-sync",
        "tlsSecret": "ibklinbb-client-cert",
        "clientCaSecret": "ibklinbb-client-cert",
        "nodeIds": [
            "edge.ibklinbb.production.southafricanorth",
            "bankface.ibklinbb.production.southafricanorth",
            "korenet.bank-rail.ibklinbb.production.southafricanorth",
        ],
    },
    "RB-ONBOARD-RBISINBB-001": {
        "slug": "rbisinbb",
        "bic": "RBISINBB",
        "bankCode": "RBI",
        "agentBankKey": "RBI",
        "edgeNodeId": "reserve-bank-india-agent-node",
        "pairingManifest": "config/usettl/pairing-manifests/reserve-bank-india.json",
        "legalName": "Reserve Bank of India",
        "namespace": "bank-rbisinbb",
        "createNamespace": True,
        "gatewayHost": "rbisinbb.edge.korenet.cloud",
        "requestedAction": "ONBOARD_RBISINBB_SHADOW",
        "sbSubscription": "reserve-bank-india-ledger-sync",
        "tlsSecret": "rbisinbb-client-cert",
        "clientCaSecret": "rbisinbb-client-cert",
        "nodeIds": [
            "edge.rbisinbb.production.southafricanorth",
            "bankface.rbisinbb.production.southafricanorth",
            "korenet.bank-rail.rbisinbb.production.southafricanorth",
        ],
    },
    "RB-ONBOARD-BBLBBDDH-001": {
        "slug": "bblbbddh",
        "bic": "BBLBBDDH",
        "bankCode": "BB",
        "agentBankKey": "BB",
        "edgeNodeId": "agent-bangladesh-bank",
        "pairingManifest": "config/usettl/pairing-manifests/bangladesh-bank.json",
        "legalName": "Bangladesh Bank",
        "namespace": "bank-bblbbddh",
        "createNamespace": True,
        "gatewayHost": "bblbbddh.edge.korenet.cloud",
        "requestedAction": "ONBOARD_BBLBBDDH_SHADOW",
        "sbSubscription": "bangladesh-bank-ledger-sync",
        "tlsSecret": "bblbbddh-client-cert",
        "clientCaSecret": "bblbbddh-client-cert",
        "nodeIds": [
            "edge.bblbbddh.production.southafricanorth",
            "bankface.bblbbddh.production.southafricanorth",
            "korenet.bank-rail.bblbbddh.production.southafricanorth",
        ],
    },
    "RB-ONBOARD-SBPPPKKA-001": {
        "slug": "sbpppkka",
        "bic": "SBPPPKKA",
        "bankCode": "SBP",
        "agentBankKey": "SBP",
        "edgeNodeId": "agent-state-bank-pakistan",
        "pairingManifest": None,
        "legalName": "State Bank of Pakistan",
        "namespace": "bank-sbpppkka",
        "createNamespace": True,
        "gatewayHost": "sbpppkka.edge.korenet.cloud",
        "requestedAction": "ONBOARD_SBPPPKKA_SHADOW",
        "sbSubscription": "state-bank-pakistan-ledger-sync",
        "tlsSecret": "sbpppkka-client-cert",
        "clientCaSecret": "sbpppkka-client-cert",
        "nodeIds": [
            "edge.sbpppkka.production.southafricanorth",
            "bankface.sbpppkka.production.southafricanorth",
            "korenet.bank-rail.sbpppkka.production.southafricanorth",
        ],
    },
    "RB-ONBOARD-REVOGB21-001": {
        "slug": "revogb21", "bic": "REVOGB21", "bankCode": "REVO",
        "agentBankKey": "REVO",
        "legalName": "Revolut Ltd",
        "namespace": "bank-revogb21", "createNamespace": True,
        "gatewayHost": "revogb21.edge.korenet.cloud",
        "requestedAction": "ONBOARD_REVOGB21_SHADOW",
        "sbSubscription": "revogb21-ledger-sync",
        "nodeIds": [
            "edge.revogb21.production.southafricanorth",
            "bankface.revogb21.production.southafricanorth",
            "korenet.bank-rail.revogb21.production.southafricanorth",
        ],
    },
    "RB-ONBOARD-BBVAESMM-001": {
        "slug": "bbvaesmm", "bic": "BBVAESMM", "bankCode": "BBV",
        "legalName": "Banco Bilbao Vizcaya Argentaria, S.A.",
        # westeurope completion runbook - served by rb_onboard_bbvaesmm_001.py,
        # never by this southafricanorth handler (bank dict kept here so the
        # shared provisioning/validation helpers resolve runbookId correctly).
        "externalHandler": True,
        "namespace": "bank-bbvaesmm", "createNamespace": True,
        "gatewayHost": "bbvaesmm.edge.korenet.cloud",
        "requestedAction": "ONBOARD_BBVAESMM_SHADOW",
        "sbSubscription": "bbvaesmm-ledger-sync",
        "nodeIds": [
            "edge.bbvaesmm.production.westeurope",
            "bankface.bbvaesmm.production.westeurope",
            "korenet.bank-rail.bbvaesmm.production.westeurope",
        ],
    },

    "RB-ONBOARD-SBICUGKX-001": {
        "slug": "sbicugkx", "bic": "SBICUGKX", "bankCode": "STANBIC_UG",
        "agentBankKey": "SBUG",
        "edgeNodeId": "agent-stanbic-uganda",
        "pairingManifest": "config/usettl/pairing-manifests/stanbic-uganda.json",
        "legalName": "Stanbic Bank Uganda Limited",
        "namespace": "bank-sbicugkx", "createNamespace": True,
        "gatewayHost": "sbicugkx.edge.korenet.cloud",
        "requestedAction": "ONBOARD_SBICUGKX_SHADOW",
        "sbSubscription": "stanbic-uganda-ledger-sync",
        "tlsSecret": "sbicugkx-client-cert",
        "clientCaSecret": "sbicugkx-client-cert",
        "nodeIds": [
            "edge.sbicugkx.production.southafricanorth",
            "bankface.sbicugkx.production.southafricanorth",
            "korenet.bank-rail.sbicugkx.production.southafricanorth",
        ],
    },
    "RB-ONBOARD-BARCUGKX-001": {
        "slug": "barcugkx", "bic": "BARCUGKX", "bankCode": "ABSA_UG",
        "agentBankKey": "AUG",
        "edgeNodeId": "agent-absa-uganda",
        "pairingManifest": "config/usettl/pairing-manifests/absa-uganda.json",
        "legalName": "Absa Bank Uganda Limited",
        "namespace": "bank-barcugkx", "createNamespace": True,
        "gatewayHost": "barcugkx.edge.korenet.cloud",
        "requestedAction": "ONBOARD_BARCUGKX_SHADOW",
        "sbSubscription": "absa-uganda-ledger-sync",
        "tlsSecret": "barcugkx-client-cert",
        "clientCaSecret": "barcugkx-client-cert",
        "nodeIds": [
            "edge.barcugkx.production.southafricanorth",
            "bankface.barcugkx.production.southafricanorth",
            "korenet.bank-rail.barcugkx.production.southafricanorth",
        ],
    },
    "RB-ONBOARD-UGBAUGKA-001": {
        "slug": "ugbaugka", "bic": "UGBAUGKA", "bankCode": "BOU",
        "agentBankKey": "BOU",
        "edgeNodeId": "agent-bank-of-uganda",
        "pairingManifest": "config/usettl/pairing-manifests/bank-of-uganda.json",
        "legalName": "Bank of Uganda",
        "namespace": "bank-ugbaugka", "createNamespace": True,
        "gatewayHost": "ugbaugka.edge.korenet.cloud",
        "requestedAction": "ONBOARD_UGBAUGKA_SHADOW",
        "sbSubscription": "bank-of-uganda-ledger-sync",
        "tlsSecret": "ugbaugka-client-cert",
        "clientCaSecret": "ugbaugka-client-cert",
        "nodeIds": [
            "edge.ugbaugka.production.southafricanorth",
            "bankface.ugbaugka.production.southafricanorth",
            "korenet.bank-rail.ugbaugka.production.southafricanorth",
        ],
    },
    "RB-ONBOARD-CITIUGKA-001": {
        "slug": "citiugka", "bic": "CITIUGKA", "bankCode": "CITI_UG",
        "agentBankKey": "CUG",
        "edgeNodeId": "citibank-uganda-agent-node",
        "pairingManifest": "config/usettl/pairing-manifests/citibank-uganda.json",
        "legalName": "Citibank Uganda Limited",
        "namespace": "bank-citiugka", "createNamespace": True,
        "gatewayHost": "citiugka.edge.korenet.cloud",
        "requestedAction": "ONBOARD_CITIUGKA_SHADOW",
        "sbSubscription": "citibank-uganda-ledger-sync",
        "tlsSecret": "citiugka-client-cert",
        "clientCaSecret": "citiugka-client-cert",
        "nodeIds": [
            "edge.citiugka.production.southafricanorth",
            "bankface.citiugka.production.southafricanorth",
            "korenet.bank-rail.citiugka.production.southafricanorth",
        ],
    },
    "RB-ONBOARD-DFCUUGKA-001": {
        "slug": "dfcuugka", "bic": "DFCUUGKA", "bankCode": "DFCU_UG",
        "agentBankKey": "DFC",
        "edgeNodeId": "dfcu-uganda-agent-node",
        "pairingManifest": "config/usettl/pairing-manifests/dfcu-uganda.json",
        "legalName": "dfcu Bank Limited",
        "namespace": "bank-dfcuugka", "createNamespace": True,
        "gatewayHost": "dfcuugka.edge.korenet.cloud",
        "requestedAction": "ONBOARD_DFCUUGKA_SHADOW",
        "sbSubscription": "dfcu-uganda-ledger-sync",
        "tlsSecret": "dfcuugka-client-cert",
        "clientCaSecret": "dfcuugka-client-cert",
        "nodeIds": [
            "edge.dfcuugka.production.southafricanorth",
            "bankface.dfcuugka.production.southafricanorth",
            "korenet.bank-rail.dfcuugka.production.southafricanorth",
        ],
    },
    "RB-ONBOARD-EQBLUGKA-001": {
        "slug": "eqblugka", "bic": "EQBLUGKA", "bankCode": "EQUITY_UG",
        "agentBankKey": "EQB",
        "edgeNodeId": "equity-uganda-agent-node",
        "pairingManifest": "config/usettl/pairing-manifests/equity-uganda.json",
        "legalName": "Equity Bank Uganda Limited",
        "namespace": "bank-eqblugka", "createNamespace": True,
        "gatewayHost": "eqblugka.edge.korenet.cloud",
        "requestedAction": "ONBOARD_EQBLUGKA_SHADOW",
        "sbSubscription": "equity-uganda-ledger-sync",
        "tlsSecret": "eqblugka-client-cert",
        "clientCaSecret": "eqblugka-client-cert",
        "nodeIds": [
            "edge.eqblugka.production.southafricanorth",
            "bankface.eqblugka.production.southafricanorth",
            "korenet.bank-rail.eqblugka.production.southafricanorth",
        ],
    },
    "RB-ONBOARD-BAGHGHAC-001": {
        "slug": "baghghac", "bic": "BAGHGHAC", "bankCode": "BOG",
        "agentBankKey": "BOG",
        "edgeNodeId": "bank-of-ghana-agent-node",
        "pairingManifest": "config/usettl/pairing-manifests/bank-of-ghana.json",
        "legalName": "Bank of Ghana",
        "namespace": "bank-baghghac", "createNamespace": True,
        "gatewayHost": "baghghac.edge.korenet.cloud",
        "requestedAction": "ONBOARD_BAGHGHAC_SHADOW",
        "sbSubscription": "bank-of-ghana-ledger-sync",
        "tlsSecret": "baghghac-client-cert",
        "clientCaSecret": "baghghac-client-cert",
        "nodeIds": [
            "edge.baghghac.production.southafricanorth",
            "bankface.baghghac.production.southafricanorth",
            "korenet.bank-rail.baghghac.production.southafricanorth",
        ],
    },
    "RB-ONBOARD-CBKEKENX-001": {
        "slug": "cbkekenx", "bic": "CBKEKENX", "bankCode": "CBK",
        "agentBankKey": "CBK",
        "edgeNodeId": "central-bank-kenya-agent-node",
        "pairingManifest": "config/usettl/pairing-manifests/central-bank-kenya.json",
        "legalName": "Central Bank of Kenya",
        "namespace": "bank-cbkekenx", "createNamespace": True,
        "gatewayHost": "cbkekenx.edge.korenet.cloud",
        "requestedAction": "ONBOARD_CBKEKENX_SHADOW",
        "sbSubscription": "central-bank-kenya-ledger-sync",
        "tlsSecret": "cbkekenx-client-cert",
        "clientCaSecret": "cbkekenx-client-cert",
        "nodeIds": [
            "edge.cbkekenx.production.southafricanorth",
            "bankface.cbkekenx.production.southafricanorth",
            "korenet.bank-rail.cbkekenx.production.southafricanorth",
        ],
    },
    "RB-ONBOARD-CBNINGLA-001": {
        "slug": "cbningla", "bic": "CBNINGLA", "bankCode": "CBN",
        "agentBankKey": "CBN",
        "edgeNodeId": "central-bank-nigeria-agent-node",
        "pairingManifest": "config/usettl/pairing-manifests/central-bank-nigeria.json",
        "legalName": "Central Bank of Nigeria",
        "namespace": "bank-cbningla", "createNamespace": True,
        "gatewayHost": "cbningla.edge.korenet.cloud",
        "requestedAction": "ONBOARD_CBNINGLA_SHADOW",
        "sbSubscription": "central-bank-nigeria-ledger-sync",
        "tlsSecret": "cbningla-client-cert",
        "clientCaSecret": "cbningla-client-cert",
        "nodeIds": [
            "edge.cbningla.production.southafricanorth",
            "bankface.cbningla.production.southafricanorth",
            "korenet.bank-rail.cbningla.production.southafricanorth",
        ],
    },
    "RB-ONBOARD-CBETETAA-001": {
        "slug": "cbetetaa", "bic": "CBETETAA", "bankCode": "CBE_ET",
        "agentBankKey": "CBE",
        "edgeNodeId": "cbe-ethiopia-agent-node",
        "pairingManifest": "config/usettl/pairing-manifests/cbe-ethiopia.json",
        "legalName": "Commercial Bank of Ethiopia",
        "namespace": "bank-cbetetaa", "createNamespace": True,
        "gatewayHost": "cbetetaa.edge.korenet.cloud",
        "requestedAction": "ONBOARD_CBETETAA_SHADOW",
        "sbSubscription": "cbe-ethiopia-ledger-sync",
        "tlsSecret": "cbetetaa-client-cert",
        "clientCaSecret": "cbetetaa-client-cert",
        "nodeIds": [
            "edge.cbetetaa.production.southafricanorth",
            "bankface.cbetetaa.production.southafricanorth",
            "korenet.bank-rail.cbetetaa.production.southafricanorth",
        ],
    },
}

BANK_AGENT_IMAGE_RE = re.compile(
    r"^korenetsacr\.azurecr\.io/bank-agent-node@sha256:[a-f0-9]{64}$"
)
EDGE_GATEWAY_IMAGE_RE = re.compile(
    r"^korenetsacr\.azurecr\.io/korenet-edge-gateway@sha256:[a-f0-9]{64}$"
)
SERVICE_BUS_RE = re.compile(r"^[a-z0-9-]+\.servicebus\.windows\.net$")
DNS_ZONE_ID_RE = re.compile(
    r"^/subscriptions/[0-9a-fA-F-]{36}/resourceGroups/[^/]+/"
    r"providers/Microsoft\.Network/dnsZones/korenet\.cloud$",
    re.I,
)
RAILS_PROVISIONING_URL_RE = re.compile(
    r"^(https://[a-z0-9.-]+(:[0-9]{2,5})?|"
    r"http://rails-provisioning\.korenet\.svc(:8080)?)(/[a-zA-Z0-9/_-]*)?$"
)


class ValidationError(ValueError):
    pass


def emit(runbook_id: str, status: str, correlation_id: str, reason: str, **extra: object) -> None:
    print(
        json.dumps(
            {
                "eventType": "bank.onboarding.shadow.rollout",
                "timestampUtc": datetime.now(timezone.utc).isoformat(),
                "runbookId": runbook_id,
                "correlationId": correlation_id,
                "causationId": correlation_id,
                "status": status,
                "reason": reason,
                "movesMoney": False,
                "shadowModeOnly": True,
                **extra,
            },
            sort_keys=True,
        ),
        flush=True,
    )


def run(args: list[str], *, input_text: str | None = None, timeout: int = 600,
        env: dict[str, str] | None = None) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        args, input=input_text, capture_output=True, text=True,
        timeout=timeout, check=False, env=env,
    )



def kubectl_arguments(kubeconfig: Path, *args: str) -> list[str]:
    return ["kubectl", "--kubeconfig", str(kubeconfig), *args]


def _aks_user_credential_url() -> str:
    subscription_id = os.environ.get("SA_BANK_AKS_SUBSCRIPTION_ID", DEFAULT_SUBSCRIPTION_ID)
    resource_group = os.environ.get("SA_BANK_AKS_RESOURCE_GROUP", DEFAULT_RESOURCE_GROUP)
    cluster_name = os.environ.get("SA_BANK_AKS_CLUSTER_NAME", DEFAULT_CLUSTER_NAME)
    for name, value in (
        ("SA_BANK_AKS_SUBSCRIPTION_ID", subscription_id),
        ("SA_BANK_AKS_RESOURCE_GROUP", resource_group),
        ("SA_BANK_AKS_CLUSTER_NAME", cluster_name),
    ):
        if not value or not re.fullmatch(r"[A-Za-z0-9._()-]+", value):
            raise RuntimeError(f"{name} contains invalid characters")
    return (
        f"{AZURE_MANAGEMENT_ENDPOINT}/subscriptions/{subscription_id}"
        f"/resourceGroups/{resource_group}"
        "/providers/Microsoft.ContainerService/managedClusters/"
        f"{cluster_name}/listClusterUserCredential?api-version={AKS_API_VERSION}"
    )


def validate_user_kubeconfig(kubeconfig: Path) -> None:
    try:
        document = yaml.safe_load(kubeconfig.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as exc:
        raise RuntimeError("AKS returned an unreadable kubeconfig") from exc
    if not isinstance(document, dict):
        raise RuntimeError("AKS returned an invalid kubeconfig document")
    users = document.get("users")
    if not isinstance(users, list) or not users:
        raise RuntimeError("AKS user kubeconfig contains no users")
    for entry in users:
        user = entry.get("user", {}) if isinstance(entry, dict) else {}
        if not isinstance(user, dict):
            raise RuntimeError("AKS user kubeconfig contains an invalid user")
        forbidden = {"client-certificate-data", "client-key-data", "token"} & set(user)
        if forbidden:
            raise RuntimeError("AKS user kubeconfig contains embedded privileged credentials")
        exec_config = user.get("exec")
        if not isinstance(exec_config, dict) or exec_config.get("command") != "kubelogin":
            raise RuntimeError("AKS user kubeconfig is not configured for kubelogin authentication")


def acquire_aks_user_kubeconfig(destination: Path) -> Path:
    try:
        from azure.identity import DefaultAzureCredential
    except ImportError as exc:
        raise RuntimeError("azure-identity is required for AKS Workload Identity") from exc

    credential = DefaultAzureCredential(exclude_interactive_browser_credential=True)
    try:
        token = credential.get_token(AZURE_MANAGEMENT_SCOPE).token
        request = Request(
            _aks_user_credential_url(), data=b"{}",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
            method="POST",
        )
        with urlopen(request, timeout=30) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except (HTTPError, URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise RuntimeError("AKS user credential acquisition failed") from exc
    finally:
        credential.close()

    kubeconfigs = payload.get("kubeconfigs") if isinstance(payload, dict) else None
    if not isinstance(kubeconfigs, list) or len(kubeconfigs) != 1:
        raise RuntimeError("AKS returned an unexpected user credential response")
    encoded = kubeconfigs[0].get("value")
    if not isinstance(encoded, str) or not encoded:
        raise RuntimeError("AKS user credential response contains no kubeconfig")
    try:
        destination.write_bytes(b64decode(encoded, validate=True))
    except (OSError, ValueError) as exc:
        raise RuntimeError("AKS returned an invalid encoded kubeconfig") from exc

    conversion = run(
        ["kubelogin", "convert-kubeconfig", "--login", "workloadidentity",
         "--kubeconfig", str(destination)],
        timeout=30,
    )
    if conversion.returncode != 0:
        raise RuntimeError(f"kubelogin conversion failed: {conversion.stderr[-1000:]}")
    destination.chmod(0o600)
    validate_user_kubeconfig(destination)
    return destination


def get_azure_management_token() -> str:
    try:
        from azure.identity import DefaultAzureCredential
    except ImportError as exc:
        raise RuntimeError("azure-identity is required for Azure DNS publication") from exc
    credential = DefaultAzureCredential(exclude_interactive_browser_credential=True)
    try:
        return credential.get_token(AZURE_MANAGEMENT_SCOPE).token
    finally:
        credential.close()


def validate_parameters(runbook_id: str, bank: dict[str, Any],
                        parameters: dict[str, Any]) -> dict[str, Any]:
    image = parameters.get("image")
    edge_image = parameters.get("edgeGatewayImage")
    if not isinstance(image, str) or not BANK_AGENT_IMAGE_RE.fullmatch(image):
        raise ValidationError(
            "image must be korenetsacr.azurecr.io/bank-agent-node@sha256:<64-hex> (immutable digest)"
        )
    if not isinstance(edge_image, str) or not EDGE_GATEWAY_IMAGE_RE.fullmatch(edge_image):
        raise ValidationError(
            "edgeGatewayImage must be korenetsacr.azurecr.io/korenet-edge-gateway@sha256:<64-hex>"
        )
    sb_fqdn = parameters.get("serviceBusNamespaceFqdn")
    if not isinstance(sb_fqdn, str) or not SERVICE_BUS_RE.fullmatch(sb_fqdn):
        raise ValidationError("serviceBusNamespaceFqdn must be <ns>.servicebus.windows.net")
    dns_zone = parameters.get("dnsZoneResourceId")
    if not isinstance(dns_zone, str) or not DNS_ZONE_ID_RE.fullmatch(dns_zone):
        raise ValidationError("dnsZoneResourceId must be an ARM korenet.cloud dnsZones resource id")
    bindings = parameters.get("bindings")
    if not isinstance(bindings, dict) or not bindings:
        raise ValidationError("bindings must name the CSI secret names/keys to verify")
    required_bindings = (
        "agent", "apiToken", "clientCa", "signing", "sql", "tls",
    )
    missing = [name for name in required_bindings if name not in bindings]
    if missing:
        raise ValidationError(
            "bindings missing required secret declarations: " + ", ".join(missing)
        )
    intent = parameters.get("executionIntentObject")
    if not isinstance(intent, dict):
        raise ValidationError("executionIntentObject is required")
    if intent.get("requestedAction") != bank["requestedAction"]:
        raise ValidationError(
            f"executionIntentObject.requestedAction must be {bank['requestedAction']}"
        )
    for flag in ("movesMoney", "financialExecution", "enablesPaymentRails", "linksVaults"):
        if intent.get(flag) is not False:
            raise ValidationError(f"executionIntentObject.{flag} must be false")
    provisioning_endpoint = parameters.get("railsProvisioningEndpoint")
    if not isinstance(provisioning_endpoint, str) or not RAILS_PROVISIONING_URL_RE.fullmatch(
        provisioning_endpoint
    ):
        raise ValidationError(
            "railsProvisioningEndpoint must be an https URL for the rails-provisioning service"
        )
    return {
        "image": image, "edgeGatewayImage": edge_image,
        "serviceBusNamespaceFqdn": sb_fqdn, "dnsZoneResourceId": dns_zone,
        "bindings": bindings, "railsProvisioningEndpoint": provisioning_endpoint,
        "execute": parameters.get("execute") is True,
    }


def _secret_env(name: str, secret_name: str, key: str,
                optional: bool = False) -> dict[str, Any]:
    ref: dict[str, Any] = {"name": secret_name, "key": key}
    if optional:
        ref["optional"] = True
    return {"name": name, "valueFrom": {"secretKeyRef": ref}}


def _binding_secret(bindings: dict[str, Any], logical_name: str,
                    fallback: str | None = None) -> str:
    binding = bindings.get(logical_name)
    if isinstance(binding, dict) and isinstance(binding.get("secret"), str):
        return binding["secret"]
    if isinstance(binding, str):
        return binding
    if fallback:
        return fallback
    raise ValidationError(
        f"bindings.{logical_name} must name the Kubernetes Secret for this workload"
    )


def _binding_key(bindings: dict[str, Any], logical_name: str,
                 fallback: str) -> str:
    binding = bindings.get(logical_name)
    if isinstance(binding, dict):
        keys = binding.get("keys")
        if isinstance(keys, list) and keys:
            return str(keys[0])
    return fallback


def onboarding_manifests(bank: dict[str, Any], resolved: dict[str, Any],
                         parameters: dict[str, Any]) -> list[dict[str, Any]]:
    """Render the two declared shadow workloads without the umbrella chart.

    The shared runbook contract predates the full edge-observer chart and
    declares exactly one bank-agent node plus one mTLS gateway. Rendering those
    manifests here keeps the runbook scoped to its approved resources and
    prevents the full chart from creating undeclared bank-server/edge-observer
    workloads.
    """
    ns = bank["namespace"]
    slug = bank["slug"]
    bic = bank["bic"]
    bindings = resolved["bindings"]
    agent_secret = _binding_secret(bindings, "agent", "edge-gateway-secrets")
    sql_secret = _binding_secret(bindings, "sql", "korenet-sql-connection")
    rtn_secret = _binding_secret(bindings, "rtn", "bank-ledger-sync-secrets")
    tls_secret = _binding_secret(bindings, "tls", bank.get("tlsSecret"))
    client_ca_secret = _binding_secret(
        bindings, "clientCa", bank.get("clientCaSecret")
    )
    workload_identity = parameters.get("workloadIdentityClientId")
    if workload_identity is not None and (
        not isinstance(workload_identity, str)
        or not re.fullmatch(
            r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[1-5][0-9a-fA-F]{3}-"
            r"[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}",
            workload_identity,
        )
    ):
        raise ValidationError("workloadIdentityClientId must be a GUID")

    agent_name = f"bank-{slug}"
    gateway_name = f"edge-{slug}"
    service_account = agent_name
    agent_labels = {
        "app": "bank-agent-node",
        "bank": slug,
        "region": "southafricanorth",
        "korenet.io/bank-bic": bic,
        "korenet.io/canonical": "true",
    }
    gateway_labels = {
        "app": "edge-gateway",
        "bank": slug,
        "region": "southafricanorth",
        "korenet.io/bank-bic": bic,
        "korenet.io/component": "mtls-gateway",
        "korenet.io/canonical": "true",
    }
    agent_pod_labels = dict(agent_labels)
    gateway_pod_labels = dict(gateway_labels)
    if workload_identity:
        agent_pod_labels["azure.workload.identity/use"] = "true"
        gateway_pod_labels["azure.workload.identity/use"] = "true"

    sa_annotations = {}
    if workload_identity:
        sa_annotations["azure.workload.identity/client-id"] = workload_identity
    service_account_doc: dict[str, Any] = {
        "apiVersion": "v1",
        "kind": "ServiceAccount",
        "metadata": {
            "name": service_account,
            "namespace": ns,
            "labels": agent_labels,
        },
        "automountServiceAccountToken": False,
    }
    if sa_annotations:
        service_account_doc["metadata"]["annotations"] = sa_annotations

    agent_env = [
        {"name": "KORENET_EDGE_NODE_ID", "value": f"agent-{slug}"},
        {"name": "KORENET_EDGE_REGION", "value": "southafricanorth"},
        {"name": "KORENET_BANK_SLUG", "value": slug},
        {"name": "KORENET_BANK_KEY", "value": bank.get("agentBankKey", bank["bankCode"].split("_")[0])},
        {"name": "KORENET_BANK_BIC", "value": bic},
        {"name": "KORENET_BANK_NAME", "value": bank["legalName"]},
        {"name": "ICI_WEBHOOK_URL", "value": "http://inward-confirmation-ingestor.default.svc.cluster.local"},
        {"name": "UNIVERSAL_SETTLEMENT_URL", "value": "http://universal-settlement.korenet.svc.cluster.local:8080"},
        {"name": "BANK_SERVICE_BUS_TOPIC", "value": "rail-events"},
        {"name": "BANK_SERVICE_BUS_SUBSCRIPTION", "value": bank["sbSubscription"]},
        {"name": "SERVICE_BUS_NAMESPACE_FQDN", "value": resolved["serviceBusNamespaceFqdn"]},
        _secret_env("ICI_WEBHOOK_SECRET", agent_secret, "iciWebhookSecret"),
        _secret_env("RTN_CALLBACK_TOKEN", rtn_secret, "rtnCallbackToken", optional=True),
        _secret_env("EDGE_INSTRUCTION_BUS_URL", agent_secret, "serviceBusConnection"),
        {"name": "KORE_DB_PROVIDER", "value": "sqlserver"},
        {"name": "FABRIC_DB_PROVIDER", "value": "sqlserver"},
        _secret_env(
            "CONNECTIONSTRINGS__FABRICSQLDB",
            sql_secret,
            "ConnectionStrings__FabricSqlDb",
        ),
        _secret_env(
            "KORENET_SQL_CONNECTION_STRING",
            sql_secret,
            "KORENET_SQL_CONNECTION_STRING",
        ),
    ]
    agent_deployment = {
        "apiVersion": "apps/v1",
        "kind": "Deployment",
        "metadata": {
            "name": agent_name,
            "namespace": ns,
            "labels": agent_labels,
            "annotations": {
                "korenet.io/approved-replicas": "1",
                "korenet.io/scale-down-requires": "authenticated-human-instruction",
            },
        },
        "spec": {
            "replicas": 1,
            "selector": {"matchLabels": agent_labels},
            "strategy": {"type": "RollingUpdate", "rollingUpdate": {"maxUnavailable": 0, "maxSurge": 1}},
            "template": {
                "metadata": {
                    "labels": agent_pod_labels,
                    "annotations": {"prometheus.io/scrape": "true", "prometheus.io/port": "8080"},
                },
                "spec": {
                    "serviceAccountName": service_account,
                    "automountServiceAccountToken": False,
                    "securityContext": {
                        "runAsNonRoot": True,
                        "runAsUser": 1000,
                        "fsGroup": 1000,
                        "seccompProfile": {"type": "RuntimeDefault"},
                    },
                    "containers": [{
                        "name": "bank-agent-node",
                        "image": resolved["image"],
                        "imagePullPolicy": "IfNotPresent",
                        "env": agent_env,
                        "ports": [{"name": "http", "containerPort": 8080, "protocol": "TCP"}],
                        "securityContext": {
                            "allowPrivilegeEscalation": False,
                            "readOnlyRootFilesystem": True,
                            "capabilities": {"drop": ["ALL"]},
                        },
                        "livenessProbe": {
                            "httpGet": {"path": "/health", "port": "http"},
                            "initialDelaySeconds": 5,
                            "periodSeconds": 30,
                            "timeoutSeconds": 5,
                            "failureThreshold": 5,
                        },
                        "readinessProbe": {
                            "httpGet": {"path": "/readyz", "port": "http"},
                            "initialDelaySeconds": 5,
                            "periodSeconds": 10,
                            "timeoutSeconds": 5,
                        },
                        "resources": {
                            "requests": {"cpu": "50m", "memory": "96Mi"},
                            "limits": {"cpu": "300m", "memory": "256Mi"},
                        },
                        "volumeMounts": [{"name": "tmp", "mountPath": "/tmp"}],
                    }],
                    "volumes": [{"name": "tmp", "emptyDir": {}}],
                },
            },
        },
    }
    agent_service = {
        "apiVersion": "v1",
        "kind": "Service",
        "metadata": {"name": agent_name, "namespace": ns, "labels": agent_labels},
        "spec": {
            "type": "ClusterIP",
            "selector": agent_labels,
            "ports": [{"name": "http", "port": 8080, "targetPort": "http", "protocol": "TCP"}],
        },
    }

    bank_key = bank.get("agentBankKey", bank["bankCode"].split("_")[0])
    pairing_config: dict[str, Any] | None = None
    pairing_path = bank.get("pairingManifest")
    if pairing_path:
        manifest_file = Path(__file__).resolve().parents[1] / pairing_path
        try:
            pairing_manifest = json.loads(manifest_file.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise ValidationError(f"pairing manifest is unreadable: {pairing_path}") from exc
        if pairing_manifest.get("edgeNodeId") != bank.get("edgeNodeId"):
            raise ValidationError("pairing manifest edgeNodeId does not match the bank descriptor")
        pairing_config = {
            "apiVersion": "v1",
            "kind": "ConfigMap",
            "metadata": {
                "name": f"{gateway_name}-pairing",
                "namespace": ns,
                "labels": gateway_labels,
            },
            "data": {"pairing.json": json.dumps(pairing_manifest, separators=(",", ":"))},
        }

    gateway_env = [
        {"name": "PYTHONDONTWRITEBYTECODE", "value": "1"},
        {"name": "KORENET_EDGE_NODE_ID", "value": bank.get("edgeNodeId", f"edge-{slug}-southafricanorth")},
        {"name": "KORENET_EDGE_REGION", "value": "southafricanorth"},
        {"name": "KORENET_EDGE_UPSTREAM", "value": "https://api.korenet.cloud"},
        {"name": "KORENET_BANK_SLUG", "value": slug},
        {"name": "KORENET_BANK_KEY", "value": bank_key},
        {"name": "KORENET_BANK_BIC", "value": bic},
        {"name": "KORENET_BANK_NAME", "value": bank["legalName"]},
        {"name": "ICI_WEBHOOK_URL", "value": "http://inward-confirmation-ingestor.default.svc.cluster.local"},
        _secret_env("ICI_WEBHOOK_SECRET", agent_secret, "iciWebhookSecret"),
        {"name": f"{bank_key}_COLLECTION_ENABLED", "value": "false"},
    ]
    if pairing_config is not None:
        gateway_env.append({"name": "KORENET_PAIRING_MANIFEST", "value": "/etc/korenet/pairing/pairing.json"})

    nginx_conf = f"""pid /tmp/nginx.pid;
error_log /dev/stderr notice;
worker_processes 1;

events {{
  worker_connections 1024;
}}

http {{
  access_log /dev/stdout combined;
  client_body_temp_path /tmp/client_temp;
  proxy_temp_path /tmp/proxy_temp;
  fastcgi_temp_path /tmp/fastcgi_temp;
  uwsgi_temp_path /tmp/uwsgi_temp;
  scgi_temp_path /tmp/scgi_temp;

  server {{
    listen 8081;
    location = /healthz {{
      access_log off;
      return 200 "healthy\\n";
    }}
    location / {{
      return 404;
    }}
  }}

  server {{
    listen 8443 ssl;
    server_name {bank["gatewayHost"]};

    ssl_certificate /etc/korenet/tls/tls.crt;
    ssl_certificate_key /etc/korenet/tls/tls.key;
    ssl_client_certificate /etc/korenet/client-ca/ca.crt;
    ssl_verify_client on;
    ssl_verify_depth 2;
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_session_tickets off;

    add_header Strict-Transport-Security "max-age=31536000" always;
    add_header X-Content-Type-Options "nosniff" always;

    location / {{
      resolver 10.0.0.10 valid=5s ipv6=off;
      set $korenet_upstream http://{agent_name}:8080;
      proxy_pass $korenet_upstream;
      proxy_http_version 1.1;
      proxy_buffering off;
      proxy_read_timeout 3600s;
      proxy_set_header Host $host;
      proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
      proxy_set_header X-Forwarded-Proto https;
      proxy_set_header X-Client-Certificate $ssl_client_escaped_cert;
    }}
  }}
}}
"""
    gateway_config = {
        "apiVersion": "v1",
        "kind": "ConfigMap",
        "metadata": {
            "name": f"{gateway_name}-nginx",
            "namespace": ns,
            "labels": gateway_labels,
        },
        "data": {"nginx.conf": nginx_conf},
    }

    gateway_volumes = [
        {"name": "tmp", "emptyDir": {"sizeLimit": "128Mi"}},
        {"name": "config", "configMap": {"name": f"{gateway_name}-nginx"}},
        {"name": "tls", "secret": {"secretName": tls_secret, "items": [
            {"key": "tls.crt", "path": "tls.crt"},
            {"key": "tls.key", "path": "tls.key"},
        ]}},
        {"name": "client-ca", "secret": {"secretName": client_ca_secret, "items": [
            {"key": "ca.crt", "path": "ca.crt"},
        ]}},
    ]
    gateway_mounts = [
        {"name": "tmp", "mountPath": "/tmp"},
        {"name": "config", "mountPath": "/etc/nginx/nginx.conf",
         "subPath": "nginx.conf", "readOnly": True},
        {"name": "tls", "mountPath": "/etc/korenet/tls", "readOnly": True},
        {"name": "client-ca", "mountPath": "/etc/korenet/client-ca", "readOnly": True},
    ]
    if pairing_config is not None:
        gateway_volumes.append({
            "name": "pairing",
            "configMap": {"name": f"{gateway_name}-pairing"},
        })
        gateway_mounts.append({
            "name": "pairing",
            "mountPath": "/etc/korenet/pairing",
            "readOnly": True,
        })

    gateway_deployment = {
        "apiVersion": "apps/v1",
        "kind": "Deployment",
        "metadata": {
            "name": gateway_name,
            "namespace": ns,
            "labels": gateway_labels,
            "annotations": {
                "korenet.io/approved-replicas": "1",
                "korenet.io/scale-down-requires": "authenticated-human-instruction",
            },
        },
        "spec": {
            "replicas": 1,
            "selector": {"matchLabels": gateway_labels},
            "strategy": {"type": "RollingUpdate", "rollingUpdate": {"maxUnavailable": 0, "maxSurge": 1}},
            "template": {
                "metadata": {"labels": gateway_pod_labels},
                "spec": {
                    "serviceAccountName": service_account,
                    "automountServiceAccountToken": False,
                    "securityContext": {
                        "runAsNonRoot": True,
                        "runAsUser": 10001,
                        "runAsGroup": 10001,
                        "fsGroup": 10001,
                        "seccompProfile": {"type": "RuntimeDefault"},
                    },
                    "containers": [{
                        "name": "edge-gateway",
                        "image": resolved["edgeGatewayImage"],
                        "imagePullPolicy": "IfNotPresent",
                        "env": gateway_env,
                        "securityContext": {
                            "allowPrivilegeEscalation": False,
                            "readOnlyRootFilesystem": True,
                            "capabilities": {"drop": ["ALL"]},
                        },
                        "ports": [{"name": "https", "containerPort": 8443, "protocol": "TCP"}],
                        "livenessProbe": {
                            "tcpSocket": {"port": "https"},
                            "initialDelaySeconds": 10,
                            "periodSeconds": 30,
                            "timeoutSeconds": 5,
                            "failureThreshold": 5,
                        },
                        "readinessProbe": {
                            "tcpSocket": {"port": "https"},
                            "initialDelaySeconds": 5,
                            "periodSeconds": 10,
                            "timeoutSeconds": 5,
                        },
                        "resources": {
                            "requests": {"cpu": "50m", "memory": "64Mi"},
                            "limits": {"cpu": "500m", "memory": "256Mi"},
                        },
                        "volumeMounts": gateway_mounts,
                    }],
                    "volumes": gateway_volumes,
                },
            },
        },
    }
    gateway_service = {
        "apiVersion": "v1",
        "kind": "Service",
        "metadata": {
            "name": gateway_name,
            "namespace": ns,
            "labels": gateway_labels,
            "annotations": {"service.beta.kubernetes.io/azure-load-balancer-internal": "false"},
        },
        "spec": {
            "type": "LoadBalancer",
            "externalTrafficPolicy": "Local",
            "selector": gateway_labels,
            "ports": [{"name": "https", "port": 443, "targetPort": "https", "protocol": "TCP"}],
        },
    }
    manifests = [
        service_account_doc,
        agent_deployment,
        agent_service,
    ]
    if pairing_config is not None:
        manifests.append(pairing_config)
    manifests.extend([gateway_config, gateway_deployment, gateway_service])
    return manifests


def kubectl_apply(kubeconfig: Path, manifest: Path,
                  dry_run: str | None = None) -> subprocess.CompletedProcess[str]:
    args = ["apply", "-f", str(manifest)]
    if dry_run:
        args.append(f"--dry-run={dry_run}")
    return run(kubectl_arguments(kubeconfig, *args), timeout=300)


def kubectl_json(kubeconfig: Path, *args: str) -> Any:
    result = run(kubectl_arguments(kubeconfig, *args, "-o", "json"), timeout=120)
    if result.returncode != 0:
        raise RuntimeError(f"kubectl {' '.join(args)} failed: {result.stderr[-800:]}")
    return json.loads(result.stdout)


def ensure_namespace(kubeconfig: Path, bank: dict[str, Any], execute: bool) -> None:
    ns = bank["namespace"]
    existing = run(kubectl_arguments(kubeconfig, "get", "namespace", ns), timeout=60)
    if bank["createNamespace"]:
        if existing.returncode != 0:
            if not execute:
                return
            create = run(kubectl_arguments(
                kubeconfig, "create", "namespace", ns,
                "--dry-run=server", "-o", "name"), timeout=60)
            if create.returncode != 0:
                raise RuntimeError(f"namespace server dry-run failed: {create.stderr[-500:]}")
            apply = run(kubectl_arguments(kubeconfig, "create", "namespace", ns), timeout=60)
            if apply.returncode != 0:
                raise RuntimeError(f"namespace create failed: {apply.stderr[-500:]}")
        return
    # ACTIVATE path: namespace must pre-exist and be empty.
    if existing.returncode != 0:
        raise RuntimeError(f"namespace {ns} does not exist; ACTIVATE requires the pre-created edge namespace")
    all_resources = kubectl_json(
        kubeconfig, "get", "deployments,services,pods", "-n", ns
    )
    items = [i for i in all_resources.get("items", [])
             if not (i.get("metadata", {}).get("name", "").startswith("kube"))]
    if items:
        names = [i.get("metadata", {}).get("name", "?") for i in items]
        raise RuntimeError(
            f"namespace {ns} is not empty ({names}); refusing to clobber existing workloads"
        )


def verify_secret_prerequisites(kubeconfig: Path, namespace: str,
                              bindings: dict[str, Any]) -> list[dict[str, object]]:
    evidence: list[dict[str, object]] = []
    for logical_name, spec in bindings.items():
        secret_name = spec.get("secret") if isinstance(spec, dict) else spec
        if not isinstance(secret_name, str) or not secret_name:
            raise ValidationError(f"bindings.{logical_name} must name a Secret")
        keys = spec.get("keys", []) if isinstance(spec, dict) else []
        doc = kubectl_json(kubeconfig, "get", "secret", secret_name, "-n", namespace)
        data = doc.get("data") or {}
        missing = [k for k in keys if k not in data]
        if missing:
            raise RuntimeError(f"secret {secret_name} missing keys {missing}")
        evidence.append({"secret": secret_name, "keysPresent": keys})
    return evidence


def verify_rollout(kubeconfig: Path, namespace: str, deployment: str) -> dict[str, object]:
    status = run(kubectl_arguments(
        kubeconfig, "rollout", "status", f"deployment/{deployment}",
        "-n", namespace, "--timeout=600s"), timeout=660)
    if status.returncode != 0:
        raise RuntimeError(f"rollout {deployment} failed: {status.stdout[-500:]} {status.stderr[-500:]}")
    slices = kubectl_json(
        kubeconfig, "get", "endpointslice", "-n", namespace,
        "-l", f"kubernetes.io/service-name={deployment}"
    )
    ready = [
        ep.get("addresses")
        for s in slices.get("items", [])
        for ep in s.get("endpoints", [])
        if (ep.get("conditions") or {}).get("ready")
    ]
    addresses = [a for group in ready for a in (group or [])]
    if not addresses:
        raise RuntimeError(f"service {deployment} has no ready EndpointSlice addresses")

    deployment_doc = kubectl_json(
        kubeconfig, "get", "deployment", deployment, "-n", namespace
    )
    match_labels = deployment_doc.get("spec", {}).get("selector", {}).get("matchLabels", {})
    selector = ",".join(f"{key}={value}" for key, value in sorted(match_labels.items()))
    pods = kubectl_json(kubeconfig, "get", "pods", "-n", namespace, "-l", selector)
    pod_items = pods.get("items", [])
    restarts = sum(
        int(container.get("restartCount") or 0)
        for pod in pod_items
        for container in pod.get("status", {}).get("containerStatuses", [])
    )
    if restarts:
        raise RuntimeError(f"deployment {deployment} pods have {restarts} container restarts")
    return {
        "deployment": deployment,
        "readyAddresses": addresses,
        "pods": len(pod_items),
        "containerRestarts": restarts,
    }


def verify_bank_agent_health(kubeconfig: Path, namespace: str, service: str) -> dict[str, object]:
    evidence: dict[str, object] = {"service": service}
    for path in ("health", "readyz"):
        result = run(kubectl_arguments(
            kubeconfig,
            "get",
            "--raw",
            f"/api/v1/namespaces/{namespace}/services/http:{service}:8080/proxy/{path}",
        ), timeout=30)
        if result.returncode != 0:
            raise RuntimeError(
                f"{namespace}/{service} {path} proxy failed: {result.stderr[-800:]}"
            )
        try:
            payload = json.loads(result.stdout)
        except json.JSONDecodeError as exc:
            raise RuntimeError(f"{namespace}/{service} {path} did not return JSON") from exc
        status = payload.get("status")
        if path == "health" and status != "ok":
            raise RuntimeError(f"{namespace}/{service} health status is {status!r}")
        if path == "readyz" and status not in ("ready", "degraded"):
            raise RuntimeError(f"{namespace}/{service} readiness status is {status!r}")
        evidence[path] = {
            "status": status,
            "degraded": payload.get("degraded"),
            "unmetRequirements": payload.get("unmetRequirements"),
        }
    return evidence


def dns_record_url(dns_zone_resource_id: str, host: str) -> str:
    host_label = host.removesuffix(".korenet.cloud")
    return (
        f"{AZURE_MANAGEMENT_ENDPOINT}{dns_zone_resource_id}/A/{host_label}"
        f"?api-version={AZURE_DNS_API_VERSION}"
    )


def read_dns_a_record(token: str, dns_zone_resource_id: str, host: str) -> dict[str, Any] | None:
    request = Request(
        dns_record_url(dns_zone_resource_id, host),
        headers={"Authorization": f"Bearer {token}"}, method="GET",
    )
    try:
        with urlopen(request, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        if exc.code == 404:
            return None
        raise RuntimeError(f"Azure DNS read failed for {host}: HTTP {exc.code}") from exc
    except (URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"Azure DNS read failed for {host}") from exc


def put_dns_a_record(
    token: str,
    dns_zone_resource_id: str,
    host: str,
    properties: dict[str, Any],
    *,
    etag: str | None,
) -> None:
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "If-Match" if etag else "If-None-Match": etag or "*",
    }
    request = Request(
        dns_record_url(dns_zone_resource_id, host),
        data=json.dumps({"properties": properties}).encode(),
        headers=headers,
        method="PUT",
    )
    try:
        with urlopen(request, timeout=30) as response:
            if response.status not in (200, 201):
                raise RuntimeError(f"DNS A record PUT returned {response.status}")
    except HTTPError as exc:
        raise RuntimeError(f"Azure DNS write failed for {host}: HTTP {exc.code}") from exc
    except (URLError, TimeoutError) as exc:
        raise RuntimeError(f"Azure DNS write failed for {host}") from exc


def write_dns_a_record(
    token: str,
    dns_zone_resource_id: str,
    host: str,
    ipv4: str,
    *,
    previous: dict[str, Any] | None,
) -> None:
    etag = previous.get("etag") if previous else None
    put_dns_a_record(
        token,
        dns_zone_resource_id,
        host,
        {"TTL": 300, "ARecords": [{"ipv4Address": ipv4}]},
        etag=etag or None,
    )
    written = read_dns_a_record(token, dns_zone_resource_id, host)
    records = (written or {}).get("properties", {}).get("ARecords", [])
    if not any(record.get("ipv4Address") == ipv4 for record in records):
        raise RuntimeError(f"Azure DNS verification failed for {host}")


def delete_dns_a_record(token: str, dns_zone_resource_id: str, host: str) -> None:
    request = Request(
        dns_record_url(dns_zone_resource_id, host),
        headers={"Authorization": f"Bearer {token}"}, method="DELETE",
    )
    try:
        with urlopen(request, timeout=30):
            pass
    except HTTPError as exc:
        if exc.code != 404:
            raise


def gateway_load_balancer_ipv4(kubeconfig: Path, namespace: str, service: str) -> str:
    deadline = time.monotonic() + 300
    while time.monotonic() < deadline:
        doc = kubectl_json(kubeconfig, "get", "service", service, "-n", namespace)
        ingress = (
            doc.get("status", {}).get("loadBalancer", {}).get("ingress") or []
        )
        for item in ingress:
            if item.get("ip"):
                return item["ip"]
        time.sleep(10)
    raise RuntimeError(f"service {service} has no LoadBalancer IPv4 after 300s")


def provision_registry_rows(endpoint: str, bank: dict[str, Any],
                            correlation_id: str) -> dict[str, object]:
    """Insert railsync.bank_agent_node rows via rails-provisioning service only.

    Authenticates with the ServiceAuth scheme (X-Service-Name/X-Service-Key);
    the key is read from the executor environment and never logged. Fails
    closed when the credential is absent — registry writes never go out
    unauthenticated.
    """
    service_name = os.environ.get("RAILS_PROVISIONING_SERVICE_NAME", "runbook-executor")
    service_key = os.environ.get("RAILS_PROVISIONING_SERVICE_KEY", "")
    if not service_key:
        raise RuntimeError(
            "RAILS_PROVISIONING_SERVICE_KEY is not configured on the executor — "
            "registry provisioning refuses to call rails-provisioning unauthenticated")
    body = {
        "runbookId": next(k for k, v in BANKS.items() if v is bank),
        "correlationId": correlation_id,
        "table": "railsync.bank_agent_node",
        "rows": [
            {
                "node_id": node_id,
                "node_side": "BANK_FACING" if node_id.startswith("bankface.") else "KORENET",
                "protocol": "korenet.bank-rail",
                "api_version": "v1",
                "enabled": True,
                "production_enabled": False,
                "endpoint_host": None,
                "bank_id": bank.get("agentBankKey", bank["bankCode"].split("_")[0]),
                "bank_name": bank["legalName"],
                "bank_swift": bank["bic"],
                "environment": "production",
                "region": "southafricanorth",
                "tenant_id": "c44685be-fd01-4433-a3b6-c46d3e11b82c",
                "cluster": os.environ.get("SA_BANK_AKS_CLUSTER_NAME", DEFAULT_CLUSTER_NAME),
                "namespace": bank["namespace"],
                "capabilities": [
                    "OBSERVE_TRANSACTION", "RETRIEVE_STATEMENT",
                    "RETRIEVE_BALANCE", "ACKNOWLEDGE_EVENT", "RECONCILE",
                ],
                "schema_versions": ["rail.v1"],
                "credential_reference": None,
                "certificate_reference": None,
            }
            for node_id in bank["nodeIds"]
        ],
    }
    request = Request(
        f"{endpoint.rstrip('/')}/api/rails/bank-agent-nodes",
        data=json.dumps(body).encode(),
        headers={
            "Content-Type": "application/json",
            "X-Service-Name": service_name,
            "X-Service-Key": service_key,
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=60) as response:
            payload = json.loads(response.read().decode("utf-8"))
            if response.status not in (200, 201, 202):
                raise RuntimeError(f"rails-provisioning returned {response.status}: {payload}")
            return {"httpStatus": response.status, "response": payload}
    except HTTPError as exc:
        raise RuntimeError(f"rails-provisioning rejected rows: HTTP {exc.code}") from exc


def main() -> int:
    correlation_id = os.environ.get("KORENET_CORRELATION_ID", "")
    runbook_id = os.environ.get("KORENET_RUNBOOK_ID", "")
    if not correlation_id:
        emit(runbook_id or "UNKNOWN", "FAILED", "missing-correlation-id",
             "KORENET_CORRELATION_ID is required")
        return 2
    bank = BANKS.get(runbook_id)
    if bank is None:
        emit(runbook_id or "UNKNOWN", "FAILED", correlation_id,
             "runbookId is not a member of the shared onboarding family")
        return 2
    if bank.get("externalHandler"):
        emit(runbook_id, "FAILED", correlation_id,
             "runbookId is bound to a dedicated handler (see spec scriptPath); "
             "this shared southafricanorth handler must not run it")
        return 2
    expected_phrase = f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"
    if os.environ.get("KORENET_CONFIRMATION_PHRASE") != expected_phrase:
        emit(runbook_id, "REJECTED", correlation_id, "confirmation phrase mismatch")
        return 2
    try:
        parameters = json.loads(os.environ.get("KORENET_RUNBOOK_PARAMETERS", "{}"))
    except json.JSONDecodeError:
        emit(runbook_id, "FAILED", correlation_id, "KORENET_RUNBOOK_PARAMETERS is not JSON")
        return 2

    try:
        resolved = validate_parameters(runbook_id, bank, parameters)
    except ValidationError as exc:
        emit(runbook_id, "FAILED", correlation_id, str(exc))
        return 2

    execute = resolved["execute"]
    ns = bank["namespace"]
    agent_deploy = f"bank-{bank['slug']}"
    gateway_deploy = f"edge-{bank['slug']}"
    evidence: dict[str, Any] = {"runbookId": runbook_id, "correlationId": correlation_id,
                              "bank": bank["slug"], "namespace": ns, "dryRun": not execute}

    with tempfile.TemporaryDirectory(prefix=f"{bank['slug']}-onboard-") as workdir:
        workdir_path = Path(workdir)
        manifest_path = workdir_path / "onboarding-manifests.yaml"
        try:
            manifest_docs = onboarding_manifests(bank, resolved, parameters)
            manifest_path.write_text(
                yaml.safe_dump_all(manifest_docs, sort_keys=False),
                encoding="utf-8",
            )
        except ValidationError as exc:
            emit(runbook_id, "FAILED", correlation_id, str(exc))
            return 2

        kubeconfig = acquire_aks_user_kubeconfig(workdir_path / "kubeconfig")
        mutations: list[str] = []
        dns_token: str | None = None
        dns_previous: dict[str, Any] | None = None
        dns_record_existed = False
        try:
            preexisting_namespace = run(
                kubectl_arguments(kubeconfig, "get", "namespace", ns),
                timeout=60,
            ).returncode == 0

            ensure_namespace(kubeconfig, bank, execute)
            if not bank["createNamespace"]:
                evidence["namespacePreverifiedEmpty"] = True
            elif execute and not preexisting_namespace:
                mutations.append("namespace")

            namespace_ready = run(
                kubectl_arguments(kubeconfig, "get", "namespace", ns),
                timeout=60,
            ).returncode == 0
            if namespace_ready:
                rendered = kubectl_apply(kubeconfig, manifest_path, dry_run="server")
                if rendered.returncode != 0:
                    raise RuntimeError(
                        f"manifest server-side dry-run failed: {rendered.stderr[-1000:]}"
                    )
                evidence["manifestDryRun"] = "SERVER_PASSED"
                evidence["secrets"] = verify_secret_prerequisites(
                    kubeconfig, ns, resolved["bindings"]
                )
            else:
                rendered = kubectl_apply(kubeconfig, manifest_path, dry_run="client")
                if rendered.returncode != 0:
                    raise RuntimeError(
                        f"manifest client dry-run failed: {rendered.stderr[-1000:]}"
                    )
                evidence["manifestDryRun"] = "CLIENT_PASSED_NAMESPACE_PENDING"
                evidence["namespacePending"] = True

            if not execute:
                evidence["status"] = "DRY_RUN_PASSED"
                emit(runbook_id, "COMPLETED", correlation_id,
                     "dry-run passed; execute=true required for mutation", evidence=evidence)
                return 0

            applied = kubectl_apply(kubeconfig, manifest_path)
            if applied.returncode != 0:
                raise RuntimeError(f"manifest apply failed: {applied.stderr[-1000:]}")
            mutations.append("manifests")

            evidence["workloads"] = [
                verify_rollout(kubeconfig, ns, agent_deploy),
                verify_rollout(kubeconfig, ns, gateway_deploy),
            ]
            evidence["bankAgentHealth"] = verify_bank_agent_health(
                kubeconfig, ns, agent_deploy
            )
            ipv4 = gateway_load_balancer_ipv4(kubeconfig, ns, gateway_deploy)
            dns_token = get_azure_management_token()
            dns_previous = read_dns_a_record(
                dns_token, resolved["dnsZoneResourceId"], bank["gatewayHost"]
            )
            dns_record_existed = dns_previous is not None
            write_dns_a_record(
                dns_token,
                resolved["dnsZoneResourceId"],
                bank["gatewayHost"],
                ipv4,
                previous=dns_previous,
            )
            mutations.append("dns")
            evidence["gatewayHost"] = {
                "host": bank["gatewayHost"],
                "ipv4": ipv4,
                "tlsTermination": "edge-gateway-nginx-mtls",
                "clientCaSecret": _binding_secret(
                    resolved["bindings"], "clientCa", bank.get("clientCaSecret")
                ),
            }

            evidence["registryRows"] = provision_registry_rows(
                resolved["railsProvisioningEndpoint"], bank, correlation_id
            )
            evidence["productionEnabled"] = False

            emit(runbook_id, "COMPLETED", correlation_id,
                 "shadow-mode onboarding complete; production_enabled=false",
                 evidence=evidence)
            return 0
        except Exception as exc:  # noqa: BLE001 - exact rollback then report
            rollback_notes: list[str] = []
            for item in reversed(mutations):
                try:
                    if item == "manifests":
                        run(kubectl_arguments(
                            kubeconfig, "delete", "-f", str(manifest_path),
                            "--ignore-not-found"), timeout=300)
                        rollback_notes.append("onboarding manifests removed")
                    elif item == "dns" and dns_token:
                        if dns_record_existed and dns_previous is not None:
                            put_dns_a_record(
                                dns_token,
                                resolved["dnsZoneResourceId"],
                                bank["gatewayHost"],
                                dns_previous["properties"],
                                etag="*",
                            )
                            rollback_notes.append("dns record restored")
                        else:
                            delete_dns_a_record(dns_token, resolved["dnsZoneResourceId"],
                                                bank["gatewayHost"])
                            rollback_notes.append("dns record removed")
                    elif item == "namespace":
                        run(kubectl_arguments(kubeconfig, "delete", "namespace", ns), timeout=300)
                        rollback_notes.append("namespace removed")
                except Exception as rb_exc:  # noqa: BLE001
                    rollback_notes.append(f"{item} rollback failed: {rb_exc}")
            emit(runbook_id, "FAILED", correlation_id, str(exc),
                 rollback=rollback_notes, evidence=evidence)
            return 2


if __name__ == "__main__":
    sys.exit(main())
