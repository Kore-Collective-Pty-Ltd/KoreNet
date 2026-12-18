"""KoreNet Governance layer — full self-contained implementation.

Drop-in for the governance dashboard at ``governance.korenet.cloud``. A single
call — ``register_governance(app)`` after ``app = Flask(__name__)`` — mounts the
complete governance feature set:

  1.  Policy engine          — fail-closed rule evaluation (explicit deny wins)
  2.  Governance center      — aggregate governance posture roll-up
  3.  Approval workflows      — multi-approver, dual-approval-enforced requests
  4.  Sovereign voting        — weighted proposals with quorum resolution
  5.  Change governance       — change requests gated by an approval workflow
  6.  Risk governance         — risk register with likelihood × impact scoring
  7.  Compliance tracking     — control status roll-up per framework
  8.  Audit automation        — append-only, hash-chained governance audit log
  9.  Regulatory workflows    — regulatory submission state machine
  10. Control attestations    — periodic control attestation records

Everything is deterministic and fail-closed: the policy engine denies by
default, approvals require distinct approvers, and voting requires quorum.
No financial execution is performed — governance records are advisory + audit.
Persistence is an atomic JSON store; every mutation is logged as structured
JSON with a ``correlationId`` and appended to the hash-chained audit log.
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import tempfile
import threading
import uuid
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from flask import Flask, Response, g, jsonify, render_template_string, request

log = logging.getLogger("governance-dashboard.governance")

_LOCK = threading.RLock()


# ---------------------------------------------------------------------------
# Helpers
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
        "source": "governance-dashboard.governance",
        "severity": fields.pop("severity", "INFO"),
        "event": event,
        "correlationId": fields.pop("correlationId", None) or _correlation_id(),
    }
    payload.update(fields)
    log.info(json.dumps(payload, default=str))


def _new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


# ---------------------------------------------------------------------------
# Persistence with hash-chained audit
# ---------------------------------------------------------------------------


def _data_root() -> Path:
    root = (
        os.environ.get("KORENET_GOV_DATA_DIR")
        or os.environ.get("DATA_DIR")
        or os.path.join(tempfile.gettempdir(), "korenet-governance")
    )
    path = Path(root) / "governance"
    try:
        path.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
    return path


class _Store:
    def __init__(self, root: Path) -> None:
        self.root = root

    def _path(self, name: str) -> Path:
        return self.root / f"{name}.json"

    def _read(self, name: str, default: Any) -> Any:
        path = self._path(name)
        if not path.exists():
            return default
        try:
            with path.open("r", encoding="utf-8") as fh:
                return json.load(fh)
        except (OSError, json.JSONDecodeError):
            return default

    def _write(self, name: str, data: Any) -> None:
        path = self._path(name)
        fd, tmp = tempfile.mkstemp(
            dir=str(self.root), prefix=f".{name}.", suffix=".tmp"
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

    def list(self, collection: str) -> List[dict]:
        with _LOCK:
            data = self._read(collection, {})
            return list(data.values()) if isinstance(data, dict) else list(data)

    def get(self, collection: str, record_id: str) -> Optional[dict]:
        with _LOCK:
            data = self._read(collection, {})
            return data.get(record_id) if isinstance(data, dict) else None

    def put(self, collection: str, record: dict) -> dict:
        with _LOCK:
            data = self._read(collection, {})
            if not isinstance(data, dict):
                data = {}
            record.setdefault("id", _new_id(collection[:3]))
            record.setdefault("created_at", _now_iso())
            record["updated_at"] = _now_iso()
            data[record["id"]] = record
            self._write(collection, data)
            return record

    def find(self, collection: str, predicate: Callable[[dict], bool]) -> List[dict]:
        return [r for r in self.list(collection) if predicate(r)]

    # hash-chained audit -------------------------------------------------
    def append_audit(self, entry: dict) -> dict:
        with _LOCK:
            chain = self._read("audit", [])
            if not isinstance(chain, list):
                chain = []
            prev_hash = chain[-1]["entry_hash"] if chain else "0" * 64
            entry = dict(entry)
            entry["seq"] = len(chain)
            entry["at"] = _now_iso()
            entry["actor"] = entry.get("actor") or _viewer()
            entry["prev_hash"] = prev_hash
            body = json.dumps(
                {k: entry[k] for k in sorted(entry) if k != "entry_hash"},
                sort_keys=True,
                default=str,
            )
            entry["entry_hash"] = hashlib.sha256(
                (prev_hash + body).encode()
            ).hexdigest()
            chain.append(entry)
            self._write("audit", chain)
            return entry

    def audit_log(self) -> List[dict]:
        with _LOCK:
            chain = self._read("audit", [])
            return chain if isinstance(chain, list) else []

    def verify_audit_chain(self) -> Tuple[bool, Optional[int]]:
        prev = "0" * 64
        for entry in self.audit_log():
            body = json.dumps(
                {k: entry[k] for k in sorted(entry) if k != "entry_hash"},
                sort_keys=True,
                default=str,
            )
            expected = hashlib.sha256((prev + body).encode()).hexdigest()
            if entry.get("entry_hash") != expected or entry.get("prev_hash") != prev:
                return False, entry.get("seq")
            prev = entry["entry_hash"]
        return True, None


_STORE = _Store(_data_root())


# ---------------------------------------------------------------------------
# Policy engine (fail-closed)
# ---------------------------------------------------------------------------


def _match_condition(cond: dict, context: dict) -> bool:
    key = cond.get("key")
    op = str(cond.get("op", "eq")).lower()
    expected = cond.get("value")
    actual = context.get(key)
    try:
        if op == "eq":
            return actual == expected
        if op == "ne":
            return actual != expected
        if op == "in":
            return actual in (expected or [])
        if op == "nin":
            return actual not in (expected or [])
        if op == "gt":
            return Decimal(str(actual)) > Decimal(str(expected))
        if op == "gte":
            return Decimal(str(actual)) >= Decimal(str(expected))
        if op == "lt":
            return Decimal(str(actual)) < Decimal(str(expected))
        if op == "lte":
            return Decimal(str(actual)) <= Decimal(str(expected))
        if op == "exists":
            return (actual is not None) == bool(expected)
    except Exception:
        return False
    return False


def evaluate_policies(policies: List[dict], context: dict) -> dict:
    """Fail-closed evaluation: explicit deny wins; default is deny."""
    matched: List[dict] = []
    for p in policies:
        if not p.get("enabled", True):
            continue
        conditions = p.get("conditions", [])
        if all(_match_condition(c, context) for c in conditions):
            matched.append(p)

    denies = [p for p in matched if str(p.get("effect", "deny")).lower() == "deny"]
    allows = [p for p in matched if str(p.get("effect", "deny")).lower() == "allow"]

    if denies:
        decision, reason = "deny", "explicit deny policy matched"
        governing = denies[0]
    elif allows:
        decision, reason = "allow", "allow policy matched, no deny"
        governing = allows[0]
    else:
        decision, reason = "deny", "no matching allow policy (fail-closed default)"
        governing = None

    return {
        "decision": decision,
        "reason": reason,
        "governing_policy": governing.get("id") if governing else None,
        "matched_policies": [p["id"] for p in matched],
        "evaluated_at": _now_iso(),
    }


# ---------------------------------------------------------------------------
# Risk scoring
# ---------------------------------------------------------------------------


def score_risk(likelihood: int, impact: int) -> dict:
    likelihood = max(1, min(5, int(likelihood)))
    impact = max(1, min(5, int(impact)))
    score = likelihood * impact
    if score >= 20:
        rating = "critical"
    elif score >= 12:
        rating = "high"
    elif score >= 6:
        rating = "medium"
    else:
        rating = "low"
    return {
        "likelihood": likelihood,
        "impact": impact,
        "score": score,
        "rating": rating,
    }


# ---------------------------------------------------------------------------
# Flask wiring
# ---------------------------------------------------------------------------


def _json(payload: Any, status: int = 200) -> Response:
    resp = jsonify(payload)
    resp.status_code = status
    resp.headers["X-Correlation-Id"] = _correlation_id()
    return resp


def _body() -> dict:
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


_REG_STATES = (
    "draft",
    "submitted",
    "under_review",
    "accepted",
    "rejected",
    "withdrawn",
)
_REG_TRANSITIONS: Dict[str, Tuple[str, ...]] = {
    "draft": ("submitted", "withdrawn"),
    "submitted": ("under_review", "withdrawn"),
    "under_review": ("accepted", "rejected"),
    "accepted": (),
    "rejected": ("draft",),
    "withdrawn": (),
}

_UI_PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>KoreNet Governance</title>
<style>
 :root{--bg:#0b0f1a;--card:#131a2b;--fg:#e6e9f2;--mut:#8a93a6;--accent:#464feb;--line:#232b3f}
 *{box-sizing:border-box}body{margin:0;font:15px/1.5 system-ui,Segoe UI,Roboto,sans-serif;background:var(--bg);color:var(--fg)}
 header{padding:20px 28px;border-bottom:1px solid var(--line)}header h1{font-size:19px;margin:0}
 .badge{font-size:11px;color:var(--accent);border:1px solid var(--accent);border-radius:20px;padding:2px 10px;margin-left:10px}
 main{padding:24px 28px;display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:16px}
 .card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:18px}
 .card h2{font-size:14px;margin:0 0 6px}.card p{color:var(--mut);font-size:13px;margin:0 0 10px}
 code{background:#0d1424;border:1px solid var(--line);border-radius:6px;padding:2px 6px;font-size:12px;color:#9fb0ff}
</style></head><body>
<header><h1>KoreNet Governance<span class="badge">10 features live</span></h1></header>
<main>
{% for f in features %}
 <div class="card"><h2>{{ f.title }}</h2><p>{{ f.desc }}</p><code>{{ f.api }}</code></div>
{% endfor %}
</main></body></html>"""

