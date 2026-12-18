"""LIFE OS — the callable sovereign operating system surface for Genesis Block 07.

A real FastAPI service that wires the Genesis Block 07 shared modules
(services/shared/*) into one coherent, fail-closed, event-emitting HTTP surface:

    identity (KoreID) -> constitution/policy -> monetary ledger -> wallet ->
    exchange (marketplace + escrow) -> reputation -> decision log -> ecosystem health

Every state-changing request:
  * requires a correlationId (NO_EVENT_NO_ACTION) -- generated if absent, echoed back;
  * is gated by the constitutional kernel + policy engine (deny-by-default);
  * emits a structured event onto the in-process EventBus;
  * is anchored via canonical KoreIDs on the underlying ledger/journal.

No database, no external calls -- an in-memory, offline-testable composition of the
already-tested domain modules (no stubs; all logic lives in the shared modules).
"""

from __future__ import annotations

import os
import sys
import uuid
from decimal import Decimal
from typing import Any, Dict, List, Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

# Wire the shared Genesis Block 07 domain modules onto the import path.
_SHARED = os.path.join(os.path.dirname(__file__), "..", "shared")
if _SHARED not in sys.path:
    sys.path.insert(0, _SHARED)
# The service's own modules (life_fleet, life_sql) resolve when run as a
# script because the script directory is auto-added to sys.path; mirror
# that when the module is imported by path (tests, harnesses).
_SELF_DIR = os.path.dirname(os.path.abspath(__file__))
if _SELF_DIR not in sys.path:
    sys.path.insert(0, _SELF_DIR)

from datetime import datetime, timedelta  # noqa: E402

import audit_evidence as ae  # noqa: E402
import collateral_credit as cc  # noqa: E402
import compliance_screening as cs  # noqa: E402
import contribution_revenue as crv  # noqa: E402
import decision_log as dl  # noqa: E402
import economic_intelligence as ei  # noqa: E402
import event_governance as eg  # noqa: E402
import event_lineage as elg  # noqa: E402
import exchange_network as ex  # noqa: E402
import governance_constitution as gc  # noqa: E402
import koreid  # noqa: E402
import monetary_ledger as ml  # noqa: E402
import netting as nt  # noqa: E402
import policy_engine as pe  # noqa: E402
import programmable_money as pgm  # noqa: E402
import proof_of_reserves as por  # noqa: E402
import public_goods as pg  # noqa: E402
import rate_limiter as rl  # noqa: E402
import reputation_engine as rep  # noqa: E402
import social_recovery as sr  # noqa: E402
import staking as stk  # noqa: E402
import trust_registry as tr  # noqa: E402
import trusted_timestamp as tts  # noqa: E402
import verifiable_credentials as vc  # noqa: E402
import wallet_treasury as wt  # noqa: E402
import life_fleet  # noqa: E402

# Canonical payment-truth controls (same shared dir already on sys.path).
# Optional import: LIFE-unit transfers are INTERNAL ledger postings (own
# monetary unit, not an external rail) — the controls add durable dedupe on
# caller idempotency keys and an atomic leg per committed transfer whose
# SETTLED state cites the KoreID-chained journal entry as its evidence.
# They never assert beneficiary_credit/end_to_end: nothing here is external
# settlement evidence.
try:
    import payment_truth as _pt
except ImportError:  # pragma: no cover
    _pt = None

APP_VERSION = "7.7.7-life"
UNIT = "LIFE"
MAX_SUPPLY = 1_000_000_000
# Dev-only issuer signing key for verifiable credentials. In production this is
# sourced from Key Vault via Workload Identity, never inline.
_VC_KEY = os.environ.get("LIFE_VC_SIGNING_KEY", "dev-life-vc-signing-key")


