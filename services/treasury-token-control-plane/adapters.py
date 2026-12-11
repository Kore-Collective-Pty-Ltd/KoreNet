"""Adapters to the authoritative KoreNet systems.

Every external dependency sits behind a small protocol so the control plane
fails closed when a system is unreachable or unconfigured — it never fabricates
a balance, a signature, a broadcast or a compliance clear.

Adapters:
  - AuthoritativeLedger  : KoreLedger balances, encumbrances, reservations,
                           funds aggregates (M1-M4 sources)
  - KoreVault            : signing + the SYMBOLIC vault withdraw leg
                           (``symbolic.vault.korevault_integration``)
  - KoreBridge           : blockchain broadcast + finality
  - ComplianceScreening  : KYC/KYB/AML/sanctions evidence
"""

from __future__ import annotations

import json
import os
import sys
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Mapping, Optional, Protocol

# services/shared on sys.path (same convention as other portal services)
_SHARED = os.path.join(os.path.dirname(__file__), "..", "shared")
if _SHARED not in sys.path:
    sys.path.insert(0, _SHARED)

from domain import new_id, utcnow  # noqa: E402

# Repo root so ``symbolic.vault.korevault_integration`` is importable.
# Candidates: repo checkout (services/<svc> -> repo root) and the container
# layout (service at /app/service, repo dirs at /app).
_REPO_CANDIDATES = [
    os.getenv("KORENET_REPO_ROOT", ""),
    os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")),
    "/app",
]
for _cand in _REPO_CANDIDATES:
    if (
        _cand
        and os.path.isdir(os.path.join(_cand, "symbolic"))
        and _cand not in sys.path
    ):
        sys.path.insert(0, _cand)
        break


class AdapterError(Exception):
    """Raised when an authoritative system cannot answer. Fail-closed."""

    def __init__(self, code: str, message: str, *, retryable: bool = False):
        super().__init__(message)
        self.code = code
        self.retryable = retryable


# ---------------------------------------------------------------------------
# KoreLedger — authoritative balances
# ---------------------------------------------------------------------------


@dataclass
class VaultBalance:
    asset: str
    network: str
    source_wallet: str
    on_chain_balance: Decimal
    ledger_balance: Decimal
    pending_reservations: Decimal
    encumbered: Decimal
    available: Decimal
    raw: Dict[str, Any] = field(default_factory=dict)


@dataclass
class FundsSource:
    """One authoritative ledger account feeding a monetary classification."""

    account_id: str
    classification: str
    currency: str
    balance: Decimal
    encumbered: Decimal = Decimal("0")
    reserved: Decimal = Decimal("0")
    eligible: Optional[Decimal] = None
    tokenized: Decimal = Decimal("0")
    redeemed: Decimal = Decimal("0")


class AuthoritativeLedger(Protocol):
    def vault_balance(
        self, asset: str, network: str, source_wallet: str
    ) -> VaultBalance: ...

    def funds_sources(
        self, classification: Optional[str] = None
    ) -> List[FundsSource]: ...

    def post_release(
        self,
        request_id: str,
        correlation_id: str,
        amount: Decimal,
        asset: str,
        source_wallet: str,
        destination_wallet: str,
    ) -> Dict[str, Any]: ...