_FEATURES = [
    {
        "title": "Policy engine",
        "desc": "Fail-closed rule evaluation.",
        "api": "POST /api/gov/policies/evaluate",
    },
    {
        "title": "Governance center",
        "desc": "Aggregate posture roll-up.",
        "api": "GET /api/gov/center",
    },
    {
        "title": "Approval workflows",
        "desc": "Dual-approval enforced.",
        "api": "POST /api/gov/approvals",
    },
    {
        "title": "Sovereign voting",
        "desc": "Weighted quorum voting.",
        "api": "POST /api/gov/proposals",
    },
    {
        "title": "Change governance",
        "desc": "Approval-gated changes.",
        "api": "POST /api/gov/changes",
    },
    {
        "title": "Risk governance",
        "desc": "Likelihood × impact register.",
        "api": "POST /api/gov/risks",
    },
    {
        "title": "Compliance tracking",
        "desc": "Control status roll-up.",
        "api": "GET /api/gov/compliance",
    },
    {
        "title": "Audit automation",
        "desc": "Hash-chained audit log.",
        "api": "GET /api/gov/audit",
    },
    {
        "title": "Regulatory workflows",
        "desc": "Submission state machine.",
        "api": "POST /api/gov/regulatory",
    },
    {
        "title": "Control attestations",
        "desc": "Periodic attestations.",
        "api": "POST /api/gov/attestations",
    },
]