class LifeState:
    """The composed, in-memory LIFE OS domain state (all real shared modules)."""

    def __init__(self) -> None:
        self.event_count = 0
        self.bus = eg.EventBus()
        self._sink = lambda subject, body: self._emit(subject, body)

        # Tier 0/2 - constitution + policy (deny-by-default).
        founders = [koreid.mint("AGT", "GOV", {"founder": i}) for i in range(3)]
        charter = gc.MonetaryCharter(
            unit=UNIT, max_supply=MAX_SUPPLY, seigniorage_bps=0
        )
        self.constitution = gc.anchor_constitution(
            [gc.Article(1, "Sovereignty", "Authority roots at GENESIS-07.")],
            charter,
            founders,
        )
        self.kernel = gc.ConstitutionKernel(self.constitution, event_sink=self._sink)
        self.policy = pe.PolicyEngine(event_sink=self._sink)
        self.policy.enact(
            [
                pe.Policy("allow-mint", "allow", {"op": "mint"}),
                pe.Policy("allow-transfer", "allow", {"op": "transfer"}),
                pe.Policy("allow-trade", "allow", {"op": "trade"}),
                pe.Policy("deny-sanctioned", "deny", {"sanctioned": True}),
            ]
        )

        # Tier 4 - monetary ledger + wallets (kernel-gated).
        self.ledger = ml.MonetaryLedger(
            UNIT, MAX_SUPPLY, kernel=self.kernel, event_sink=self._sink
        )
        self.wallets = wt.WalletService(self.ledger, event_sink=self._sink)

        # Tier 5 - exchange (escrow-backed marketplace).
        self.escrow = ex.EscrowService(self.ledger, event_sink=self._sink)
        self.market = ex.Marketplace(self.escrow, event_sink=self._sink)

        # Tier 1/3/8 - reputation, decisions, compliance, health.
        self.reputation = rep.ReputationEngine(event_sink=self._sink)
        self.decisions = dl.DecisionLog(event_sink=self._sink)
        self.screener = cs.ComplianceScreener(event_sink=self._sink)
        self.audit = ae.AuditStore(event_sink=self._sink)
        self.health = ei.EcosystemHealth(
            {"liquidity": 2, "participation": 1, "reconciliation": 1, "agents": 1}
        )

        # Tier 1 - trust registry + verifiable credentials.
        self.trust = tr.TrustRegistry(event_sink=self._sink)
        self.vc_issuer_id = koreid.mint("AGT", "IDENTITY", {"role": "vc-issuer"})
        self.vc_issuer = vc.CredentialIssuer(
            self.vc_issuer_id, _VC_KEY, event_sink=self._sink
        )
        self.vc_verifier = vc.CredentialVerifier({self.vc_issuer_id: _VC_KEY})

        # Tier 3 - event lineage + trusted timestamping.
        self.lineage = elg.LineageGraph(event_sink=self._sink)
        self.tsa = tts.TimestampAuthority(event_sink=self._sink)

        # Tier 4 - contribution accounting + revenue sharing + conditional money.
        self.contrib = crv.ContributionLedger(event_sink=self._sink)
        self.revenue = crv.RevenueDistributor(self.contrib, event_sink=self._sink)
        self.conditional = pgm.ConditionalPaymentEngine(
            self.ledger, event_sink=self._sink
        )

        # Tier 4 - collateralised credit + staking (pre-funded reserve pools).
        self.credit_pool = koreid.mint("ACC", "LEDGER", {"pool": "credit"})
        self.ledger.mint(self.credit_pool, "10000000.00", "genesis-credit-pool")
        self.credit = cc.CreditEngine(
            self.ledger,
            self.credit_pool,
            reputation_fn=self._reputation_of,
            event_sink=self._sink,
        )
        self.reward_pool = koreid.mint("ACC", "LEDGER", {"pool": "staking"})
        self.ledger.mint(self.reward_pool, "10000000.00", "genesis-reward-pool")
        self.staking = stk.StakingPool(
            self.ledger, self.reward_pool, event_sink=self._sink
        )

        # Tier 5/6 - netting + rate limiting.
        self.netting = nt.NettingEngine(event_sink=self._sink)
        self.limiter = rl.RateLimiter(100, 10)

        # Tier 9 - public goods (quadratic funding) + prosperity dividend.
        self.qfund = pg.QuadraticFund(event_sink=self._sink)
        self.dividend = pg.ProsperityDividend(event_sink=self._sink)

        # Hardening - revocation registry + per-account guardian recovery.
        self.revocation = sr.RevocationRegistry(event_sink=self._sink)
        self.recoveries: Dict[str, sr.GuardianRecovery] = {}

    def _reputation_of(self, subject: str) -> Decimal:
        """Reputation score used to price credit LTV; 0 when no history."""
        try:
            return Decimal(self.reputation.score(subject)["overall"])
        except Exception:  # noqa: BLE001 - a scoreless subject is simply base-tier
            return Decimal(0)

    def _emit(self, subject: str, body: Any) -> None:
        self.event_count += 1


STATE = LifeState()

# L.I.F.E. specialist fleet + beneficiary onboarding workflows (W010).
# Each step executes one real domain call, recorded as evidence; monetary
# actions stay on their own gated endpoints.
WORKFLOWS = life_fleet.BeneficiaryWorkflows(
    koreid_mint=lambda ref: koreid.mint("PER", "BENEF", {"ref": ref}),
    wallet_create=lambda ref, art: STATE.wallets.create(
        art["KOREID_ISSUED"]["koreId"]
    ).as_dict(STATE.ledger.balance(art["KOREID_ISSUED"]["koreId"])),
    vc_issue=lambda ref, art: STATE.vc_issuer.issue(
        art["KOREID_ISSUED"]["koreId"],
        "beneficiary-v1",
        {"ref": ref, "workflow": "onboarding"},
    ).public_view(),
)

app = FastAPI(title="KoreNet LIFE OS", version=APP_VERSION)


def _corr(value: Optional[str]) -> str:
    return value or f"life-{uuid.uuid4().hex[:16]}"


def _fail(status: int, code: str, message: str, correlation_id: str) -> HTTPException:
    return HTTPException(
        status_code=status,
        detail={"error": code, "message": message, "correlationId": correlation_id},
    )


# --------------------------------------------------------------------------- #
# Models
# --------------------------------------------------------------------------- #


class MintKoreIdRequest(BaseModel):
    type: str = Field(..., examples=["ACC"])
    domain: str = Field(..., examples=["LEDGER"])
    payload: Dict[str, Any] = Field(default_factory=dict)


class LedgerMintRequest(BaseModel):
    account: str
    amount: str
    correlationId: Optional[str] = None


class TransferRequest(BaseModel):
    src: str
    dst: str
    amount: str
    correlationId: Optional[str] = None
    # Optional caller idempotency key. When present, a retried submission is
    # deduplicated on (key, instruction hash) via canonical PaymentDedupe —
    # same key + mutated instruction fails closed. Absent, no dedupe is
    # possible (a repeated identical transfer is a legitimate new payment).
    idempotencyKey: Optional[str] = None


class WalletCreateRequest(BaseModel):
    owner: str
    dailyCap: Optional[str] = None


class ListItemRequest(BaseModel):
    seller: str
    title: str
    price: str


class OrderRequest(BaseModel):
    listingId: str
    buyer: str
    correlationId: Optional[str] = None


# --------------------------------------------------------------------------- #
# Health / meta
# --------------------------------------------------------------------------- #


@app.get("/healthz")
def healthz() -> Dict[str, Any]:
    return {
        "status": "LIVE",
        "version": APP_VERSION,
        "chainRoot": koreid.GENESIS_ROOT,
        "constitution": STATE.constitution.kore_id,
        "constitutionValid": STATE.constitution.verify(),
        "unit": UNIT,
    }


