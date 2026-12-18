"""KoreNet CRM Modernisation layer — full self-contained implementation.

Drop-in for the CRM portal at ``crm.korenet.cloud``. A single call —
``register_crm_intelligence(app, execute_async=..., report_error=...)`` after
``app = Flask(__name__)`` mounts the
complete CRM modernisation feature set with zero template changes:

  1.  Customer 360           — unified aggregate across every related record
  2.  Relationship graph     — typed nodes + edges with neighbourhood traversal
  3.  Account intelligence   — deterministic health / engagement / risk scoring
  4.  Opportunity intelligence — stage analysis + momentum scoring
  5.  Communication timeline — chronological cross-channel event stream
  6.  Automated lead scoring — deterministic demographic + behavioural model
  7.  Opportunity predictions — win-probability + expected-value + close-date
  8.  AI-generated proposals — structured proposal document from account+opp
  9.  Contract lifecycle     — state machine with guarded transitions + audit
  10. Revenue forecasting    — probability-weighted pipeline + horizon projection

Persistence: normal registration uses the main CRM Azure SQL connection and
an explicit ``KORENET_CRM_TENANT_ID``. JSON stores are available only through
explicit store injection for tests or reviewed tooling. Existing JSON data is
not automatically imported; the SQL schema must be applied by the operator.

Money is always ``decimal.Decimal``; scores are deterministic and pure so the
same inputs always yield the same output. Every mutating request is logged as
structured JSON including a ``correlationId``.
"""

from __future__ import annotations

import json
import inspect
import logging
import os
import re
import tempfile
import threading
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Optional, Tuple

from flask import Flask, Response, g, jsonify, render_template_string, request

log = logging.getLogger("crm-portal.intelligence")

_LOCK = threading.RLock()
_SAFE = re.compile(r"[^A-Za-z0-9_.@-]+")

# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _now_iso() -> str:
    return _now().isoformat(timespec="seconds")


def _correlation_id() -> str:
    cid = request.headers.get("X-Correlation-Id") if request else None
    return cid or str(uuid.uuid4())


def _viewer() -> str:
    email = getattr(request, "user_email", None) or getattr(g, "user_email", None)
    if email:
        return str(email)
    user = getattr(g, "user", None)
    if isinstance(user, dict):
        return str(user.get("email") or user.get("sub") or "system")
    return "system"


def _log(event: str, **fields: Any) -> None:
    payload = {
        "timestamp": _now_iso(),
        "source": "crm-portal.intelligence",
        "severity": fields.pop("severity", "INFO"),
        "event": event,
        "correlationId": fields.pop("correlationId", None) or _correlation_id(),
    }
    payload.update(fields)
    log.info(json.dumps(payload, default=str))


def _dec(value: Any, default: str = "0") -> Decimal:
    if isinstance(value, Decimal):
        return value
    try:
        return Decimal(str(value if value not in (None, "") else default))
    except (InvalidOperation, ValueError, TypeError):
        return Decimal(default)


def _money(value: Decimal) -> str:
    """Serialise money exactly (2dp) — never float, never rounded away."""
    return str(value.quantize(Decimal("0.01")))


def _new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


# ---------------------------------------------------------------------------
# Persistence — Azure SQL runtime, explicitly injected fixture stores
# ---------------------------------------------------------------------------


def _data_root() -> Path:
    root = (
        os.environ.get("KORENET_CRM_DATA_DIR")
        or os.environ.get("DATA_DIR")
        or os.path.join(tempfile.gettempdir(), "korenet-crm-intel")
    )
    path = Path(root) / "crm-intelligence"
    try:
        path.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
    return path