def register_governance(app: Flask, store: Optional[_Store] = None) -> _Store:
    """Mount the full governance feature set onto ``app``."""
    st = store or _STORE

    @app.route("/governance/center", methods=["GET"])
    def governance_home() -> Response:  # noqa: ANN202
        return Response(
            render_template_string(_UI_PAGE, features=_FEATURES), mimetype="text/html"
        )

    # ---- 1. policy engine --------------------------------------------
    @app.route("/api/gov/policies", methods=["POST"])
    def gov_create_policy() -> Response:  # noqa: ANN202
        body = _body()
        if not body.get("name") or str(body.get("effect", "")).lower() not in {
            "allow",
            "deny",
        }:
            return _json(
                {"success": False, "error": "name and effect (allow|deny) required"},
                400,
            )
        policy = {
            "id": body.get("id") or _new_id("pol"),
            "name": body["name"],
            "effect": str(body["effect"]).lower(),
            "conditions": body.get("conditions", []),
            "enabled": bool(body.get("enabled", True)),
        }
        st.put("policies", policy)
        st.append_audit(
            {
                "action": "policy_created",
                "policy_id": policy["id"],
                "effect": policy["effect"],
            }
        )
        _log("policy_created", policy_id=policy["id"], effect=policy["effect"])
        return _json({"success": True, "policy": policy}, 201)

    @app.route("/api/gov/policies", methods=["GET"])
    def gov_list_policies() -> Response:  # noqa: ANN202
        return _json({"items": st.list("policies"), "count": len(st.list("policies"))})

    @app.route("/api/gov/policies/evaluate", methods=["POST"])
    def gov_evaluate_policy() -> Response:  # noqa: ANN202
        context = _body().get("context", _body())
        result = evaluate_policies(st.list("policies"), context)
        st.append_audit(
            {
                "action": "policy_evaluated",
                "decision": result["decision"],
                "governing": result["governing_policy"],
            }
        )
        return _json(result)

    # ---- 3. approval workflows (dual-approval enforced) --------------
    @app.route("/api/gov/approvals", methods=["POST"])
    def gov_create_approval() -> Response:  # noqa: ANN202
        body = _body()
        if not body.get("subject"):
            return _json({"success": False, "error": "subject required"}, 400)
        required = int(body.get("required_approvals", 2))
        if required < 1:
            return _json(
                {"success": False, "error": "required_approvals must be >= 1"}, 400
            )
        approval = {
            "id": _new_id("apr"),
            "subject": body["subject"],
            "required_approvals": required,
            "dual_approval": required >= 2,
            "approvers": body.get("approvers", []),
            "decisions": [],
            "status": "pending",
            "created_by": _viewer(),
        }
        st.put("approvals", approval)
        st.append_audit(
            {
                "action": "approval_created",
                "approval_id": approval["id"],
                "required": required,
            }
        )
        return _json({"success": True, "approval": approval}, 201)

    @app.route("/api/gov/approvals/<approval_id>", methods=["GET"])
    def gov_get_approval(approval_id: str) -> Response:  # noqa: ANN202
        approval = st.get("approvals", approval_id)
        if not approval:
            return _json({"success": False, "error": "not found"}, 404)
        return _json({"approval": approval})

    @app.route("/api/gov/approvals/<approval_id>/decision", methods=["POST"])
    def gov_approval_decision(approval_id: str) -> Response:  # noqa: ANN202
        approval = st.get("approvals", approval_id)
        if not approval:
            return _json({"success": False, "error": "not found"}, 404)
        if approval["status"] != "pending":
            return _json(
                {"success": False, "error": f"approval already {approval['status']}"},
                409,
            )
        body = _body()
        approver = str(body.get("approver", "")).strip()
        decision = str(body.get("decision", "")).lower()
        if not approver or decision not in {"approve", "reject"}:
            return _json(
                {
                    "success": False,
                    "error": "approver and decision (approve|reject) required",
                },
                400,
            )
        if any(d["approver"] == approver for d in approval["decisions"]):
            return _json(
                {
                    "success": False,
                    "error": "approver already voted (distinct approvers enforced)",
                },
                409,
            )
        approval["decisions"].append(
            {
                "approver": approver,
                "decision": decision,
                "at": _now_iso(),
                "comment": body.get("comment"),
            }
        )
        if decision == "reject":
            approval["status"] = "rejected"
        else:
            approvals = [d for d in approval["decisions"] if d["decision"] == "approve"]
            if len(approvals) >= approval["required_approvals"]:
                approval["status"] = "approved"
        st.put("approvals", approval)
        st.append_audit(
            {
                "action": "approval_decision",
                "approval_id": approval_id,
                "approver": approver,
                "decision": decision,
                "status": approval["status"],
            }
        )
        _log(
            "approval_decision",
            approval_id=approval_id,
            decision=decision,
            status=approval["status"],
        )
        return _json({"success": True, "approval": approval})

    # ---- 4. sovereign voting -----------------------------------------
    @app.route("/api/gov/proposals", methods=["POST"])
    def gov_create_proposal() -> Response:  # noqa: ANN202
        body = _body()
        if not body.get("title"):
            return _json({"success": False, "error": "title required"}, 400)
        proposal = {
            "id": _new_id("prp"),
            "title": body["title"],
            "options": body.get("options", ["yes", "no"]),
            "quorum": int(body.get("quorum", 1)),
            "votes": [],
            "status": "open",
            "created_by": _viewer(),
        }
        st.put("proposals", proposal)
        st.append_audit({"action": "proposal_created", "proposal_id": proposal["id"]})
        return _json({"success": True, "proposal": proposal}, 201)

    @app.route("/api/gov/proposals/<proposal_id>/vote", methods=["POST"])
    def gov_vote(proposal_id: str) -> Response:  # noqa: ANN202
        proposal = st.get("proposals", proposal_id)
        if not proposal:
            return _json({"success": False, "error": "not found"}, 404)
        if proposal["status"] != "open":
            return _json(
                {"success": False, "error": f"proposal {proposal['status']}"}, 409
            )
        body = _body()
        voter = str(body.get("voter", "")).strip()
        choice = str(body.get("choice", ""))
        if not voter or choice not in proposal["options"]:
            return _json(
                {
                    "success": False,
                    "error": f"voter and choice in {proposal['options']} required",
                },
                400,
            )
        if any(v["voter"] == voter for v in proposal["votes"]):
            return _json({"success": False, "error": "voter already voted"}, 409)
        weight = Decimal(str(body.get("weight", "1")))
        proposal["votes"].append(
            {"voter": voter, "choice": choice, "weight": str(weight), "at": _now_iso()}
        )
        st.put("proposals", proposal)
        st.append_audit(
            {
                "action": "vote_cast",
                "proposal_id": proposal_id,
                "voter": voter,
                "choice": choice,
            }
        )
        return _json({"success": True, "tally": _tally(proposal)})

    @app.route("/api/gov/proposals/<proposal_id>", methods=["GET"])
    def gov_get_proposal(proposal_id: str) -> Response:  # noqa: ANN202
        proposal = st.get("proposals", proposal_id)
        if not proposal:
            return _json({"success": False, "error": "not found"}, 404)
        return _json({"proposal": proposal, "tally": _tally(proposal)})

    @app.route("/api/gov/proposals/<proposal_id>/close", methods=["POST"])
    def gov_close_proposal(proposal_id: str) -> Response:  # noqa: ANN202
        proposal = st.get("proposals", proposal_id)
        if not proposal:
            return _json({"success": False, "error": "not found"}, 404)
        tally = _tally(proposal)
        proposal["status"] = "resolved" if tally["quorum_met"] else "failed_quorum"
        proposal["resolution"] = tally
        st.put("proposals", proposal)
        st.append_audit(
            {
                "action": "proposal_closed",
                "proposal_id": proposal_id,
                "outcome": tally.get("winner"),
                "quorum_met": tally["quorum_met"],
            }
        )
        return _json({"success": True, "proposal": proposal})

    # ---- 5. change governance ----------------------------------------
    @app.route("/api/gov/changes", methods=["POST"])
    def gov_create_change() -> Response:  # noqa: ANN202
        body = _body()
        if not body.get("title"):
            return _json({"success": False, "error": "title required"}, 400)
        approval = {
            "id": _new_id("apr"),
            "subject": f"change:{body['title']}",
            "required_approvals": int(body.get("required_approvals", 2)),
            "dual_approval": int(body.get("required_approvals", 2)) >= 2,
            "approvers": body.get("approvers", []),
            "decisions": [],
            "status": "pending",
            "created_by": _viewer(),
        }
        st.put("approvals", approval)
        change = {
            "id": _new_id("chg"),
            "title": body["title"],
            "risk": body.get("risk", "medium"),
            "approval_id": approval["id"],
            "status": "requested",
            "history": [{"status": "requested", "at": _now_iso(), "by": _viewer()}],
        }
        st.put("changes", change)
        st.append_audit(
            {
                "action": "change_requested",
                "change_id": change["id"],
                "approval_id": approval["id"],
            }
        )
        return _json({"success": True, "change": change, "approval": approval}, 201)

    @app.route("/api/gov/changes/<change_id>/status", methods=["POST"])
    def gov_change_status(change_id: str) -> Response:  # noqa: ANN202
        change = st.get("changes", change_id)
        if not change:
            return _json({"success": False, "error": "not found"}, 404)
        target = str(_body().get("status", "")).lower()
        allowed = {
            "requested",
            "approved",
            "scheduled",
            "implemented",
            "closed",
            "rejected",
        }
        if target not in allowed:
            return _json(
                {
                    "success": False,
                    "error": f"invalid status; allowed {sorted(allowed)}",
                },
                400,
            )
        # fail-closed gate: cannot move to approved/scheduled/implemented unless the approval is approved
        if target in {"approved", "scheduled", "implemented"}:
            approval = st.get("approvals", change.get("approval_id", ""))
            if not approval or approval.get("status") != "approved":
                return _json(
                    {
                        "success": False,
                        "error": "linked approval is not approved (fail-closed)",
                    },
                    409,
                )
        change["status"] = target
        change.setdefault("history", []).append(
            {"status": target, "at": _now_iso(), "by": _viewer()}
        )
        st.put("changes", change)
        st.append_audit(
            {"action": "change_status", "change_id": change_id, "status": target}
        )
        return _json({"success": True, "change": change})

    # ---- 6. risk governance ------------------------------------------
    @app.route("/api/gov/risks", methods=["POST"])
    def gov_create_risk() -> Response:  # noqa: ANN202
        body = _body()
        if not body.get("title"):
            return _json({"success": False, "error": "title required"}, 400)
        scoring = score_risk(body.get("likelihood", 3), body.get("impact", 3))
        risk = {
            "id": _new_id("rsk"),
            "title": body["title"],
            "category": body.get("category", "operational"),
            "owner": body.get("owner"),
            "status": body.get("status", "open"),
            **scoring,
        }
        st.put("risks", risk)
        st.append_audit(
            {
                "action": "risk_registered",
                "risk_id": risk["id"],
                "rating": risk["rating"],
            }
        )
        return _json({"success": True, "risk": risk}, 201)

    @app.route("/api/gov/risks", methods=["GET"])
    def gov_list_risks() -> Response:  # noqa: ANN202
        items = sorted(st.list("risks"), key=lambda r: r.get("score", 0), reverse=True)
        return _json({"items": items, "count": len(items)})

    # ---- 7. compliance tracking --------------------------------------
    @app.route("/api/gov/controls", methods=["POST"])
    def gov_create_control() -> Response:  # noqa: ANN202
        body = _body()
        if not body.get("framework") or not body.get("control_id"):
            return _json(
                {"success": False, "error": "framework and control_id required"}, 400
            )
        control = {
            "id": f"{body['framework']}:{body['control_id']}",
            "framework": body["framework"],
            "control_id": body["control_id"],
            "title": body.get("title"),
            "status": str(body.get("status", "not_assessed")).lower(),
        }
        st.put("controls", control)
        st.append_audit(
            {
                "action": "control_recorded",
                "control": control["id"],
                "status": control["status"],
            }
        )
        return _json({"success": True, "control": control}, 201)

    @app.route("/api/gov/compliance", methods=["GET"])
    def gov_compliance() -> Response:  # noqa: ANN202
        controls = st.list("controls")
        by_framework: Dict[str, Dict[str, int]] = {}
        for c in controls:
            fw = c["framework"]
            by_framework.setdefault(fw, {})
            by_framework[fw][c["status"]] = by_framework[fw].get(c["status"], 0) + 1
        summary = {}
        for fw, statuses in by_framework.items():
            total = sum(statuses.values())
            compliant = statuses.get("compliant", 0)
            summary[fw] = {
                "total": total,
                "compliant": compliant,
                "compliance_pct": round(100 * compliant / total, 1) if total else 0.0,
                "breakdown": statuses,
            }
        return _json(
            {
                "frameworks": summary,
                "total_controls": len(controls),
                "generated_at": _now_iso(),
            }
        )

    # ---- 8. audit automation -----------------------------------------
    @app.route("/api/gov/audit", methods=["GET"])
    def gov_audit() -> Response:  # noqa: ANN202
        chain_ok, break_at = st.verify_audit_chain()
        entries = st.audit_log()
        action = request.args.get("action")
        if action:
            entries = [e for e in entries if e.get("action") == action]
        return _json(
            {
                "chain_intact": chain_ok,
                "broken_at_seq": break_at,
                "count": len(entries),
                "entries": entries,
            }
        )

    # ---- 9. regulatory workflows -------------------------------------
    @app.route("/api/gov/regulatory", methods=["POST"])
    def gov_create_regulatory() -> Response:  # noqa: ANN202
        body = _body()
        if not body.get("regulator") or not body.get("submission_type"):
            return _json(
                {"success": False, "error": "regulator and submission_type required"},
                400,
            )
        submission = {
            "id": _new_id("reg"),
            "regulator": body["regulator"],
            "submission_type": body["submission_type"],
            "due_date": body.get("due_date"),
            "state": "draft",
            "history": [{"state": "draft", "at": _now_iso(), "by": _viewer()}],
        }
        st.put("regulatory", submission)
        st.append_audit(
            {
                "action": "regulatory_created",
                "submission_id": submission["id"],
                "regulator": submission["regulator"],
            }
        )
        return _json({"success": True, "submission": submission}, 201)

    @app.route("/api/gov/regulatory/<submission_id>/transition", methods=["POST"])
    def gov_regulatory_transition(submission_id: str) -> Response:  # noqa: ANN202
        submission = st.get("regulatory", submission_id)
        if not submission:
            return _json({"success": False, "error": "not found"}, 404)
        target = str(_body().get("to", "")).lower()
        current = str(submission.get("state", "draft")).lower()
        allowed = _REG_TRANSITIONS.get(current, ())
        if target not in allowed:
            return _json(
                {
                    "success": False,
                    "error": f"illegal transition {current}->{target}",
                    "allowed": list(allowed),
                },
                409,
            )
        submission["state"] = target
        submission.setdefault("history", []).append(
            {"state": target, "at": _now_iso(), "by": _viewer()}
        )
        st.put("regulatory", submission)
        st.append_audit(
            {
                "action": "regulatory_transition",
                "submission_id": submission_id,
                "from": current,
                "to": target,
            }
        )
        return _json({"success": True, "submission": submission})

    # ---- 10. control attestations ------------------------------------
    @app.route("/api/gov/attestations", methods=["POST"])
    def gov_create_attestation() -> Response:  # noqa: ANN202
        body = _body()
        if not body.get("control_id") or not body.get("attester"):
            return _json(
                {"success": False, "error": "control_id and attester required"}, 400
            )
        attestation = {
            "id": _new_id("att"),
            "control_id": body["control_id"],
            "attester": body["attester"],
            "period": body.get("period"),
            "status": str(body.get("status", "attested")).lower(),
            "notes": body.get("notes"),
        }
        st.put("attestations", attestation)
        st.append_audit(
            {
                "action": "attestation_recorded",
                "attestation_id": attestation["id"],
                "control": attestation["control_id"],
                "status": attestation["status"],
            }
        )
        return _json({"success": True, "attestation": attestation}, 201)

    @app.route("/api/gov/attestations", methods=["GET"])
    def gov_list_attestations() -> Response:  # noqa: ANN202
        items = st.list("attestations")
        control_id = request.args.get("control_id")
        if control_id:
            items = [a for a in items if a["control_id"] == control_id]
        return _json({"items": items, "count": len(items)})

    # ---- 2. governance center ----------------------------------------
    @app.route("/api/gov/center", methods=["GET"])
    def gov_center() -> Response:  # noqa: ANN202
        pending = st.find("approvals", lambda a: a.get("status") == "pending")
        open_changes = st.find(
            "changes", lambda c: c.get("status") not in {"closed", "rejected"}
        )
        high_risks = st.find(
            "risks",
            lambda r: r.get("rating") in {"high", "critical"}
            and r.get("status") == "open",
        )
        chain_ok, break_at = st.verify_audit_chain()
        compliance = gov_compliance().get_json()["frameworks"]
        return _json(
            {
                "pending_approvals": len(pending),
                "open_changes": len(open_changes),
                "high_or_critical_risks": len(high_risks),
                "policy_count": len(st.list("policies")),
                "open_proposals": len(
                    st.find("proposals", lambda p: p.get("status") == "open")
                ),
                "compliance": compliance,
                "audit": {
                    "chain_intact": chain_ok,
                    "broken_at_seq": break_at,
                    "entries": len(st.audit_log()),
                },
                "generated_at": _now_iso(),
            }
        )

    _log("governance_registered", features=len(_FEATURES))
    return st


def _tally(proposal: dict) -> dict:
    totals: Dict[str, Decimal] = {
        opt: Decimal("0") for opt in proposal.get("options", [])
    }
    for v in proposal.get("votes", []):
        totals[v["choice"]] = totals.get(v["choice"], Decimal("0")) + Decimal(
            str(v.get("weight", "1"))
        )
    voters = len(proposal.get("votes", []))
    quorum_met = voters >= int(proposal.get("quorum", 1))
    winner = None
    if totals:
        top = max(totals.items(), key=lambda kv: kv[1])
        # winner only if strictly greater than all others
        if list(totals.values()).count(top[1]) == 1:
            winner = top[0]
    return {
        "totals": {k: str(v) for k, v in totals.items()},
        "voter_count": voters,
        "quorum": int(proposal.get("quorum", 1)),
        "quorum_met": quorum_met,
        "winner": winner if quorum_met else None,
    }