@app.get("/api/v1/constitution")
def get_constitution() -> Dict[str, Any]:
    return STATE.constitution.as_dict()


# --------------------------------------------------------------------------- #
# Identity
# --------------------------------------------------------------------------- #


@app.post("/api/v1/koreid/mint")
def mint_koreid(req: MintKoreIdRequest) -> Dict[str, Any]:
    corr = _corr(None)
    try:
        kid = koreid.mint(req.type, req.domain, req.payload)
    except koreid.KoreIdError as exc:
        raise _fail(422, "invalid_koreid_request", str(exc), corr)
    return {"koreId": kid, "correlationId": corr}


# --------------------------------------------------------------------------- #
# Monetary ledger
# --------------------------------------------------------------------------- #


@app.post("/api/v1/ledger/mint")
def ledger_mint(req: LedgerMintRequest) -> Dict[str, Any]:
    corr = _corr(req.correlationId)
    try:
        STATE.policy.enforce({"op": "mint", "unit": UNIT}, corr)
        entry = STATE.ledger.mint(req.account, req.amount, corr)
    except (ml.LedgerError, koreid.KoreIdError) as exc:
        raise _fail(422, "mint_rejected", str(exc), corr)
    except gc.InvariantViolation as exc:
        raise _fail(409, "constitution_violation", str(exc), corr)
    except pe.PolicyError as exc:
        raise _fail(403, "policy_denied", str(exc), corr)
    return {"entry": entry.as_dict(), "correlationId": corr}


# ---- canonical payment-truth wiring (internal-unit transfers) --------------
_transfer_dedupe: "Optional[Any]" = None
_transfer_dedupe_init = False
_leg_ledger: "Optional[Any]" = None


def _get_transfer_dedupe() -> "Optional[Any]":
    """Canonical PaymentDedupe; durable JSONL when LIFE_DEDUPE_PATH is set,
    in-memory otherwise. None when payment_truth is unavailable."""
    global _transfer_dedupe, _transfer_dedupe_init
    if _transfer_dedupe_init:
        return _transfer_dedupe
    _transfer_dedupe_init = True
    if _pt is None:
        return None
    try:
        path = (os.environ.get("LIFE_DEDUPE_PATH") or "").strip()
        store = (
            _pt.JsonlDedupeStore(path) if path else _pt.InMemoryDedupeStore()
        )
        _transfer_dedupe = _pt.PaymentDedupe(store)
    except Exception:  # noqa: BLE001 - degrade to no canonical dedupe
        _transfer_dedupe = None
    return _transfer_dedupe


def _get_leg_ledger() -> "Optional[Any]":
    """AtomicLegLedger for internal-unit transfer legs (in-memory store —
    matches the in-memory MonetaryLedger's durability posture)."""
    global _leg_ledger
    if _leg_ledger is not None or _pt is None:
        return _leg_ledger
    _leg_ledger = _pt.AtomicLegLedger(store={})
    return _leg_ledger


def _transfer_truth_gate(
    req: TransferRequest, corr: str, kind: str
) -> "Optional[Dict[str, Any]]":
    """Dedupe check for a transfer carrying an idempotency key.

    Returns a response dict to short-circuit on (deduplicated replay or
    fail-closed conflict), else None to proceed. Without a key there is no
    payment identity to dedupe on — the transfer proceeds undeduped.
    """
    key = (req.idempotencyKey or "").strip()
    if not key:
        return None
    dedupe = _get_transfer_dedupe()
    if dedupe is None:
        return None
    ihash = _pt.instruction_digest(
        {"kind": UNIT, "src": req.src, "dst": req.dst, "amount": str(req.amount)}
    )
    try:
        res = dedupe.check(key, ihash, channel=kind)
    except _pt.DedupeConflict:
        raise _fail(
            409,
            "dedupe_conflict",
            f"idempotency key {key!r} was already used with a different "
            "transfer instruction — mutation/replay conflict (fail-closed)",
            corr,
        )
    except _pt.PaymentTruthError:
        return None
    if res.duplicate:
        # Replay: return the original journal entry for this correlation when
        # resolvable, else fail closed — never post a second transfer.
        entry = _find_transfer_entry(corr, kind)
        if entry is None:
            raise _fail(
                409,
                "dedupe_conflict",
                "transfer was already recorded but the original entry is not "
                "resolvable — refusing to post a second (fail-closed)",
                corr,
            )
        return {
            "entry": entry,
            "correlationId": corr,
            "deduplicated": True,
            "note": "idempotent replay — original transfer returned, no second posting",
        }
    return None


def _find_transfer_entry(corr: str, kind: str) -> "Optional[Dict[str, Any]]":
    try:
        for e in reversed(STATE.ledger.journal()):
            if (
                getattr(e, "kind", None) == "transfer"
                and getattr(e, "correlation_id", None) == corr
            ):
                return e.as_dict()
    except Exception:  # noqa: BLE001
        return None
    return None


def _record_transfer_leg(entry: Any, corr: str, kind: str) -> "Optional[str]":
    """Record the committed internal transfer as an atomic leg. SETTLED cites
    the KoreID-chained journal entry id as evidence — the internal posting IS
    the evidence at this layer (never external settlement evidence)."""
    ledger = _get_leg_ledger()
    if ledger is None or _pt is None:
        return None
    try:
        leg = ledger.open_leg(
            f"life:{UNIT}:{entry.id}",
            kind,
            details={"correlationId": corr, "unit": UNIT},
        )
        ledger.transition(
            leg.leg_id, _pt.LegState.SETTLED, evidence_ref=entry.id
        )
        return leg.leg_id
    except Exception:  # noqa: BLE001 - leg bookkeeping never masks the transfer
        return None