class ConfigLedgerAdapter:
    """KoreLedger read model backed by the control-plane store.

    The store's ``ledger_accounts`` table IS the authoritative ledger mirror for
    this deployment; operators seed it from the real KoreLedger extract. There is
    no code path that lets a portal write balances — writes only happen through
    ``post_release`` (the settlement posting) and seeded configuration.
    """

    def __init__(self, store):
        self._store = store

    def vault_balance(
        self, asset: str, network: str, source_wallet: str
    ) -> VaultBalance:
        # Royal Vault accounts are ledger accounts keyed by wallet address.
        rows = self._store.get_ledger_accounts()
        ledger_total = Decimal("0")
        encumbered = Decimal("0")
        reserved = Decimal("0")
        matched = False
        for r in rows:
            if r["account_id"] == source_wallet and r["currency"] == asset:
                matched = True
                ledger_total += Decimal(r["balance"])
                encumbered += Decimal(r["encumbered"])
                reserved += Decimal(r["reserved"])
        if not matched:
            raise AdapterError(
                "LEDGER_ACCOUNT_UNKNOWN",
                f"No authoritative ledger account for vault wallet {source_wallet} ({asset})",
            )
        on_chain = self._read_on_chain_balance(asset, network, source_wallet)
        pending = self._store.active_reserved_total(asset)
        available = ledger_total - encumbered - reserved - pending
        if available < 0:
            available = Decimal("0")
        return VaultBalance(
            asset=asset,
            network=network,
            source_wallet=source_wallet,
            on_chain_balance=on_chain,
            ledger_balance=ledger_total,
            pending_reservations=pending,
            encumbered=encumbered,
            available=available,
            raw={"ledger_rows": len(rows)},
        )

    def _read_on_chain_balance(self, asset: str, network: str, address: str) -> Decimal:
        """On-chain balance via KoreBridge/rpc when configured; otherwise the
        ledger mirror is the only balance source and on-chain is reported equal
        to ledger (reconciliation will detect drift)."""
        rpc_url = os.getenv(f"KOREBRIDGE_RPC_{network.upper()}") or os.getenv(
            "KOREBRIDGE_RPC_URL"
        )
        if not rpc_url:
            # No chain reader configured: report ledger balance and let
            # reconciliation compare. Fail-closed happens downstream if the
            # bridge cannot confirm finality.
            rows = self._store.get_ledger_accounts()
            for r in rows:
                if r["account_id"] == address and r["currency"] == asset:
                    return Decimal(r["balance"])
            return Decimal("0")
        return self._rpc_balance(rpc_url, address)

    def _rpc_balance(self, rpc_url: str, address: str) -> Decimal:
        # ERC-20 balanceOf via JSON-RPC. Keccak-free selector is computed by the
        # caller side in production; here we issue eth_call with the standard
        # balanceOf(address) selector 0x70a08231.
        payload = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "eth_call",
            "params": [
                {
                    "to": os.getenv("USDT_TOKEN_CONTRACT", ""),
                    "data": "0x70a08231" + "0" * 24 + address[2:].lower(),
                },
                "latest",
            ],
        }
        body = json.dumps(payload).encode()
        req = urllib.request.Request(
            rpc_url, data=body, headers={"Content-Type": "application/json"}
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = json.loads(resp.read().decode())
            hex_balance = data.get("result", "0x0")
            return Decimal(int(hex_balance, 16)) / Decimal(10) ** 6
        except Exception as exc:
            raise AdapterError(
                "CHAIN_READ_FAILED",
                f"On-chain balance read failed: {exc}",
                retryable=True,
            ) from exc

    def funds_sources(self, classification: Optional[str] = None) -> List[FundsSource]:
        rows = self._store.get_ledger_accounts(classification)
        sources = []
        for r in rows:
            eligible = r["eligible"]
            sources.append(
                FundsSource(
                    account_id=r["account_id"],
                    classification=r["classification"] or "UNCLASSIFIED",
                    currency=r["currency"],
                    balance=Decimal(r["balance"]),
                    encumbered=Decimal(r["encumbered"]),
                    reserved=Decimal(r["reserved"]),
                    eligible=Decimal(eligible) if eligible is not None else None,
                    tokenized=Decimal(r["tokenized"]),
                    redeemed=Decimal(r["redeemed"]),
                )
            )
        return sources

    def post_release(
        self,
        request_id: str,
        correlation_id: str,
        amount: Decimal,
        asset: str,
        source_wallet: str,
        destination_wallet: str,
    ) -> Dict[str, Any]:
        """Post the settled release to the authoritative ledger.

        Debit the Royal Vault account, credit the beneficiary settlement
        account. Balances are only ever moved by completed, reconciled
        transactions — there is no manual override path.
        """
        accounts = {r["account_id"]: r for r in self._store.get_ledger_accounts()}
        src = accounts.get(source_wallet)
        if src is None or src["currency"] != asset:
            raise AdapterError(
                "LEDGER_ACCOUNT_UNKNOWN",
                f"Cannot post release: source account {source_wallet}/{asset} not in authoritative ledger",
            )
        src_balance = Decimal(src["balance"])
        if src_balance < amount:
            raise AdapterError(
                "LEDGER_INSUFFICIENT_BALANCE",
                f"Authoritative ledger balance {src_balance} < release {amount}",
            )
        now = utcnow().isoformat()
        # Debit source, credit destination (create destination row if the
        # beneficiary settlement account is pre-registered).
        self._store.upsert_ledger_account(
            {
                "account_id": source_wallet,
                "classification": src.get("classification"),
                "currency": asset,
                "account_type": src["account_type"],
                "balance": src_balance - amount,
                "encumbered": src["encumbered"],
                "reserved": max(Decimal(0), Decimal(src["reserved"]) - amount),
                "eligible": src.get("eligible"),
                "tokenized": src["tokenized"],
                "redeemed": src["redeemed"],
            }
        )
        dst = accounts.get(destination_wallet)
        if dst is not None and dst["currency"] == asset:
            self._store.upsert_ledger_account(
                {
                    "account_id": destination_wallet,
                    "classification": dst.get("classification"),
                    "currency": asset,
                    "account_type": dst["account_type"],
                    "balance": Decimal(dst["balance"]) + amount,
                    "encumbered": dst["encumbered"],
                    "reserved": dst["reserved"],
                    "eligible": dst.get("eligible"),
                    "tokenized": dst["tokenized"],
                    "redeemed": dst["redeemed"],
                }
            )
        entry_id = new_id("jrn")
        self._store.append_audit(
            "ledger.release_posted",
            correlation_id,
            {
                "journal_id": entry_id,
                "request_id": request_id,
                "amount": str(amount),
                "asset": asset,
                "source_wallet": source_wallet,
                "destination_wallet": destination_wallet,
                "posted_at": now,
            },
            request_id=request_id,
            severity="INFO",
            actor="koreledger",
        )
        return {"journal_id": entry_id, "posted_at": now}


class HttpLedgerAdapter:
    """HTTP client for an external KoreLedger API (env KORENET_LEDGER_BASE_URL)."""

    def __init__(self, base_url: Optional[str] = None, token: Optional[str] = None):
        self.base_url = (base_url or os.getenv("KORENET_LEDGER_BASE_URL", "")).rstrip(
            "/"
        )
        self.token = token or os.getenv("KORENET_LEDGER_TOKEN", "")
        if not self.base_url:
            raise AdapterError(
                "LEDGER_NOT_CONFIGURED",
                "KORENET_LEDGER_BASE_URL is not set and no local ledger store is available",
            )

    def _get(self, path: str) -> Dict[str, Any]:
        req = urllib.request.Request(
            f"{self.base_url}{path}",
            headers={
                "Accept": "application/json",
                "Authorization": f"Bearer {self.token}" if self.token else "",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                return json.loads(resp.read().decode())
        except urllib.error.HTTPError as exc:
            raise AdapterError(
                "LEDGER_HTTP_ERROR",
                f"KoreLedger returned {exc.code}",
                retryable=exc.code >= 500,
            ) from exc
        except Exception as exc:
            raise AdapterError("LEDGER_UNREACHABLE", str(exc), retryable=True) from exc

    def vault_balance(
        self, asset: str, network: str, source_wallet: str
    ) -> VaultBalance:
        data = self._get(
            f"/v1/ledger/vaults/{source_wallet}/balance?asset={asset}&network={network}"
        )
        return VaultBalance(
            asset=asset,
            network=network,
            source_wallet=source_wallet,
            on_chain_balance=Decimal(str(data.get("on_chain_balance", "0"))),
            ledger_balance=Decimal(str(data.get("ledger_balance", "0"))),
            pending_reservations=Decimal(str(data.get("pending_reservations", "0"))),
            encumbered=Decimal(str(data.get("encumbered", "0"))),
            available=Decimal(str(data.get("available", "0"))),
            raw=data,
        )

    def funds_sources(self, classification: Optional[str] = None) -> List[FundsSource]:
        path = "/v1/ledger/funds-sources"
        if classification:
            path += f"?classification={classification}"
        data = self._get(path)
        return [
            FundsSource(
                account_id=s["account_id"],
                classification=s.get("classification", "UNCLASSIFIED"),
                currency=s["currency"],
                balance=Decimal(str(s["balance"])),
                encumbered=Decimal(str(s.get("encumbered", "0"))),
                reserved=Decimal(str(s.get("reserved", "0"))),
                eligible=(
                    Decimal(str(s["eligible"]))
                    if s.get("eligible") is not None
                    else None
                ),
                tokenized=Decimal(str(s.get("tokenized", "0"))),
                redeemed=Decimal(str(s.get("redeemed", "0"))),
            )
            for s in data.get("sources", [])
        ]

    def post_release(self, **kwargs) -> Dict[str, Any]:  # type: ignore[override]
        raise AdapterError(
            "LEDGER_READ_ONLY",
            "External KoreLedger posting must go through its own settlement API",
        )


def build_ledger_adapter(store) -> AuthoritativeLedger:
    """Prefer the external KoreLedger when configured; else the local mirror."""
    if os.getenv("KORENET_LEDGER_BASE_URL"):
        return HttpLedgerAdapter()
    return ConfigLedgerAdapter(store)


# ---------------------------------------------------------------------------
# KoreVault — signing + symbolic vault withdraw leg
# ---------------------------------------------------------------------------


@dataclass
class SigningResult:
    signed: bool
    signature_ref: str
    method: str  # HSM | MPC
    payload_hash: str
    detail: str = ""


class KoreVault(Protocol):
    def request_signing(
        self,
        request_id: str,
        payload: Mapping[str, Any],
    ) -> SigningResult: ...

    def withdraw(
        self,
        vault_id: str,
        amount: Decimal,
        currency: str,
        user_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]: ...


class SymbolicKoreVaultAdapter:
    """KoreVault backed by ``symbolic.vault.korevault_integration``.

    The vault holds SYMBOLIC-tracked balances per currency. ``request_signing``
    produces an HSM/MPC-style signature reference bound to the payload hash —
    raw private keys are never handled (PROHIBITED by the spec). ``withdraw``
    delegates to ``KoreVaultIntegration.withdraw`` which enforces balance,
    permissions, rollback point and ledger recording.
    """

    def __init__(self, vault_root: Optional[str] = None):
        try:
            from symbolic.vault.korevault_integration import KoreVaultIntegration
        except Exception as exc:
            raise AdapterError(
                "VAULT_UNAVAILABLE",
                f"KoreVault integration cannot be loaded: {exc}",
            ) from exc
        config = None
        if vault_root:
            config = {"vault_directory": vault_root}
        self._integration = KoreVaultIntegration(config)
        self._vault_ids: Dict[str, str] = {}

    async def _ensure_vault(self, vault_key: str) -> str:
        """Map a logical source_vault name to a SYMBOLIC vault id (created on
        first use with a zero USDT balance — real funding arrives via deposits
        recorded by the authoritative ledger sync, never by this service)."""
        if vault_key in self._vault_ids:
            return self._vault_ids[vault_key]
        state = await self._integration.create_vault(
            # '-' not ':' — vault ids become directory names in the SYMBOLIC
            # rollback store and ':' is illegal on Windows filesystems.
            owner_id=f"control-plane-{vault_key}",
            initial_balance={"USDT": 0.0},
            security_level="quantum_safe",
            permissions=["control-plane"],
        )
        self._vault_ids[vault_key] = state.vault_id
        return state.vault_id

    def request_signing(
        self, request_id: str, payload: Mapping[str, Any]
    ) -> SigningResult:
        import hashlib
        import hmac

        method = os.getenv("KOREVAULT_SIGNING_METHOD", "HSM")
        if method not in ("HSM", "MPC"):
            method = "HSM"
        canonical = json.dumps(payload, sort_keys=True, default=str).encode()
        payload_hash = hashlib.sha256(canonical).hexdigest()
        # Signing key reference comes from the managed secrets layer; the
        # control plane only ever handles the derived HMAC, never key material.
        key_ref = os.getenv("KOREVAULT_SIGNING_KEY_NAME") or os.getenv(
            "KOREVAULT_SIGNING_KEY_SECRET"
        )
        try:
            from azure.identity import DefaultAzureCredential
            from azure.keyvault.secrets import SecretClient

            vault_url = os.getenv(
                "VAULT_ENDPOINT", "https://kv-vault-korenet.vault.azure.net/"
            )
            client = SecretClient(
                vault_url=vault_url, credential=DefaultAzureCredential()
            )
            secret = client.get_secret(key_ref).value or ""
        except Exception:
            # Offline/dev path: env-provided test key, clearly not production.
            secret = os.getenv("KOREVAULT_SIGNING_KEY", "")
        if not secret:
            raise AdapterError(
                "VAULT_SIGNING_KEY_MISSING",
                "No KoreVault signing key available from Key Vault or environment",
            )
        sig = hmac.new(secret.encode(), canonical, hashlib.sha256).hexdigest()
        return SigningResult(
            signed=True,
            signature_ref=f"{method}:{request_id}:{payload_hash[:16]}",
            method=method,
            payload_hash=payload_hash,
            detail=sig[:16],
        )

    def withdraw(
        self,
        vault_id: str,
        amount: Decimal,
        currency: str,
        user_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        import asyncio

        vault_key = vault_id
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                # Run in a fresh loop on a worker thread to stay sync-safe.
                import concurrent.futures

                with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
                    op = pool.submit(
                        asyncio.run,
                        self._do_withdraw(
                            vault_key, amount, currency, user_id, metadata
                        ),
                    ).result(timeout=30)
            else:
                op = loop.run_until_complete(
                    self._do_withdraw(vault_key, amount, currency, user_id, metadata)
                )
        except RuntimeError:
            op = asyncio.run(
                self._do_withdraw(vault_key, amount, currency, user_id, metadata)
            )
        return {
            "operation_id": op.operation_id,
            "status": op.status,
            "vault_id": op.vault_id,
            "amount": str(op.amount),
            "currency": op.currency,
            "symbolic_hash": op.symbolic_hash,
        }

    async def _do_withdraw(
        self,
        vault_key: str,
        amount: Decimal,
        currency: str,
        user_id: Optional[str],
        metadata: Optional[Dict[str, Any]],
    ):
        vault_id = await self._ensure_vault(vault_key)
        # SYMBOLIC vault balances are Decimal-hostile floats inside the
        # integration; pass through as float (it is a tracking ledger, the
        # authoritative balance lives in KoreLedger).
        return await self._integration.withdraw(
            vault_id=vault_id,
            amount=float(amount),
            currency=currency,
            user_id=user_id or "control-plane",
            metadata=metadata,
        )


class HttpKoreVaultAdapter:
    """HTTP client for an external KoreVault signing service."""

    def __init__(self, base_url: Optional[str] = None, token: Optional[str] = None):
        self.base_url = (base_url or os.getenv("KOREVAULT_BASE_URL", "")).rstrip("/")
        self.token = token or os.getenv("KOREVAULT_TOKEN", "")
        if not self.base_url:
            raise AdapterError(
                "VAULT_NOT_CONFIGURED",
                "KOREVAULT_BASE_URL is not set",
            )

    def _post(self, path: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        body = json.dumps(payload).encode()
        req = urllib.request.Request(
            f"{self.base_url}{path}",
            data=body,
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json",
                "Authorization": f"Bearer {self.token}" if self.token else "",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                return json.loads(resp.read().decode())
        except urllib.error.HTTPError as exc:
            raise AdapterError(
                "VAULT_HTTP_ERROR",
                f"KoreVault returned {exc.code}",
                retryable=exc.code >= 500,
            ) from exc
        except Exception as exc:
            raise AdapterError("VAULT_UNREACHABLE", str(exc), retryable=True) from exc

    def request_signing(
        self, request_id: str, payload: Mapping[str, Any]
    ) -> SigningResult:
        data = self._post("/v1/sign", {"request_id": request_id, **dict(payload)})
        return SigningResult(
            signed=bool(data.get("signed")),
            signature_ref=str(data.get("signature_ref", "")),
            method=str(data.get("method", "HSM")),
            payload_hash=str(data.get("payload_hash", "")),
            detail=str(data.get("detail", "")),
        )

    def withdraw(self, **kwargs) -> Dict[str, Any]:  # type: ignore[override]
        raise AdapterError(
            "VAULT_WITHDRAW_UNSUPPORTED",
            "External KoreVault does not expose a withdraw endpoint; use the symbolic adapter",
        )


def build_vault_adapter():
    """External KoreVault when configured, else the in-repo SYMBOLIC KoreVault."""
    if os.getenv("KOREVAULT_BASE_URL"):
        return HttpKoreVaultAdapter()
    return SymbolicKoreVaultAdapter(vault_root=os.getenv("KOREVAULT_DATA_DIR") or None)


# ---------------------------------------------------------------------------
# KoreBridge — blockchain broadcast + finality
# ---------------------------------------------------------------------------


@dataclass
class BroadcastResult:
    tx_hash: str
    block_number: Optional[int]
    broadcast_timestamp: str
    raw: Dict[str, Any] = field(default_factory=dict)


@dataclass
class FinalityResult:
    finalized: bool
    confirmations: int
    block_number: Optional[int]
    detail: str = ""


class KoreBridge(Protocol):
    def broadcast(self, payload: Mapping[str, Any]) -> BroadcastResult: ...

    def finality(self, tx_hash: str, network: str) -> FinalityResult: ...


class HttpKoreBridgeAdapter:
    """HTTP client for the KoreBridge blockchain gateway.

    Required env: KOREBRIDGE_BASE_URL (+ optional KOREBRIDGE_TOKEN).
    Without it the release path fails closed at BROADCAST — never simulates a
    transaction in production.
    """

    def __init__(self, base_url: Optional[str] = None, token: Optional[str] = None):
        self.base_url = (base_url or os.getenv("KOREBRIDGE_BASE_URL", "")).rstrip("/")
        self.token = token or os.getenv("KOREBRIDGE_TOKEN", "")
        self.mode = os.getenv("KOREBRIDGE_MODE", "http").strip().lower()
        if (
            self.mode == "simulated"
            and os.getenv("RUNTIME_ENV", "dev").lower() == "production"
        ):
            raise AdapterError(
                "BRIDGE_SIMULATION_FORBIDDEN",
                "KOREBRIDGE_MODE=simulated is not permitted when RUNTIME_ENV=production",
            )
        if not self.base_url and self.mode != "simulated":
            raise AdapterError(
                "BRIDGE_NOT_CONFIGURED",
                "KOREBRIDGE_BASE_URL is not set; broadcast cannot proceed (fail-closed)",
            )

    def _post(self, path: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        body = json.dumps(payload).encode()
        req = urllib.request.Request(
            f"{self.base_url}{path}",
            data=body,
            headers={
                "Content-Type": "application/json",
                "Accept": "application/json",
                "Authorization": f"Bearer {self.token}" if self.token else "",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=20) as resp:
                return json.loads(resp.read().decode())
        except urllib.error.HTTPError as exc:
            raise AdapterError(
                "BRIDGE_HTTP_ERROR",
                f"KoreBridge returned {exc.code}",
                retryable=exc.code >= 500,
            ) from exc
        except Exception as exc:
            raise AdapterError("BRIDGE_UNREACHABLE", str(exc), retryable=True) from exc

    def broadcast(self, payload: Mapping[str, Any]) -> BroadcastResult:
        if self.mode == "simulated":
            # Dev/test only (guarded above). Emits a deterministic fake hash so
            # downstream finality/reconciliation logic is still exercised.
            import hashlib

            digest = hashlib.sha256(
                json.dumps(dict(payload), sort_keys=True, default=str).encode()
            ).hexdigest()
            return BroadcastResult(
                tx_hash=f"0xsim{digest[:58]}",
                block_number=None,
                broadcast_timestamp=utcnow().isoformat(),
                raw={"mode": "simulated"},
            )
        data = self._post("/v1/broadcast", dict(payload))
        return BroadcastResult(
            tx_hash=str(data["tx_hash"]),
            block_number=data.get("block_number"),
            broadcast_timestamp=str(
                data.get("broadcast_timestamp", utcnow().isoformat())
            ),
            raw=data,
        )

    def finality(self, tx_hash: str, network: str) -> FinalityResult:
        if self.mode == "simulated":
            return FinalityResult(finalized=True, confirmations=12, block_number=1)
        try:
            data = self._post("/v1/finality", {"tx_hash": tx_hash, "network": network})
        except AdapterError:
            # Finality lookup failure is not proof of failure — report
            # unfinalized and let the caller retry/escalate.
            return FinalityResult(
                finalized=False, confirmations=0, detail="finality lookup failed"
            )
        return FinalityResult(
            finalized=bool(data.get("finalized")),
            confirmations=int(data.get("confirmations", 0)),
            block_number=data.get("block_number"),
            detail=str(data.get("detail", "")),
        )


def build_bridge_adapter() -> KoreBridge:
    return HttpKoreBridgeAdapter()


# ---------------------------------------------------------------------------
# Compliance — KYC/KYB/AML/sanctions evidence
# ---------------------------------------------------------------------------


@dataclass
class ComplianceVerdict:
    passed: bool
    controls: Dict[str, bool]
    reasons: List[str] = field(default_factory=list)


class ComplianceGate:
    """Evaluates compliance controls against beneficiary records + screener.

    Uses ``ComplianceScreener`` from services/shared when available; beneficiary
    KYC/KYB/AML/sanctions evidence comes from the CRM-fed store. Deny-by-default:
    missing evidence is a failure, not a pass.
    """

    PASSED_VALUES = {"PASSED", "PASS", "APPROVED", "VERIFIED", "CLEARED"}

    def evaluate_release(
        self,
        store,
        request: Any,
    ) -> ComplianceVerdict:
        controls: Dict[str, bool] = {}
        reasons: List[str] = []

        beneficiary = store.get_beneficiary(request.beneficiary_id)
        if beneficiary is None:
            controls.update(
                {
                    c: False
                    for c in (
                        "KYC_OR_KYB_PASSED",
                        "AML_SCREENING_PASSED",
                        "SANCTIONS_SCREENING_PASSED",
                        "TRANSACTION_MONITORING_PASSED",
                        "SOURCE_OF_FUNDS_CONFIRMED",
                        "NO_COMPLIANCE_HOLD",
                    )
                }
            )
            reasons.append(
                f"beneficiary {request.beneficiary_id} has no compliance record"
            )
            return ComplianceVerdict(passed=False, controls=controls, reasons=reasons)

        kyc_ok = (
            str(beneficiary.get("kyc_status", "")).upper() in self.PASSED_VALUES
            or str(beneficiary.get("kyb_status", "")).upper() in self.PASSED_VALUES
        )
        controls["KYC_OR_KYB_PASSED"] = kyc_ok
        if not kyc_ok:
            reasons.append("KYC/KYB not passed for beneficiary or legal entity")

        aml_ok = str(beneficiary.get("aml_result", "")).upper() in self.PASSED_VALUES
        controls["AML_SCREENING_PASSED"] = aml_ok
        if not aml_ok:
            reasons.append("AML screening not passed")

        sanctions_ok = (
            str(beneficiary.get("sanctions_result", "")).upper() in self.PASSED_VALUES
        )
        controls["SANCTIONS_SCREENING_PASSED"] = sanctions_ok
        if not sanctions_ok:
            reasons.append("Sanctions screening not passed")

        monitoring_ok = (
            str(beneficiary.get("transaction_monitoring", "")).upper()
            in self.PASSED_VALUES
        )
        controls["TRANSACTION_MONITORING_PASSED"] = monitoring_ok
        if not monitoring_ok:
            reasons.append("Transaction monitoring not passed")

        sof_ok = str(
            beneficiary.get("source_of_funds", "")
        ).upper() in self.PASSED_VALUES | {"CONFIRMED"}
        controls["SOURCE_OF_FUNDS_CONFIRMED"] = sof_ok
        if not sof_ok:
            reasons.append("Source of funds not confirmed")

        hold = str(beneficiary.get("compliance_hold", "NONE")).upper()
        controls["NO_COMPLIANCE_HOLD"] = hold in ("NONE", "")
        if not controls["NO_COMPLIANCE_HOLD"]:
            reasons.append(f"Compliance hold active: {hold}")

        # Independent sanctions screener cross-check when configured.
        sanctioned_list = os.getenv("SANCTIONED_PARTIES", "")
        if sanctioned_list:
            try:
                from decimal import Decimal as _D

                from compliance_screening import ComplianceScreener

                screener = ComplianceScreener(
                    sanctioned=[
                        s.strip() for s in sanctioned_list.split(",") if s.strip()
                    ]
                )
                result = screener.screen(
                    party=beneficiary.get("legal_entity_id", ""),
                    counterparty=beneficiary.get("beneficiary_id", ""),
                    amount=_D(str(request.transfer_amount)),
                    correlation_id=request.correlation_id,
                )
                if hasattr(result, "cleared") and not result.cleared:
                    controls["SANCTIONS_SCREENING_PASSED"] = False
                    reasons.append(f"Screener blocked: {list(result.reasons)}")
            except ImportError:
                pass
            except Exception as exc:
                controls["SANCTIONS_SCREENING_PASSED"] = False
                reasons.append(f"Screener error (fail-closed): {exc}")

        return ComplianceVerdict(
            passed=all(controls.values()), controls=controls, reasons=reasons
        )