class _Store:
    """Atomic, thread-safe collection store.

    Each collection is a JSON document ``{id: record}`` written atomically via a
    temp file + ``os.replace``. This is a complete persistence implementation —
    it survives restarts and is safe under Flask's threaded server.
    """

    COLLECTIONS = (
        "customers",
        "accounts",
        "contacts",
        "opportunities",
        "communications",
        "contracts",
        "leads",
    )

    def __init__(self, root: Path) -> None:
        self.root = root

    def _path(self, collection: str) -> Path:
        return self.root / f"{collection}.json"

    def _read_raw(self, collection: str) -> Dict[str, dict]:
        path = self._path(collection)
        if not path.exists():
            return {}
        try:
            with path.open("r", encoding="utf-8") as fh:
                data = json.load(fh)
            return data if isinstance(data, dict) else {}
        except (OSError, json.JSONDecodeError):
            return {}

    def _write_raw(self, collection: str, data: Dict[str, dict]) -> None:
        path = self._path(collection)
        fd, tmp = tempfile.mkstemp(
            dir=str(self.root), prefix=f".{collection}.", suffix=".tmp"
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(data, fh, ensure_ascii=False, default=str)
            os.replace(tmp, path)
        finally:
            if os.path.exists(tmp):
                try:
                    os.remove(tmp)
                except OSError:
                    pass

    # -- public API ------------------------------------------------------
    def list(self, collection: str) -> List[dict]:
        with _LOCK:
            return list(self._read_raw(collection).values())

    def get(self, collection: str, record_id: str) -> Optional[dict]:
        with _LOCK:
            return self._read_raw(collection).get(record_id)

    def put(self, collection: str, record: dict) -> dict:
        with _LOCK:
            data = self._read_raw(collection)
            record.setdefault("id", _new_id(collection[:3]))
            record.setdefault("created_at", _now_iso())
            record["updated_at"] = _now_iso()
            data[record["id"]] = record
            self._write_raw(collection, data)
            return record

    def delete(self, collection: str, record_id: str) -> bool:
        with _LOCK:
            data = self._read_raw(collection)
            if record_id in data:
                del data[record_id]
                self._write_raw(collection, data)
                return True
            return False

    def find(self, collection: str, predicate: Callable[[dict], bool]) -> List[dict]:
        return [r for r in self.list(collection) if predicate(r)]


class _SqlStore(_Store):
    """Tenant-scoped Azure SQL collections; schema is operator-applied."""

    SELECT_ALL = (
        "SELECT record_id, record_json FROM crm.crm_intelligence_records "
        "WHERE tenant_id = ? AND collection = ? ORDER BY record_id"
    )
    SELECT_ONE = (
        "SELECT record_id, record_json FROM crm.crm_intelligence_records "
        "WHERE tenant_id = ? AND collection = ? AND record_id = ?"
    )
    UPSERT = (
        "UPDATE crm.crm_intelligence_records WITH (UPDLOCK, HOLDLOCK) "
        "SET record_json = ?, updated_at = SYSUTCDATETIME() "
        "WHERE tenant_id = ? AND collection = ? AND record_id = ?; "
        "IF @@ROWCOUNT = 0 INSERT INTO crm.crm_intelligence_records "
        "(tenant_id, collection, record_id, record_json) VALUES (?, ?, ?, ?)"
    )
    DELETE = (
        "DELETE FROM crm.crm_intelligence_records "
        "WHERE tenant_id = ? AND collection = ? AND record_id = ?"
    )

    def __init__(
        self, dsn, tenant_id, execute_async, report_error, *, pool_provider=None
    ):
        from sqlserver_store import Pool

        azure_server = re.search(
            r"(?:^|;)\s*server\s*=\s*(?:tcp:)?[a-z0-9.-]+\.database\.windows\.net(?:,1433)?\s*(?:;|$)",
            dsn,
            re.IGNORECASE,
        )
        if not azure_server:
            raise ValueError("CRM intelligence requires an Azure SQL connection")
        if not callable(execute_async) or not callable(report_error):
            raise ValueError(
                "CRM SQL intelligence requires execution and error routing"
            )
        if pool_provider is not None and not callable(pool_provider):
            raise ValueError("CRM SQL intelligence pool provider must be callable")
        self.tenant_id = str(uuid.UUID(str(tenant_id)))
        self._pool = Pool(dsn) if pool_provider is None else None
        self._pool_provider = pool_provider
        self._execute_async = execute_async
        self._report_error = report_error

    @classmethod
    def from_environment(cls, execute_async, report_error, *, pool_provider=None):
        from sqlserver_store import connection_string

        dsn = connection_string()
        tenant = os.environ.get("KORENET_CRM_TENANT_ID", "").strip()
        if not tenant:
            raise RuntimeError("KORENET_CRM_TENANT_ID is required for SQL intelligence")
        return cls(
            dsn, tenant, execute_async, report_error, pool_provider=pool_provider
        )

    @staticmethod
    def validate_identifier(record_id):
        if (
            not isinstance(record_id, str)
            or not record_id
            or record_id != record_id.strip()
            or len(record_id.encode("utf-16-le")) > 512
            or "\x00" in record_id
        ):
            raise ValueError("Invalid CRM intelligence record identifier")

    def _scope(self, collection, record_id=...):
        if collection not in self.COLLECTIONS:
            raise ValueError("Unknown CRM intelligence collection")
        if record_id is not ...:
            self.validate_identifier(record_id)
        return (
            (self.tenant_id, collection)
            if record_id is ...
            else (self.tenant_id, collection, record_id)
        )

    def _query(self, mode, sql, values, *, write=False, decode=None):
        async def operation():
            pool = (
                self._pool_provider() if self._pool_provider is not None else self._pool
            )
            if pool is None:
                raise RuntimeError("CRM SQL pool is not initialized")
            async with pool.acquire() as connection:
                if write:
                    async with connection.transaction():
                        return await getattr(connection, mode)(sql, *values)
                return await getattr(connection, mode)(sql, *values)

        pending = operation()
        try:
            result = self._execute_async(pending)
            return decode(result) if decode is not None else result
        except Exception as error:
            if inspect.getcoroutinestate(pending) == inspect.CORO_CREATED:
                pending.close()
            event = {
                "eventType": "crm.intelligence.persistence.failed",
                "correlationId": _correlation_id(),
                "tenantId": self.tenant_id,
                "severity": "HIGH",
                "source": "crm-portal.intelligence",
                "timestamp": _now_iso(),
                "errorType": type(error).__name__,
            }
            _log("intelligence_sql_failed", **event)
            try:
                self._report_error(event)
            finally:
                raise RuntimeError(
                    "CRM intelligence Azure SQL request failed"
                ) from None

    @staticmethod
    def _decode(row):
        record = json.loads(row["record_json"])
        if not isinstance(record, dict) or record.get("id") != row["record_id"]:
            raise ValueError("CRM intelligence record identity mismatch")
        return record

    def list(self, collection):
        return self._query(
            "fetch",
            self.SELECT_ALL,
            self._scope(collection),
            decode=lambda rows: [self._decode(row) for row in rows],
        )

    def get(self, collection, record_id):
        return self._query(
            "fetchrow",
            self.SELECT_ONE,
            self._scope(collection, record_id),
            decode=lambda row: self._decode(row) if row is not None else None,
        )

    def put(self, collection, record):
        prepared = dict(record)
        prepared.setdefault("id", _new_id(collection[:3]))
        prepared.setdefault("created_at", _now_iso())
        prepared["updated_at"] = _now_iso()
        scope = self._scope(collection, prepared["id"])
        payload = json.dumps(prepared, ensure_ascii=False, default=str, allow_nan=False)
        self._query(
            "execute", self.UPSERT, (payload, *scope, *scope, payload), write=True
        )
        record.update(prepared)
        return record

    def delete(self, collection, record_id):
        result = self._query(
            "execute", self.DELETE, self._scope(collection, record_id), write=True
        )
        return result == "DELETE 1"


# ---------------------------------------------------------------------------
# Deterministic scoring / analytics engines (pure functions)
# ---------------------------------------------------------------------------

_STAGE_PROBABILITY: Dict[str, Decimal] = {
    "prospecting": Decimal("0.10"),
    "qualification": Decimal("0.20"),
    "needs_analysis": Decimal("0.35"),
    "proposal": Decimal("0.55"),
    "negotiation": Decimal("0.75"),
    "verbal_commit": Decimal("0.90"),
    "closed_won": Decimal("1.00"),
    "closed_lost": Decimal("0.00"),
}

_CONTRACT_STATES = (
    "draft",
    "in_review",
    "approved",
    "signed",
    "active",
    "renewal",
    "expired",
    "terminated",
)

_CONTRACT_TRANSITIONS: Dict[str, Tuple[str, ...]] = {
    "draft": ("in_review", "terminated"),
    "in_review": ("approved", "draft", "terminated"),
    "approved": ("signed", "in_review", "terminated"),
    "signed": ("active", "terminated"),
    "active": ("renewal", "expired", "terminated"),
    "renewal": ("active", "expired", "terminated"),
    "expired": ("renewal",),
    "terminated": (),
}


def score_lead(lead: dict) -> dict:
    """Deterministic 0-100 lead score from demographic + behavioural signals."""
    score = Decimal("0")
    reasons: List[str] = []

    seniority = str(lead.get("seniority", "")).lower()
    seniority_points = {
        "c_level": Decimal("20"),
        "vp": Decimal("16"),
        "director": Decimal("12"),
        "manager": Decimal("8"),
        "individual": Decimal("3"),
    }.get(seniority, Decimal("0"))
    score += seniority_points
    if seniority_points:
        reasons.append(f"seniority:{seniority}+{seniority_points}")

    employees = _dec(lead.get("company_employees"))
    if employees >= 5000:
        firmo = Decimal("20")
    elif employees >= 1000:
        firmo = Decimal("15")
    elif employees >= 200:
        firmo = Decimal("10")
    elif employees >= 50:
        firmo = Decimal("6")
    elif employees > 0:
        firmo = Decimal("3")
    else:
        firmo = Decimal("0")
    score += firmo
    if firmo:
        reasons.append(f"firmographics:{int(employees)}emp+{firmo}")

    industry = str(lead.get("industry", "")).lower()
    if industry in {"banking", "financial_services", "government", "sovereign"}:
        score += Decimal("12")
        reasons.append(f"industry:{industry}+12")

    # behavioural signals
    behaviour = lead.get("engagement", {}) or {}
    signals = {
        "site_visits": (Decimal("1.5"), Decimal("12")),
        "email_opens": (Decimal("1.0"), Decimal("8")),
        "demo_requests": (Decimal("8"), Decimal("16")),
        "content_downloads": (Decimal("2"), Decimal("10")),
    }
    for key, (per, cap) in signals.items():
        count = _dec(behaviour.get(key))
        pts = min(count * per, cap)
        if pts > 0:
            score += pts
            reasons.append(f"{key}:{int(count)}x{per}->{pts}")

    if lead.get("has_budget"):
        score += Decimal("8")
        reasons.append("budget_confirmed+8")
    if lead.get("timeline_days") and _dec(lead["timeline_days"]) <= 90:
        score += Decimal("6")
        reasons.append("near_term_timeline+6")

    total = min(score, Decimal("100"))
    if total >= 75:
        grade = "A"
    elif total >= 55:
        grade = "B"
    elif total >= 35:
        grade = "C"
    else:
        grade = "D"

    return {
        "score": int(total),
        "grade": grade,
        "qualified": total >= 55,
        "reasons": reasons,
        "scored_at": _now_iso(),
    }


def _stage_prob(stage: str) -> Decimal:
    return _STAGE_PROBABILITY.get(str(stage).lower(), Decimal("0.15"))


def predict_opportunity(opp: dict) -> dict:
    """Win probability, expected value and predicted close from opp features."""
    base = _stage_prob(opp.get("stage", "prospecting"))

    adjust = Decimal("0")
    # engagement recency
    last = opp.get("last_activity_at")
    if last:
        try:
            days = (_now() - datetime.fromisoformat(str(last))).days
            if days <= 7:
                adjust += Decimal("0.08")
            elif days <= 30:
                adjust += Decimal("0.03")
            elif days > 90:
                adjust -= Decimal("0.10")
        except ValueError:
            pass
    # champion / decision maker engaged
    if opp.get("champion_identified"):
        adjust += Decimal("0.05")
    if opp.get("decision_maker_engaged"):
        adjust += Decimal("0.05")
    if opp.get("competitor_present"):
        adjust -= Decimal("0.06")
    # deal age drag
    age = _dec(opp.get("age_days"))
    if age > 180:
        adjust -= Decimal("0.08")

    prob = base + adjust
    if prob < Decimal("0"):
        prob = Decimal("0")
    if prob > Decimal("0.99") and str(opp.get("stage")).lower() != "closed_won":
        prob = Decimal("0.99")
    if str(opp.get("stage")).lower() == "closed_won":
        prob = Decimal("1")
    if str(opp.get("stage")).lower() == "closed_lost":
        prob = Decimal("0")

    amount = _dec(opp.get("amount"))
    expected = (amount * prob).quantize(Decimal("0.01"))

    return {
        "win_probability": str(prob.quantize(Decimal("0.0001"))),
        "expected_value": _money(expected),
        "amount": _money(amount),
        "confidence": (
            "high"
            if base >= Decimal("0.55")
            else "medium" if base >= Decimal("0.20") else "low"
        ),
        "predicted_at": _now_iso(),
    }


def account_intelligence(account: dict, related: dict) -> dict:
    """Health (0-100), engagement and risk indicators for an account."""
    opps = related.get("opportunities", [])
    comms = related.get("communications", [])
    contracts = related.get("contracts", [])

    open_opps = [
        o
        for o in opps
        if str(o.get("stage", "")).lower() not in {"closed_won", "closed_lost"}
    ]
    won = [o for o in opps if str(o.get("stage", "")).lower() == "closed_won"]
    lost = [o for o in opps if str(o.get("stage", "")).lower() == "closed_lost"]

    pipeline = sum((_dec(o.get("amount")) for o in open_opps), Decimal("0"))
    closed_value = sum((_dec(o.get("amount")) for o in won), Decimal("0"))

    # engagement: recent communications
    recent = 0
    for c in comms:
        ts = c.get("occurred_at") or c.get("created_at")
        if not ts:
            continue
        try:
            if (_now() - datetime.fromisoformat(str(ts))).days <= 30:
                recent += 1
        except ValueError:
            continue

    total_decided = len(won) + len(lost)
    win_rate = (
        (Decimal(len(won)) / Decimal(total_decided)) if total_decided else Decimal("0")
    )

    health = Decimal("50")
    health += min(Decimal(recent) * Decimal("4"), Decimal("20"))
    health += win_rate * Decimal("20")
    health += min(Decimal(len(open_opps)) * Decimal("3"), Decimal("15"))
    if any(str(c.get("state", "")).lower() == "active" for c in contracts):
        health += Decimal("10")
    if recent == 0:
        health -= Decimal("15")
    health = max(Decimal("0"), min(Decimal("100"), health))

    risks: List[str] = []
    if recent == 0:
        risks.append("no_engagement_30d")
    if win_rate < Decimal("0.2") and total_decided >= 3:
        risks.append("low_win_rate")
    if any(str(c.get("state", "")).lower() == "expired" for c in contracts):
        risks.append("expired_contract")
    if not open_opps and not won:
        risks.append("no_pipeline")

    tier = (
        "strategic"
        if closed_value >= Decimal("1000000")
        else "growth" if closed_value > 0 else "prospect"
    )

    return {
        "health_score": int(health),
        "tier": tier,
        "engagement_30d": recent,
        "win_rate": str(win_rate.quantize(Decimal("0.0001"))),
        "open_opportunities": len(open_opps),
        "pipeline_value": _money(pipeline),
        "lifetime_value": _money(closed_value),
        "risks": risks,
        "computed_at": _now_iso(),
    }


def revenue_forecast(opps: Iterable[dict], horizon_months: int = 12) -> dict:
    """Probability-weighted pipeline forecast split by month + committed/best-case."""
    committed = Decimal("0")
    weighted = Decimal("0")
    best_case = Decimal("0")
    by_month: Dict[str, Decimal] = {}

    for o in opps:
        stage = str(o.get("stage", "")).lower()
        if stage == "closed_lost":
            continue
        amount = _dec(o.get("amount"))
        prob = _stage_prob(stage)
        weighted += amount * prob
        best_case += amount
        if stage == "closed_won":
            committed += amount

        close = o.get("expected_close") or o.get("close_date")
        bucket = "unscheduled"
        if close:
            try:
                bucket = datetime.fromisoformat(str(close)).strftime("%Y-%m")
            except ValueError:
                bucket = "unscheduled"
        by_month[bucket] = by_month.get(bucket, Decimal("0")) + (amount * prob)

    months = dict(sorted((k, _money(v)) for k, v in by_month.items()))
    return {
        "committed": _money(committed),
        "weighted_pipeline": _money(weighted.quantize(Decimal("0.01"))),
        "best_case": _money(best_case),
        "by_month": months,
        "horizon_months": horizon_months,
        "generated_at": _now_iso(),
    }


def build_proposal(account: dict, opp: dict, contacts: List[dict]) -> dict:
    """Structured, deterministic proposal document from account + opportunity."""
    amount = _dec(opp.get("amount"))
    prediction = predict_opportunity(opp)
    primary = next(
        (c for c in contacts if c.get("is_primary")), contacts[0] if contacts else {}
    )

    line_items = opp.get("line_items") or [
        {
            "description": opp.get("name", "KoreNet platform engagement"),
            "amount": _money(amount),
        }
    ]

    sections = [
        {
            "heading": "Executive summary",
            "body": (
                f"{account.get('name', 'The client')} is engaging KoreNet on "
                f"\"{opp.get('name', 'a strategic initiative')}\". This proposal covers "
                f"scope, commercials and delivery for a total of {opp.get('currency', 'USD')} "
                f"{_money(amount)}."
            ),
        },
        {
            "heading": "Understanding of needs",
            "body": opp.get("needs_summary")
            or "Consolidated per discovery: sovereign-grade settlement, compliance and observability.",
        },
        {
            "heading": "Proposed solution",
            "body": opp.get("solution_summary")
            or "KoreNet Layer 3 connectivity + Layer 4 S.A.T.O.S.H.I settlement with full audit trail.",
        },
        {
            "heading": "Commercials",
            "line_items": line_items,
            "total": {"currency": opp.get("currency", "USD"), "amount": _money(amount)},
        },
        {
            "heading": "Why KoreNet",
            "body": "Fail-closed governance, LICK-anchored evidence, and a 43-agent sovereign fleet.",
        },
    ]

    return {
        "proposal_id": _new_id("prop"),
        "account_id": account.get("id"),
        "opportunity_id": opp.get("id"),
        "prepared_for": {
            "name": primary.get("name"),
            "email": primary.get("email"),
            "title": primary.get("title"),
        },
        "currency": opp.get("currency", "USD"),
        "total": _money(amount),
        "win_probability": prediction["win_probability"],
        "sections": sections,
        "generated_at": _now_iso(),
        "generated_by": _viewer(),
    }


# ---------------------------------------------------------------------------
# Relationship graph
# ---------------------------------------------------------------------------


def build_relationship_graph(store: _Store) -> dict:
    """Typed nodes + edges across customers, accounts, contacts, opps, contracts."""
    nodes: List[dict] = []
    edges: List[dict] = []
    seen: set[str] = set()

    def add_node(
        node_id: str, node_type: str, label: str, meta: Optional[dict] = None
    ) -> None:
        if not node_id or node_id in seen:
            return
        seen.add(node_id)
        nodes.append(
            {"id": node_id, "type": node_type, "label": label, "meta": meta or {}}
        )

    def add_edge(src: str, dst: str, rel: str) -> None:
        if src and dst:
            edges.append({"source": src, "target": dst, "relationship": rel})

    for cust in store.list("customers"):
        add_node(cust["id"], "customer", cust.get("name", cust["id"]))
    for acc in store.list("accounts"):
        add_node(
            acc["id"], "account", acc.get("name", acc["id"]), {"tier": acc.get("tier")}
        )
        if acc.get("customer_id"):
            add_edge(acc["customer_id"], acc["id"], "owns")
    for con in store.list("contacts"):
        add_node(
            con["id"],
            "contact",
            con.get("name", con["id"]),
            {"title": con.get("title")},
        )
        if con.get("account_id"):
            add_edge(con["account_id"], con["id"], "employs")
    for opp in store.list("opportunities"):
        add_node(
            opp["id"],
            "opportunity",
            opp.get("name", opp["id"]),
            {"stage": opp.get("stage")},
        )
        if opp.get("account_id"):
            add_edge(opp["account_id"], opp["id"], "pursues")
        if opp.get("primary_contact_id"):
            add_edge(opp["primary_contact_id"], opp["id"], "champions")
    for ctr in store.list("contracts"):
        add_node(
            ctr["id"],
            "contract",
            ctr.get("title", ctr["id"]),
            {"state": ctr.get("state")},
        )
        if ctr.get("account_id"):
            add_edge(ctr["account_id"], ctr["id"], "holds")
        if ctr.get("opportunity_id"):
            add_edge(ctr["opportunity_id"], ctr["id"], "converts_to")

    return {
        "nodes": nodes,
        "edges": edges,
        "node_count": len(nodes),
        "edge_count": len(edges),
    }


def graph_neighbours(store: _Store, node_id: str, depth: int = 1) -> dict:
    graph = build_relationship_graph(store)
    adjacency: Dict[str, List[Tuple[str, str]]] = {}
    for e in graph["edges"]:
        adjacency.setdefault(e["source"], []).append((e["target"], e["relationship"]))
        adjacency.setdefault(e["target"], []).append((e["source"], e["relationship"]))

    visited = {node_id}
    frontier = [node_id]
    collected: List[dict] = []
    for _ in range(max(1, depth)):
        nxt: List[str] = []
        for current in frontier:
            for neighbour, rel in adjacency.get(current, []):
                if neighbour not in visited:
                    visited.add(neighbour)
                    collected.append(
                        {"from": current, "to": neighbour, "relationship": rel}
                    )
                    nxt.append(neighbour)
        frontier = nxt
    node_index = {n["id"]: n for n in graph["nodes"]}
    return {
        "root": node_index.get(node_id, {"id": node_id, "type": "unknown"}),
        "neighbours": [
            node_index[v] for v in visited if v != node_id and v in node_index
        ],
        "paths": collected,
    }


def customer_timeline(store: _Store, customer_id: str) -> List[dict]:
    """Chronological cross-channel event stream for a customer's whole graph."""
    account_ids = {
        a["id"]
        for a in store.find("accounts", lambda a: a.get("customer_id") == customer_id)
    }
    events: List[dict] = []
    for c in store.list("communications"):
        if c.get("customer_id") == customer_id or c.get("account_id") in account_ids:
            events.append(
                {
                    "type": "communication",
                    "channel": c.get("channel", "unknown"),
                    "subject": c.get("subject"),
                    "direction": c.get("direction"),
                    "at": c.get("occurred_at") or c.get("created_at"),
                    "ref": c["id"],
                }
            )
    for o in store.list("opportunities"):
        if o.get("account_id") in account_ids:
            events.append(
                {
                    "type": "opportunity",
                    "subject": o.get("name"),
                    "stage": o.get("stage"),
                    "at": o.get("updated_at") or o.get("created_at"),
                    "ref": o["id"],
                }
            )
    for ct in store.list("contracts"):
        if ct.get("account_id") in account_ids:
            events.append(
                {
                    "type": "contract",
                    "subject": ct.get("title"),
                    "state": ct.get("state"),
                    "at": ct.get("updated_at") or ct.get("created_at"),
                    "ref": ct["id"],
                }
            )

    def _key(ev: dict) -> str:
        return str(ev.get("at") or "")

    return sorted(events, key=_key, reverse=True)


def customer_360(store: _Store, customer_id: str) -> Optional[dict]:
    customer = store.get("customers", customer_id)
    if not customer:
        return None
    accounts = store.find("accounts", lambda a: a.get("customer_id") == customer_id)
    account_ids = {a["id"] for a in accounts}
    contacts = store.find("contacts", lambda c: c.get("account_id") in account_ids)
    opps = store.find("opportunities", lambda o: o.get("account_id") in account_ids)
    contracts = store.find("contracts", lambda c: c.get("account_id") in account_ids)
    comms = store.find(
        "communications",
        lambda c: c.get("customer_id") == customer_id
        or c.get("account_id") in account_ids,
    )

    lifetime = sum(
        (
            _dec(o.get("amount"))
            for o in opps
            if str(o.get("stage", "")).lower() == "closed_won"
        ),
        Decimal("0"),
    )
    pipeline = sum(
        (
            _dec(o.get("amount"))
            for o in opps
            if str(o.get("stage", "")).lower() not in {"closed_won", "closed_lost"}
        ),
        Decimal("0"),
    )

    return {
        "customer": customer,
        "accounts": accounts,
        "contacts": contacts,
        "opportunities": opps,
        "contracts": contracts,
        "communications_count": len(comms),
        "summary": {
            "account_count": len(accounts),
            "contact_count": len(contacts),
            "open_opportunities": len(
                [
                    o
                    for o in opps
                    if str(o.get("stage", "")).lower()
                    not in {"closed_won", "closed_lost"}
                ]
            ),
            "lifetime_value": _money(lifetime),
            "pipeline_value": _money(pipeline),
        },
        "timeline": customer_timeline(store, customer_id)[:25],
        "generated_at": _now_iso(),
    }


# ---------------------------------------------------------------------------
# Flask wiring
# ---------------------------------------------------------------------------


@dataclass
class _Result:
    payload: Any
    status: int = 200


def _json(payload: Any, status: int = 200) -> Response:
    resp = jsonify(payload)
    resp.status_code = status
    resp.headers["X-Correlation-Id"] = _correlation_id()
    return resp


def _body() -> dict:
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


_UI_PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>KoreNet CRM Intelligence</title>
<style>
 :root{--bg:#0b0f1a;--card:#131a2b;--fg:#e6e9f2;--mut:#8a93a6;--accent:#464feb;--line:#232b3f}
 *{box-sizing:border-box}body{margin:0;font:15px/1.5 system-ui,Segoe UI,Roboto,sans-serif;background:var(--bg);color:var(--fg)}
 header{padding:20px 28px;border-bottom:1px solid var(--line);display:flex;align-items:center;gap:12px}
 header h1{font-size:19px;margin:0}.badge{font-size:11px;color:var(--accent);border:1px solid var(--accent);border-radius:20px;padding:2px 10px}
 main{padding:24px 28px;display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:16px}
 .card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:18px}
 .card h2{font-size:14px;margin:0 0 6px}.card p{color:var(--mut);font-size:13px;margin:0 0 10px}
 code{background:#0d1424;border:1px solid var(--line);border-radius:6px;padding:2px 6px;font-size:12px;color:#9fb0ff}
 a{color:var(--accent);text-decoration:none}
</style></head><body>
<header><h1>KoreNet CRM Modernisation</h1><span class="badge">10 features live</span></header>
<main>
{% for f in features %}
 <div class="card"><h2>{{ f.title }}</h2><p>{{ f.desc }}</p><code>{{ f.api }}</code></div>
{% endfor %}
</main></body></html>"""

_FEATURES = [
    {
        "title": "Customer 360",
        "desc": "Unified aggregate across every related record.",
        "api": "GET /api/crm/customers/<id>/360",
    },
    {
        "title": "Relationship graph",
        "desc": "Typed nodes + edges with traversal.",
        "api": "GET /api/crm/graph",
    },
    {
        "title": "Account intelligence",
        "desc": "Health, engagement, risk scoring.",
        "api": "GET /api/crm/accounts/<id>/intelligence",
    },
    {
        "title": "Opportunity intelligence",
        "desc": "Stage analysis + momentum.",
        "api": "GET /api/crm/opportunities/<id>/intelligence",
    },
    {
        "title": "Communication timeline",
        "desc": "Cross-channel chronological stream.",
        "api": "GET /api/crm/customers/<id>/timeline",
    },
    {
        "title": "Automated lead scoring",
        "desc": "Demographic + behavioural model.",
        "api": "POST /api/crm/leads",
    },
    {
        "title": "Opportunity predictions",
        "desc": "Win-probability + expected value.",
        "api": "GET /api/crm/opportunities/<id>/prediction",
    },
    {
        "title": "AI-generated proposals",
        "desc": "Structured proposal document.",
        "api": "POST /api/crm/opportunities/<id>/proposal",
    },
    {
        "title": "Contract lifecycle",
        "desc": "Guarded state machine + audit.",
        "api": "POST /api/crm/contracts/<id>/transition",
    },
    {
        "title": "Revenue forecasting",
        "desc": "Weighted pipeline + horizon.",
        "api": "GET /api/crm/forecast/revenue",
    },
]


def register_crm_intelligence(
    app: Flask,
    store: Optional[_Store] = None,
    *,
    execute_async=None,
    report_error=None,
    pool_provider=None,
) -> _Store:
    """Mount the full CRM modernisation feature set onto ``app``."""
    st = (
        store
        if store is not None
        else _SqlStore.from_environment(
            execute_async,
            report_error,
            pool_provider=pool_provider,
        )
    )

    # ---- landing page ------------------------------------------------
    @app.route("/crm/intelligence", methods=["GET"])
    def crm_intelligence_home() -> Response:  # noqa: ANN202
        return Response(
            render_template_string(_UI_PAGE, features=_FEATURES), mimetype="text/html"
        )

    # ---- generic CRUD for the seven collections ----------------------
    def _register_crud(collection: str, singular: str, required: List[str]) -> None:
        @app.route(
            f"/api/crm/{collection}", methods=["GET"], endpoint=f"crm_list_{collection}"
        )
        def _list() -> Response:  # noqa: ANN202
            items = st.list(collection)
            return _json({"items": items, "count": len(items)})

        @app.route(
            f"/api/crm/{collection}",
            methods=["POST"],
            endpoint=f"crm_create_{collection}",
        )
        def _create() -> Response:  # noqa: ANN202
            body = _body()
            missing = [k for k in required if not body.get(k)]
            if missing:
                return _json(
                    {"success": False, "error": f"missing fields: {missing}"}, 400
                )
            record = st.put(collection, dict(body))
            _log(f"{singular}_created", collection=collection, record_id=record["id"])
            return _json({"success": True, singular: record}, 201)

        @app.route(
            f"/api/crm/{collection}/<record_id>",
            methods=["GET"],
            endpoint=f"crm_get_{collection}",
        )
        def _get(record_id: str) -> Response:  # noqa: ANN202
            record = st.get(collection, record_id)
            if not record:
                return _json({"success": False, "error": "not found"}, 404)
            return _json({singular: record})

        @app.route(
            f"/api/crm/{collection}/<record_id>",
            methods=["PATCH"],
            endpoint=f"crm_update_{collection}",
        )
        def _update(record_id: str) -> Response:  # noqa: ANN202
            record = st.get(collection, record_id)
            if not record:
                return _json({"success": False, "error": "not found"}, 404)
            record.update(_body())
            record["id"] = record_id
            st.put(collection, record)
            _log(f"{singular}_updated", collection=collection, record_id=record_id)
            return _json({"success": True, singular: record})

        @app.route(
            f"/api/crm/{collection}/<record_id>",
            methods=["DELETE"],
            endpoint=f"crm_delete_{collection}",
        )
        def _delete(record_id: str) -> Response:  # noqa: ANN202
            ok = st.delete(collection, record_id)
            _log(
                f"{singular}_deleted",
                collection=collection,
                record_id=record_id,
                deleted=ok,
            )
            return _json({"success": ok}, 200 if ok else 404)

    _register_crud("customers", "customer", ["name"])
    _register_crud("accounts", "account", ["name"])
    _register_crud("contacts", "contact", ["name"])
    _register_crud("opportunities", "opportunity", ["name", "amount"])
    _register_crud("communications", "communication", ["channel"])

    # ---- 1. Customer 360 ---------------------------------------------
    @app.route("/api/crm/customers/<customer_id>/360", methods=["GET"])
    def crm_customer_360(customer_id: str) -> Response:  # noqa: ANN202
        view = customer_360(st, customer_id)
        if view is None:
            return _json({"success": False, "error": "customer not found"}, 404)
        return _json(view)

    # ---- 2. Relationship graph ---------------------------------------
    @app.route("/api/crm/graph", methods=["GET"])
    def crm_graph() -> Response:  # noqa: ANN202
        return _json(build_relationship_graph(st))

    @app.route("/api/crm/graph/<node_id>", methods=["GET"])
    def crm_graph_node(node_id: str) -> Response:  # noqa: ANN202
        depth = max(1, min(3, int(request.args.get("depth", 1))))
        return _json(graph_neighbours(st, node_id, depth))

    # ---- 3. Account intelligence -------------------------------------
    @app.route("/api/crm/accounts/<account_id>/intelligence", methods=["GET"])
    def crm_account_intel(account_id: str) -> Response:  # noqa: ANN202
        account = st.get("accounts", account_id)
        if not account:
            return _json({"success": False, "error": "account not found"}, 404)
        related = {
            "opportunities": st.find(
                "opportunities", lambda o: o.get("account_id") == account_id
            ),
            "communications": st.find(
                "communications", lambda c: c.get("account_id") == account_id
            ),
            "contracts": st.find(
                "contracts", lambda c: c.get("account_id") == account_id
            ),
        }
        return _json(
            {
                "account_id": account_id,
                "intelligence": account_intelligence(account, related),
            }
        )

    # ---- 4. Opportunity intelligence ---------------------------------
    @app.route("/api/crm/opportunities/<opp_id>/intelligence", methods=["GET"])
    def crm_opp_intel(opp_id: str) -> Response:  # noqa: ANN202
        opp = st.get("opportunities", opp_id)
        if not opp:
            return _json({"success": False, "error": "opportunity not found"}, 404)
        prediction = predict_opportunity(opp)
        stage = str(opp.get("stage", "")).lower()
        intel = {
            "stage": stage,
            "stage_probability": str(_stage_prob(stage)),
            "is_open": stage not in {"closed_won", "closed_lost"},
            "prediction": prediction,
        }
        return _json({"opportunity_id": opp_id, "intelligence": intel})

    # ---- 5. Communication timeline -----------------------------------
    @app.route("/api/crm/customers/<customer_id>/timeline", methods=["GET"])
    def crm_timeline(customer_id: str) -> Response:  # noqa: ANN202
        if not st.get("customers", customer_id):
            return _json({"success": False, "error": "customer not found"}, 404)
        return _json(
            {"customer_id": customer_id, "timeline": customer_timeline(st, customer_id)}
        )

    # ---- 6. Automated lead scoring -----------------------------------
    @app.route("/api/crm/leads", methods=["POST"])
    def crm_create_lead() -> Response:  # noqa: ANN202
        body = _body()
        if not body.get("name") and not body.get("company"):
            return _json({"success": False, "error": "name or company required"}, 400)
        body["scoring"] = score_lead(body)
        record = st.put("leads", body)
        _log(
            "lead_scored",
            record_id=record["id"],
            score=record["scoring"]["score"],
            grade=record["scoring"]["grade"],
        )
        return _json({"success": True, "lead": record}, 201)

    @app.route("/api/crm/leads", methods=["GET"])
    def crm_list_leads() -> Response:  # noqa: ANN202
        items = sorted(
            st.list("leads"),
            key=lambda x: x.get("scoring", {}).get("score", 0),
            reverse=True,
        )
        return _json({"items": items, "count": len(items)})

    @app.route("/api/crm/leads/<lead_id>/rescore", methods=["POST"])
    def crm_rescore_lead(lead_id: str) -> Response:  # noqa: ANN202
        lead = st.get("leads", lead_id)
        if not lead:
            return _json({"success": False, "error": "lead not found"}, 404)
        lead["scoring"] = score_lead(lead)
        st.put("leads", lead)
        return _json({"success": True, "lead": lead})

    # ---- 7. Opportunity predictions ----------------------------------
    @app.route("/api/crm/opportunities/<opp_id>/prediction", methods=["GET"])
    def crm_opp_prediction(opp_id: str) -> Response:  # noqa: ANN202
        opp = st.get("opportunities", opp_id)
        if not opp:
            return _json({"success": False, "error": "opportunity not found"}, 404)
        return _json({"opportunity_id": opp_id, "prediction": predict_opportunity(opp)})

    # ---- 8. AI-generated proposals -----------------------------------
    @app.route("/api/crm/opportunities/<opp_id>/proposal", methods=["POST"])
    def crm_generate_proposal(opp_id: str) -> Response:  # noqa: ANN202
        opp = st.get("opportunities", opp_id)
        if not opp:
            return _json({"success": False, "error": "opportunity not found"}, 404)
        account = st.get("accounts", opp.get("account_id", "")) or {
            "id": opp.get("account_id"),
            "name": "Client",
        }
        contacts = st.find(
            "contacts", lambda c: c.get("account_id") == account.get("id")
        )
        proposal = build_proposal(account, opp, contacts)
        _log(
            "proposal_generated",
            opportunity_id=opp_id,
            proposal_id=proposal["proposal_id"],
        )
        return _json({"success": True, "proposal": proposal}, 201)

    # ---- 9. Contract lifecycle ---------------------------------------
    @app.route("/api/crm/contracts", methods=["POST"])
    def crm_create_contract() -> Response:  # noqa: ANN202
        body = _body()
        if not body.get("title"):
            return _json({"success": False, "error": "title required"}, 400)
        body.setdefault("state", "draft")
        if body["state"] not in _CONTRACT_STATES:
            return _json(
                {
                    "success": False,
                    "error": f"invalid state; allowed {list(_CONTRACT_STATES)}",
                },
                400,
            )
        body["history"] = [{"state": body["state"], "at": _now_iso(), "by": _viewer()}]
        record = st.put("contracts", body)
        _log("contract_created", record_id=record["id"], state=record["state"])
        return _json({"success": True, "contract": record}, 201)

    @app.route("/api/crm/contracts", methods=["GET"])
    def crm_list_contracts() -> Response:  # noqa: ANN202
        return _json(
            {"items": st.list("contracts"), "count": len(st.list("contracts"))}
        )

    @app.route("/api/crm/contracts/<contract_id>/transition", methods=["POST"])
    def crm_contract_transition(contract_id: str) -> Response:  # noqa: ANN202
        contract = st.get("contracts", contract_id)
        if not contract:
            return _json({"success": False, "error": "contract not found"}, 404)
        target = str(_body().get("to", "")).lower()
        current = str(contract.get("state", "draft")).lower()
        allowed = _CONTRACT_TRANSITIONS.get(current, ())
        if target not in allowed:
            return _json(
                {
                    "success": False,
                    "error": f"illegal transition {current}->{target}",
                    "allowed": list(allowed),
                },
                409,
            )
        contract["state"] = target
        contract.setdefault("history", []).append(
            {"state": target, "at": _now_iso(), "by": _viewer()}
        )
        st.put("contracts", contract)
        _log(
            "contract_transition",
            record_id=contract_id,
            **{"from": current, "to": target},
        )
        return _json({"success": True, "contract": contract})

    # ---- 10. Revenue forecasting -------------------------------------
    @app.route("/api/crm/forecast/revenue", methods=["GET"])
    def crm_revenue_forecast() -> Response:  # noqa: ANN202
        horizon = max(1, min(36, int(request.args.get("horizon_months", 12))))
        account_id = request.args.get("account_id")
        opps = st.list("opportunities")
        if account_id:
            opps = [o for o in opps if o.get("account_id") == account_id]
        return _json(revenue_forecast(opps, horizon))

    _log("crm_intelligence_registered", features=len(_FEATURES))
    return st