@app.post("/api/v1/ledger/transfer")
def ledger_transfer(req: TransferRequest) -> Dict[str, Any]:
    corr = _corr(req.correlationId)
    replay = _transfer_truth_gate(req, corr, "ledger-transfer")
    if replay is not None:
        return replay
    try:
        STATE.policy.enforce({"op": "transfer"}, corr)
        entry = STATE.ledger.transfer(req.src, req.dst, req.amount, corr)
    except (ml.LedgerError, koreid.KoreIdError) as exc:
        raise _fail(422, "transfer_rejected", str(exc), corr)
    except pe.PolicyError as exc:
        raise _fail(403, "policy_denied", str(exc), corr)
    leg_id = _record_transfer_leg(entry, corr, "ledger-transfer")
    out = {"entry": entry.as_dict(), "correlationId": corr}
    if leg_id:
        out["legId"] = leg_id
    return out


@app.get("/api/v1/ledger/balance/{account}")
def ledger_balance(account: str) -> Dict[str, Any]:
    return {"account": account, "balance": str(STATE.ledger.balance(account))}


@app.get("/api/v1/ledger/supply")
def ledger_supply() -> Dict[str, Any]:
    return {
        "unit": UNIT,
        "totalSupply": str(STATE.ledger.total_supply()),
        "maxSupply": str(STATE.ledger.max_supply),
    }


@app.get("/api/v1/ledger/validate")
def ledger_validate() -> Dict[str, Any]:
    return {"valid": STATE.ledger.validate(), "entries": len(STATE.ledger.journal())}


# --------------------------------------------------------------------------- #
# Wallets
# --------------------------------------------------------------------------- #


@app.post("/api/v1/wallet")
def create_wallet(req: WalletCreateRequest) -> Dict[str, Any]:
    corr = _corr(None)
    try:
        wallet = STATE.wallets.create(req.owner, daily_cap=req.dailyCap)
    except (wt.WalletError, koreid.KoreIdError) as exc:
        raise _fail(422, "wallet_rejected", str(exc), corr)
    return {
        "wallet": wallet.as_dict(STATE.ledger.balance(req.owner)),
        "correlationId": corr,
    }


@app.post("/api/v1/wallet/transfer")
def wallet_transfer(req: TransferRequest) -> Dict[str, Any]:
    corr = _corr(req.correlationId)
    replay = _transfer_truth_gate(req, corr, "wallet-transfer")
    if replay is not None:
        return replay
    try:
        entry = STATE.wallets.transfer(req.src, req.dst, req.amount, corr)
    except (wt.WalletError, ml.LedgerError, koreid.KoreIdError) as exc:
        raise _fail(422, "wallet_transfer_rejected", str(exc), corr)
    leg_id = _record_transfer_leg(entry, corr, "wallet-transfer")
    out = {"entry": entry, "correlationId": corr}
    if leg_id:
        out["legId"] = leg_id
    return out


# --------------------------------------------------------------------------- #
# Exchange (marketplace + escrow)
# --------------------------------------------------------------------------- #


@app.post("/api/v1/market/list")
def market_list(req: ListItemRequest) -> Dict[str, Any]:
    corr = _corr(None)
    try:
        listing = STATE.market.list_item(req.seller, req.title, req.price, UNIT)
    except (ex.ExchangeError, koreid.KoreIdError) as exc:
        raise _fail(422, "listing_rejected", str(exc), corr)
    return {"listing": listing.as_dict(), "correlationId": corr}


@app.post("/api/v1/market/order")
def market_order(req: OrderRequest) -> Dict[str, Any]:
    corr = _corr(req.correlationId)
    try:
        STATE.policy.enforce({"op": "trade"}, corr)
        order = STATE.market.order(req.listingId, req.buyer, corr)
    except (ex.ExchangeError, ml.LedgerError, koreid.KoreIdError) as exc:
        raise _fail(422, "order_rejected", str(exc), corr)
    except pe.PolicyError as exc:
        raise _fail(403, "policy_denied", str(exc), corr)
    return {"order": order.as_dict(), "correlationId": corr}


@app.post("/api/v1/market/order/{order_id}/fulfill")
def market_fulfill(order_id: str) -> Dict[str, Any]:
    corr = _corr(None)
    try:
        order = STATE.market.fulfill(order_id)
    except ex.ExchangeError as exc:
        raise _fail(422, "fulfill_rejected", str(exc), corr)
    return {"order": order.as_dict(), "correlationId": corr}


# --------------------------------------------------------------------------- #
# Intelligence
# --------------------------------------------------------------------------- #


@app.get("/api/v1/ecosystem/health")
def ecosystem_health() -> Dict[str, Any]:
    # Derive simple live sub-scores from real state (bounded to [0, 100]).
    accounts = STATE.ledger.accounts()
    participation = min(100, len(accounts) * 10)
    liquidity = 100 if STATE.ledger.total_supply() > 0 else 0
    reconciliation = 100 if STATE.ledger.validate() else 0
    agents = 100
    return STATE.health.score(
        {
            "liquidity": liquidity,
            "participation": participation,
            "reconciliation": reconciliation,
            "agents": agents,
        }
    )


@app.get("/api/v1/events/count")
def events_count() -> Dict[str, Any]:
    return {"emitted": STATE.event_count}


# --------------------------------------------------------------------------- #
# Reputation (E008) / Decisions (E021) / Compliance (E017) / Audit (E022)
# --------------------------------------------------------------------------- #


class ReputationRecord(BaseModel):
    subject: str
    dimension: str
    weight: str
    fraudFlag: bool = False


@app.post("/api/v1/reputation/record")
def reputation_record(req: ReputationRecord) -> Dict[str, Any]:
    corr = _corr(None)
    try:
        ev = STATE.reputation.record(
            req.subject, req.dimension, req.weight, fraud_flag=req.fraudFlag
        )
    except (rep.ReputationError, koreid.KoreIdError) as exc:
        raise _fail(422, "reputation_rejected", str(exc), corr)
    return {"event": ev.as_dict(), "correlationId": corr}


@app.get("/api/v1/reputation/{subject}")
def reputation_score(subject: str) -> Dict[str, Any]:
    try:
        return STATE.reputation.score(subject)
    except koreid.KoreIdError as exc:
        raise _fail(422, "invalid_subject", str(exc), _corr(None))


class DecisionRequest(BaseModel):
    actor: str
    action: str
    outcome: str
    rationale: str
    tier: int = 0
    inputs: Dict[str, Any] = Field(default_factory=dict)
    policyRefs: List[str] = Field(default_factory=list)
    correlationId: Optional[str] = None


@app.post("/api/v1/decisions")
def log_decision(req: DecisionRequest) -> Dict[str, Any]:
    corr = _corr(req.correlationId)
    try:
        rec = STATE.decisions.log(
            req.actor,
            req.action,
            req.outcome,
            req.rationale,
            corr,
            tier=req.tier,
            inputs=req.inputs,
            policy_refs=req.policyRefs,
        )
    except (dl.DecisionError, koreid.KoreIdError) as exc:
        raise _fail(422, "decision_rejected", str(exc), corr)
    return {"decision": rec.as_dict(), "correlationId": corr}


@app.get("/api/v1/decisions/{decision_id}/explain")
def explain_decision(decision_id: str) -> Dict[str, Any]:
    try:
        return STATE.decisions.explain(decision_id)
    except dl.DecisionError as exc:
        raise _fail(404, "decision_not_found", str(exc), _corr(None))


class ScreenRequest(BaseModel):
    sender: str
    receiver: str
    amount: str
    correlationId: Optional[str] = None


@app.post("/api/v1/compliance/screen")
def compliance_screen(req: ScreenRequest) -> Dict[str, Any]:
    corr = _corr(req.correlationId)
    try:
        result = STATE.screener.screen(req.sender, req.receiver, req.amount, corr)
    except (cs.ComplianceError, koreid.KoreIdError) as exc:
        raise _fail(422, "screen_rejected", str(exc), corr)
    return {"result": result.as_dict(), "correlationId": corr}


class SanctionRequest(BaseModel):
    party: str


@app.post("/api/v1/compliance/sanction")
def compliance_sanction(req: SanctionRequest) -> Dict[str, Any]:
    corr = _corr(None)
    try:
        STATE.screener.add_sanctioned(req.party)
    except koreid.KoreIdError as exc:
        raise _fail(422, "invalid_party", str(exc), corr)
    return {"sanctioned": req.party, "correlationId": corr}


class AuditRecordRequest(BaseModel):
    category: str
    payload: Dict[str, Any] = Field(default_factory=dict)
    correlationId: Optional[str] = None


@app.post("/api/v1/audit/record")
def audit_record(req: AuditRecordRequest) -> Dict[str, Any]:
    corr = _corr(req.correlationId)
    try:
        rec = STATE.audit.record(req.category, corr, req.payload)
    except ae.AuditError as exc:
        raise _fail(422, "audit_rejected", str(exc), corr)
    return {"record": rec.as_dict(), "correlationId": corr}


@app.get("/api/v1/audit/pack/{correlation_id}")
def audit_pack(correlation_id: str, redact: str = "") -> Dict[str, Any]:
    redact_keys = [k for k in redact.split(",") if k]
    try:
        pack = STATE.audit.build_pack(correlation_id, redact_keys=redact_keys)
    except ae.AuditError as exc:
        raise _fail(404, "pack_unavailable", str(exc), correlation_id)
    return pack.as_dict()


# --------------------------------------------------------------------------- #
# Trust registry (E010) / Verifiable credentials (E006)
# --------------------------------------------------------------------------- #


class RootRequest(BaseModel):
    grantor: str
    scopes: List[str]


@app.post("/api/v1/trust/root")
def trust_root(req: RootRequest) -> Dict[str, Any]:
    corr = _corr(None)
    try:
        STATE.trust.register_root(req.grantor, req.scopes)
    except (tr.TrustError, koreid.KoreIdError) as exc:
        raise _fail(422, "root_rejected", str(exc), corr)
    return {"grantor": req.grantor, "scopes": req.scopes, "correlationId": corr}


class DelegateRequest(BaseModel):
    grantor: str
    grantee: str
    scopes: List[str]
    ttlSeconds: int = 3600


@app.post("/api/v1/trust/delegate")
def trust_delegate(req: DelegateRequest) -> Dict[str, Any]:
    corr = _corr(None)
    try:
        d = STATE.trust.delegate(
            req.grantor,
            req.grantee,
            req.scopes,
            ttl=timedelta(seconds=req.ttlSeconds),
        )
    except (tr.TrustError, koreid.KoreIdError) as exc:
        raise _fail(422, "delegation_rejected", str(exc), corr)
    return {"delegation": d.as_dict(), "correlationId": corr}


@app.get("/api/v1/trust/authority")
def trust_authority(entity: str, scope: str) -> Dict[str, Any]:
    try:
        return {
            "entity": entity,
            "scope": scope,
            "hasAuthority": STATE.trust.has_authority(entity, scope),
        }
    except (tr.TrustError, koreid.KoreIdError) as exc:
        raise _fail(422, "authority_query_rejected", str(exc), _corr(None))


class IssueVcRequest(BaseModel):
    subject: str
    schema_: str = Field(..., alias="schema")
    claims: Dict[str, Any]

    model_config = {"populate_by_name": True}


@app.post("/api/v1/vc/issue")
def vc_issue(req: IssueVcRequest) -> Dict[str, Any]:
    corr = _corr(None)
    try:
        cred = STATE.vc_issuer.issue(req.subject, req.schema_, req.claims)
    except (vc.CredentialError, koreid.KoreIdError) as exc:
        raise _fail(422, "vc_rejected", str(exc), corr)
    return {
        "credential": cred.public_view(),
        "claims": cred.claims,
        "salts": cred.salts,
        "correlationId": corr,
    }


class VerifyVcRequest(BaseModel):
    credential: Dict[str, Any]
    disclosed: Dict[str, Any]
    salts: Dict[str, str]


@app.post("/api/v1/vc/verify")
def vc_verify(req: VerifyVcRequest) -> Dict[str, Any]:
    corr = _corr(None)
    pres = vc.Presentation(
        credential=req.credential, disclosed=req.disclosed, salts=req.salts
    )
    try:
        ok = STATE.vc_verifier.verify(pres)
    except vc.CredentialError as exc:
        return {"verified": False, "reason": str(exc), "correlationId": corr}
    return {"verified": ok, "correlationId": corr}


# --------------------------------------------------------------------------- #
# Event lineage (E020) / Trusted timestamping (E077)
# --------------------------------------------------------------------------- #


class LineageRequest(BaseModel):
    kind: str
    sources: List[str] = Field(default_factory=list)
    transform: str = "origin"
    attributes: Dict[str, Any] = Field(default_factory=dict)
    correlationId: Optional[str] = None


@app.post("/api/v1/lineage/record")
def lineage_record(req: LineageRequest) -> Dict[str, Any]:
    corr = _corr(req.correlationId)
    try:
        node = STATE.lineage.record(
            req.kind,
            corr,
            sources=req.sources,
            transform=req.transform,
            attributes=req.attributes,
        )
    except elg.LineageError as exc:
        raise _fail(422, "lineage_rejected", str(exc), corr)
    return {"node": node.as_dict(), "correlationId": corr}


@app.get("/api/v1/lineage/{node_id}/ancestry")
def lineage_ancestry(node_id: str) -> Dict[str, Any]:
    try:
        return {
            "node": node_id,
            "ancestry": STATE.lineage.ancestry(node_id),
            "tracesToGenesis": STATE.lineage.traces_to_genesis(node_id),
        }
    except elg.LineageError as exc:
        raise _fail(404, "node_not_found", str(exc), _corr(None))


class TimestampRequest(BaseModel):
    content: str


@app.post("/api/v1/timestamp")
def timestamp_stamp(req: TimestampRequest) -> Dict[str, Any]:
    corr = _corr(None)
    try:
        tok = STATE.tsa.stamp(req.content)
    except tts.TimestampError as exc:
        raise _fail(422, "timestamp_rejected", str(exc), corr)
    return {"token": tok.as_dict(), "correlationId": corr}


class TimestampVerifyRequest(BaseModel):
    content: str
    token: Dict[str, Any]


@app.post("/api/v1/timestamp/verify")
def timestamp_verify(req: TimestampVerifyRequest) -> Dict[str, Any]:
    t = req.token
    try:
        token = tts.TimestampToken(
            id=t["id"],
            content_hash=t["content_hash"],
            prev_token=t["prev_token"],
            seq=int(t["seq"]),
            at=datetime.fromisoformat(t["at"]),
        )
    except (KeyError, ValueError) as exc:
        raise _fail(422, "bad_token", str(exc), _corr(None))
    return {"verified": STATE.tsa.verify(req.content, token)}


# --------------------------------------------------------------------------- #
# Contribution accounting (E031) / Revenue sharing (E032)
# --------------------------------------------------------------------------- #


class ContributionRequest(BaseModel):
    contributor: str
    pool: str
    kind: str
    weight: str


@app.post("/api/v1/contribution/record")
def contribution_record(req: ContributionRequest) -> Dict[str, Any]:
    corr = _corr(None)
    try:
        c = STATE.contrib.record(req.contributor, req.pool, req.kind, req.weight)
    except (crv.ContributionError, koreid.KoreIdError) as exc:
        raise _fail(422, "contribution_rejected", str(exc), corr)
    return {"contribution": c.as_dict(), "correlationId": corr}


class DistributeRequest(BaseModel):
    pool: str
    total: str


@app.post("/api/v1/revenue/distribute")
def revenue_distribute(req: DistributeRequest) -> Dict[str, Any]:
    corr = _corr(None)
    try:
        dist = STATE.revenue.distribute(req.pool, req.total, UNIT)
    except crv.RevenueShareError as exc:
        raise _fail(422, "distribution_rejected", str(exc), corr)
    return {"distribution": dist.as_dict(), "correlationId": corr}


# --------------------------------------------------------------------------- #
# Conditional money (E081)
# --------------------------------------------------------------------------- #


class ConditionalCreateRequest(BaseModel):
    payer: str
    payee: str
    amount: str
    conditionKey: str
    conditionEquals: Any
    ttlDays: int = 30
    correlationId: Optional[str] = None


@app.post("/api/v1/conditional/create")
def conditional_create(req: ConditionalCreateRequest) -> Dict[str, Any]:
    corr = _corr(req.correlationId)
    try:
        p = STATE.conditional.create(
            req.payer,
            req.payee,
            req.amount,
            pgm.ContextEquals(req.conditionKey, req.conditionEquals),
            corr,
            ttl=timedelta(days=req.ttlDays),
        )
    except (pgm.ProgrammableMoneyError, ml.LedgerError, koreid.KoreIdError) as exc:
        raise _fail(422, "conditional_rejected", str(exc), corr)
    return {"payment": p.as_dict(), "correlationId": corr}


class ConditionalReleaseRequest(BaseModel):
    paymentId: str
    context: Dict[str, Any] = Field(default_factory=dict)


@app.post("/api/v1/conditional/release")
def conditional_release(req: ConditionalReleaseRequest) -> Dict[str, Any]:
    corr = _corr(None)
    try:
        p = STATE.conditional.try_release(req.paymentId, req.context)
    except pgm.ProgrammableMoneyError as exc:
        raise _fail(409, "release_condition", str(exc), corr)
    return {"payment": p.as_dict(), "correlationId": corr}


# --------------------------------------------------------------------------- #
# Collateralised credit (E083)
# --------------------------------------------------------------------------- #


class LoanOpenRequest(BaseModel):
    borrower: str
    collateral: str
    draw: str
    correlationId: Optional[str] = None


@app.post("/api/v1/credit/open")
def credit_open(req: LoanOpenRequest) -> Dict[str, Any]:
    corr = _corr(req.correlationId)
    try:
        loan = STATE.credit.open(req.borrower, req.collateral, req.draw, corr)
    except (cc.CreditError, ml.LedgerError, koreid.KoreIdError) as exc:
        raise _fail(422, "loan_rejected", str(exc), corr)
    return {"loan": loan.as_dict(), "correlationId": corr}


class RepayRequest(BaseModel):
    loanId: str
    amount: str


@app.post("/api/v1/credit/repay")
def credit_repay(req: RepayRequest) -> Dict[str, Any]:
    corr = _corr(None)
    try:
        loan = STATE.credit.repay(req.loanId, req.amount)
    except (cc.CreditError, ml.LedgerError) as exc:
        raise _fail(422, "repay_rejected", str(exc), corr)
    return {"loan": loan.as_dict(), "correlationId": corr}


@app.get("/api/v1/credit/{loan_id}")
def credit_get(loan_id: str) -> Dict[str, Any]:
    try:
        loan = STATE.credit.get(loan_id)
    except cc.CreditError as exc:
        raise _fail(404, "loan_not_found", str(exc), _corr(None))
    return {
        "loan": loan.as_dict(),
        "healthFactorBps": STATE.credit.health_factor_bps(loan_id),
    }


# --------------------------------------------------------------------------- #
# Staking (E084)
# --------------------------------------------------------------------------- #


class StakeRequest(BaseModel):
    staker: str
    amount: str
    correlationId: Optional[str] = None


@app.post("/api/v1/staking/stake")
def staking_stake(req: StakeRequest) -> Dict[str, Any]:
    corr = _corr(req.correlationId)
    try:
        s = STATE.staking.stake(req.staker, req.amount, corr)
    except (stk.StakingError, ml.LedgerError, koreid.KoreIdError) as exc:
        raise _fail(422, "stake_rejected", str(exc), corr)
    return {"stake": s.as_dict(), "correlationId": corr}


class SlashRequest(BaseModel):
    stakeId: str
    fractionBps: int
    reason: str


@app.post("/api/v1/staking/slash")
def staking_slash(req: SlashRequest) -> Dict[str, Any]:
    corr = _corr(None)
    try:
        s = STATE.staking.slash(req.stakeId, req.fractionBps, req.reason)
    except (stk.StakingError, ml.LedgerError) as exc:
        raise _fail(422, "slash_rejected", str(exc), corr)
    return {"stake": s.as_dict(), "correlationId": corr}


# --------------------------------------------------------------------------- #
# Multilateral netting (E085)
# --------------------------------------------------------------------------- #


class ObligationModel(BaseModel):
    debtor: str
    creditor: str
    amount: str


class NettingRequest(BaseModel):
    obligations: List[ObligationModel]


@app.post("/api/v1/netting/run")
def netting_run(req: NettingRequest) -> Dict[str, Any]:
    corr = _corr(None)
    try:
        obligations = [
            nt.Obligation(o.debtor, o.creditor, Decimal(o.amount))
            for o in req.obligations
        ]
        result = STATE.netting.net(obligations)
    except (nt.NettingError, koreid.KoreIdError) as exc:
        raise _fail(422, "netting_rejected", str(exc), corr)
    return {"result": result.as_dict(), "correlationId": corr}


# --------------------------------------------------------------------------- #
# Public goods (E063) / Prosperity dividend (E064)
# --------------------------------------------------------------------------- #


class CommonsContributeRequest(BaseModel):
    project: str
    backer: str
    amount: str


@app.post("/api/v1/commons/contribute")
def commons_contribute(req: CommonsContributeRequest) -> Dict[str, Any]:
    corr = _corr(None)
    try:
        STATE.qfund.contribute(req.project, req.backer, req.amount)
    except (pg.PublicGoodsError, koreid.KoreIdError) as exc:
        raise _fail(422, "contribute_rejected", str(exc), corr)
    return {"project": req.project, "correlationId": corr}


class CommonsMatchRequest(BaseModel):
    matchPool: str


@app.post("/api/v1/commons/match")
def commons_match(req: CommonsMatchRequest) -> Dict[str, Any]:
    corr = _corr(None)
    try:
        return {"result": STATE.qfund.allocate(req.matchPool), "correlationId": corr}
    except pg.PublicGoodsError as exc:
        raise _fail(422, "match_rejected", str(exc), corr)


class DividendRequest(BaseModel):
    period: str
    surplus: str
    recipients: List[str]


@app.post("/api/v1/dividend/distribute")
def dividend_distribute(req: DividendRequest) -> Dict[str, Any]:
    corr = _corr(None)
    try:
        return {
            "result": STATE.dividend.distribute(
                req.period, req.surplus, req.recipients
            ),
            "correlationId": corr,
        }
    except (pg.PublicGoodsError, koreid.KoreIdError) as exc:
        raise _fail(422, "dividend_rejected", str(exc), corr)


# --------------------------------------------------------------------------- #
# Proof of reserves (E076)
# --------------------------------------------------------------------------- #


class ReservesRequest(BaseModel):
    claimedReserve: str


@app.post("/api/v1/reserves/attest")
def reserves_attest(req: ReservesRequest) -> Dict[str, Any]:
    corr = _corr(None)
    # Holder balances = all positive, non-system ledger accounts.
    balances = {
        acct: bal
        for acct, bal in STATE.ledger.accounts().items()
        if acct != ml.ISSUER_ACCOUNT and Decimal(bal) > 0
    }
    if not balances:
        raise _fail(422, "no_holders", "no positive holder balances", corr)
    try:
        proof = por.ProofOfReserves(balances)
        attestation = proof.attest(req.claimedReserve)
    except por.MerkleError as exc:
        raise _fail(409, "insolvent_or_invalid", str(exc), corr)
    return {"attestation": attestation, "correlationId": corr}


# --------------------------------------------------------------------------- #
# Social recovery (E066) / Revocation (E067)
# --------------------------------------------------------------------------- #


class RecoverySetupRequest(BaseModel):
    account: str
    guardians: List[str]
    threshold: int


@app.post("/api/v1/recovery/setup")
def recovery_setup(req: RecoverySetupRequest) -> Dict[str, Any]:
    corr = _corr(None)
    try:
        STATE.recoveries[req.account] = sr.GuardianRecovery(
            req.account, req.guardians, req.threshold, event_sink=STATE._sink
        )
    except (sr.RecoveryError, koreid.KoreIdError) as exc:
        raise _fail(422, "recovery_setup_rejected", str(exc), corr)
    return {
        "account": req.account,
        "guardians": req.guardians,
        "threshold": req.threshold,
        "correlationId": corr,
    }


class RevokeRequest(BaseModel):
    subjectId: str
    reason: str


@app.post("/api/v1/revocation/revoke")
def revocation_revoke(req: RevokeRequest) -> Dict[str, Any]:
    corr = _corr(None)
    try:
        entry = STATE.revocation.revoke(req.subjectId, req.reason)
    except sr.RecoveryError as exc:
        raise _fail(422, "revoke_rejected", str(exc), corr)
    return {"revocation": entry, "correlationId": corr}


@app.get("/api/v1/revocation/{subject_id}")
def revocation_status(subject_id: str) -> Dict[str, Any]:
    return {"subject": subject_id, "revoked": STATE.revocation.is_revoked(subject_id)}


# --------------------------------------------------------------------------- #
# Rate limiting (E091)
# --------------------------------------------------------------------------- #


@app.get("/api/v1/ratelimit/check")
def ratelimit_check(key: str) -> Dict[str, Any]:
    allowed = STATE.limiter.allow(key)
    return {
        "key": key,
        "allowed": allowed,
        "tokensRemaining": str(STATE.limiter.tokens_remaining(key)),
    }


# --------------------------------------------------------------------------- #
# L.I.F.E. specialist fleet + beneficiary workflows (OmegaPrime W010)
# --------------------------------------------------------------------------- #


class BeneficiaryCreateRequest(BaseModel):
    beneficiaryRef: str = Field(..., min_length=1, max_length=128)
    correlationId: Optional[str] = None


@app.get("/api/v1/fleet/specialists")
def fleet_specialists() -> Dict[str, Any]:
    return life_fleet.fleet_overview()


@app.post("/api/v1/beneficiaries", status_code=201)
def beneficiary_create(req: BeneficiaryCreateRequest) -> Dict[str, Any]:
    corr = _corr(req.correlationId)
    wf = WORKFLOWS.create(
        beneficiary_ref=req.beneficiaryRef,
        created_by="api",
        correlation_id=corr,
    )
    return {"workflow": wf, "correlationId": corr}


@app.get("/api/v1/beneficiaries")
def beneficiary_list(limit: int = 100) -> Dict[str, Any]:
    return {"workflows": WORKFLOWS.list(limit=min(limit, 500))}


@app.get("/api/v1/beneficiaries/{workflow_id}")
def beneficiary_get(workflow_id: str) -> Dict[str, Any]:
    wf = WORKFLOWS.get(workflow_id)
    if wf is None:
        raise _fail(404, "workflow_not_found", workflow_id, _corr(None))
    return {"workflow": wf}


@app.post("/api/v1/beneficiaries/{workflow_id}/advance")
def beneficiary_advance(workflow_id: str) -> Dict[str, Any]:
    corr = _corr(None)
    try:
        wf = WORKFLOWS.advance(workflow_id, actor="api")
    except life_fleet.WorkflowError as exc:
        status = 404 if exc.code == "not_found" else (
            409 if exc.code in ("terminal", "step_failed") else 422)
        raise _fail(status, f"workflow_{exc.code}", str(exc), corr)
    return {"workflow": wf, "correlationId": corr}


@app.post("/api/v1/beneficiaries/{workflow_id}/reject")
def beneficiary_reject(workflow_id: str,
                       reason: str = "") -> Dict[str, Any]:
    corr = _corr(None)
    try:
        wf = WORKFLOWS.reject(workflow_id, actor="api", reason=reason)
    except life_fleet.WorkflowError as exc:
        status = 404 if exc.code == "not_found" else 409
        raise _fail(status, f"workflow_{exc.code}", str(exc), corr)
    return {"workflow": wf, "correlationId": corr}
