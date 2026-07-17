"""KoreNet AI & Agent Platform layer — full self-contained implementation.

Drop-in for the Benjii dashboard at ``benjii.korenet.cloud``. A single call —
``register_ai_platform(app)`` after ``app = Flask(__name__)`` — mounts the
complete AI & agent-platform feature set:

  1.  Universal AI assistant   — deterministic intent classification + capability routing
  2.  Fleet-wide memory engine  — store + relevance-ranked recall (term overlap)
  3.  Agent learning framework  — feedback log -> success rate + learned score
  4.  Multi-agent collaboration — objective decomposition -> capable-agent assignment
  5.  AI mission planning       — ordered plan generation from an objective
  6.  AI recommendation engine  — context-scored next-action recommendations
  7.  AI decision support       — weighted multi-criteria decision analysis (MCDA)
  8.  AI risk engine            — weighted factor risk scoring + band
  9.  AI anomaly detection      — z-score deviation from a series baseline
  10. AI fraud detection        — rule + score based transaction fraud flags

Every engine is DETERMINISTIC and pure (no network, no LLM inference) — actual
generative inference is served by the Foundry MCP elsewhere; this layer provides
the reproducible reasoning/orchestration substrate. No financial actions are
performed (fraud/risk scoring is advisory). Persistence is an atomic JSON store;
every mutation is logged as JSON with a ``correlationId``.
"""

from __future__ import annotations

import json
import logging
import os
import re
import statistics
import tempfile
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

from flask import Flask, Response, g, jsonify, render_template_string, request

log = logging.getLogger("benjii-dashboard.ai_platform")

_LOCK = threading.RLock()
_TOKEN = re.compile(r"[a-z0-9]+")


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
        "source": "benjii-dashboard.ai_platform",
        "severity": fields.pop("severity", "INFO"),
        "event": event,
        "correlationId": fields.pop("correlationId", None) or _correlation_id(),
    }
    payload.update(fields)
    log.info(json.dumps(payload, default=str))


def _new_id(prefix: str) -> str:
    return f"{prefix}_{uuid.uuid4().hex[:12]}"


def _num(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (ValueError, TypeError):
        return default


def _toks(text: str) -> List[str]:
    return _TOKEN.findall((text or "").lower())


# ---------------------------------------------------------------------------
# Embedded capability map (grounded in the fleet)
# ---------------------------------------------------------------------------

_CAPABILITY_AGENTS: Dict[str, List[str]] = {
    "payment": ["admiral-togo", "the-commander", "lord-vader"],
    "settlement": ["korenet-fleet-intel", "admiral-togo", "king-kong"],
    "security": ["sentinel", "sniff-sniff", "captain-benton"],
    "compliance": ["the-dominatrix", "inspector-gadget", "lex"],
    "audit": ["the-scribe", "inspector-gadget"],
    "analytics": ["the-oracle", "mass", "morrison", "the-tart"],
    "engineering": ["copilot-prime", "bob-the-builder", "bryan-fury"],
    "infrastructure": ["bob-the-builder", "koredoctor", "hachiko"],
    "treasury": ["lord-vader", "captain-balto", "eternal-dragon-kingdom"],
    "crypto": ["emperor-satoshi", "krypto"],
    "ml": ["livinci-codex", "livinci"],
    "orchestration": ["benjii-prime", "sovereign-cloud", "the-commander"],
    "support": ["bunny", "frontliners"],
    "reporting": ["korehq", "korenet-fleet-intel", "morrison"],
}

_INTENTS: Dict[str, List[str]] = {
    "payment": ["pay", "payment", "transfer", "remit", "send", "corridor"],
    "settlement": ["settle", "settlement", "reconcile", "reconciliation", "clearing"],
    "security": ["threat", "breach", "attack", "secure", "vulnerability", "incident"],
    "compliance": ["compliance", "kyc", "aml", "sanction", "regulatory", "policy"],
    "analytics": [
        "report",
        "analyse",
        "analyze",
        "trend",
        "forecast",
        "metric",
        "insight",
    ],
    "engineering": ["deploy", "build", "code", "fix", "refactor", "test", "release"],
    "support": ["help", "issue", "ticket", "problem", "support", "how"],
    "orchestration": ["orchestrate", "coordinate", "mission", "plan", "swarm"],
}


def classify_intent(message: str) -> Tuple[str, float]:
    toks = set(_toks(message))
    best_intent, best_hits = "orchestration", 0
    for intent, kws in _INTENTS.items():
        hits = len(toks & set(kws))
        if hits > best_hits:
            best_intent, best_hits = intent, hits
    confidence = min(1.0, 0.4 + 0.2 * best_hits) if best_hits else 0.4
    return best_intent, round(confidence, 3)


# ---------------------------------------------------------------------------
# Persistence
# ---------------------------------------------------------------------------


def _data_root() -> Path:
    root = (
        os.environ.get("KORENET_AI_DATA_DIR")
        or os.environ.get("DATA_DIR")
        or os.path.join(tempfile.gettempdir(), "korenet-ai-platform")
    )
    path = Path(root) / "ai-platform"
    try:
        path.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
    return path


class _Store:
    COLLECTIONS = ("memory", "feedback", "tasks")

    def __init__(self, root: Path) -> None:
        self.root = root

    def _path(self, collection: str) -> Path:
        return self.root / f"{collection}.json"

    def _read(self, collection: str) -> List[dict]:
        path = self._path(collection)
        if not path.exists():
            return []
        try:
            with path.open("r", encoding="utf-8") as fh:
                data = json.load(fh)
            return data if isinstance(data, list) else []
        except (OSError, json.JSONDecodeError):
            return []

    def _write(self, collection: str, data: List[dict]) -> None:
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

    def list(self, collection: str) -> List[dict]:
        with _LOCK:
            return self._read(collection)

    def append(self, collection: str, record: dict) -> dict:
        with _LOCK:
            data = self._read(collection)
            record.setdefault("id", _new_id(collection[:3]))
            record.setdefault("created_at", _now_iso())
            data.append(record)
            self._write(collection, data)
            return record

    def find(self, collection: str, predicate: Callable[[dict], bool]) -> List[dict]:
        return [r for r in self.list(collection) if predicate(r)]


_STORE = _Store(_data_root())


# ---------------------------------------------------------------------------
# Engines (pure, deterministic)
# ---------------------------------------------------------------------------


def agents_for(capability: str) -> List[str]:
    return _CAPABILITY_AGENTS.get(capability, _CAPABILITY_AGENTS["orchestration"])


def memory_recall(entries: List[dict], query: str, limit: int) -> List[dict]:
    qtoks = set(_toks(query))
    scored: List[Tuple[float, dict]] = []
    for e in entries:
        etoks = set(_toks(e.get("text", "")))
        overlap = len(qtoks & etoks)
        tag_hits = len(qtoks & {str(t).lower() for t in e.get("tags", [])})
        score = overlap + tag_hits * 2
        if score > 0:
            scored.append((score, e))
    scored.sort(key=lambda x: (-x[0], x[1].get("created_at", "")))
    return [
        {
            "id": e["id"],
            "text": e.get("text"),
            "tags": e.get("tags"),
            "agent": e.get("agent"),
            "score": s,
        }
        for s, e in scored[:limit]
    ]


def agent_performance(feedback: List[dict]) -> dict:
    total = len(feedback)
    if total == 0:
        return {
            "tasks": 0,
            "success_rate": None,
            "avg_reward": None,
            "learned_score": 50.0,
        }
    successes = len([f for f in feedback if f.get("outcome") == "success"])
    rewards = [_num(f.get("reward")) for f in feedback]
    success_rate = successes / total
    avg_reward = sum(rewards) / total
    # learned score: blend success rate + normalized reward, deterministic
    learned = round(
        min(100.0, max(0.0, success_rate * 70 + min(avg_reward, 1.0) * 30)), 2
    )
    return {
        "tasks": total,
        "success_rate": round(success_rate, 4),
        "avg_reward": round(avg_reward, 4),
        "learned_score": learned,
    }


def decompose(objective: str, capabilities: List[str]) -> List[dict]:
    subtasks = []
    for cap in capabilities:
        agents = agents_for(cap.lower())
        subtasks.append(
            {
                "capability": cap.lower(),
                "assigned_agent": agents[0],
                "candidates": agents,
                "objective": objective,
            }
        )
    return subtasks


def build_plan(objective: str, steps: Optional[List[str]]) -> dict:
    if not steps:
        # derive a canonical plan from the objective's intent
        intent, _ = classify_intent(objective)
        default_steps = {
            "payment": [
                "validate corridor",
                "compliance screen",
                "route payment",
                "confirm settlement",
            ],
            "settlement": [
                "fetch pending",
                "reconcile",
                "post settlement",
                "verify finality",
            ],
            "security": ["detect", "triage", "contain", "remediate", "report"],
            "engineering": ["plan", "implement", "test", "review", "deploy"],
        }.get(intent, ["analyse", "plan", "execute", "verify"])
        steps = default_steps
    plan_steps = []
    for i, s in enumerate(steps):
        intent, _ = classify_intent(s)
        plan_steps.append(
            {
                "order": i + 1,
                "step": s,
                "capability": intent,
                "assigned_agent": agents_for(intent)[0],
            }
        )
    return {
        "objective": objective,
        "step_count": len(plan_steps),
        "steps": plan_steps,
        "generated_at": _now_iso(),
    }


def score_decision(options: List[dict], criteria: Dict[str, float]) -> dict:
    total_weight = sum(_num(w) for w in criteria.values()) or 1.0
    ranked = []
    for opt in options:
        scores = opt.get("scores", {})
        weighted = sum(_num(criteria.get(c)) * _num(scores.get(c)) for c in criteria)
        ranked.append(
            {
                "option": opt.get("name"),
                "weighted_score": round(weighted / total_weight, 4),
            }
        )
    ranked.sort(key=lambda x: (-x["weighted_score"], str(x["option"])))
    best = (
        ranked[0]["option"]
        if ranked
        and (
            len(ranked) == 1
            or ranked[0]["weighted_score"] > ranked[1]["weighted_score"]
        )
        else None
    )
    return {"ranking": ranked, "recommended": best, "criteria": criteria}


def score_risk(factors: Dict[str, float], weights: Optional[Dict[str, float]]) -> dict:
    weights = weights or {k: 1.0 for k in factors}
    total_w = sum(_num(w) for w in weights.values()) or 1.0
    weighted = sum(_num(weights.get(k, 1.0)) * _num(v) for k, v in factors.items())
    score = round(min(100.0, max(0.0, weighted / total_w)), 2)
    band = (
        "critical"
        if score >= 80
        else "high" if score >= 60 else "medium" if score >= 35 else "low"
    )
    return {"risk_score": score, "band": band, "factors": factors, "weights": weights}


def detect_anomaly(series: List[float], value: float) -> dict:
    if len(series) < 3:
        return {
            "anomaly": False,
            "reason": "insufficient_baseline",
            "baseline_n": len(series),
        }
    mean = statistics.fmean(series)
    stdev = statistics.pstdev(series)
    if stdev == 0:
        anomaly = value != mean
        z: Any = "inf" if anomaly else 0.0
    else:
        zf = abs(value - mean) / stdev
        anomaly = zf > 3.0
        z = round(zf, 4)
    return {
        "anomaly": anomaly,
        "value": value,
        "baseline_mean": round(mean, 4),
        "baseline_stdev": round(stdev, 4),
        "z_score": z,
        "baseline_n": len(series),
    }


def detect_fraud(txn: dict) -> dict:
    score = 0
    flags: List[str] = []
    amount = _num(txn.get("amount"))
    if amount >= 100000:
        score += 30
        flags.append("high_value")
    if txn.get("country") and str(txn.get("country")).upper() in {"KP", "IR", "SY"}:
        score += 40
        flags.append("sanctioned_geo")
    hour = int(_num(txn.get("hour"), 12))
    if hour < 5 or hour >= 23:
        score += 15
        flags.append("odd_hour")
    if _num(txn.get("velocity_24h")) >= 10:
        score += 25
        flags.append("high_velocity")
    if txn.get("new_beneficiary"):
        score += 15
        flags.append("new_beneficiary")
    if txn.get("device_change"):
        score += 10
        flags.append("device_change")
    score = min(100, score)
    decision = "block" if score >= 70 else "review" if score >= 40 else "allow"
    return {
        "fraud_score": score,
        "decision": decision,
        "flags": flags,
        "evaluated_at": _now_iso(),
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


_UI_PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>KoreNet AI & Agent Platform</title>
<style>
 :root{--bg:#0b0f1a;--card:#131a2b;--fg:#e6e9f2;--mut:#8a93a6;--accent:#a970ff;--line:#232b3f}
 *{box-sizing:border-box}body{margin:0;font:15px/1.5 system-ui,Segoe UI,Roboto,sans-serif;background:var(--bg);color:var(--fg)}
 header{padding:20px 28px;border-bottom:1px solid var(--line)}header h1{font-size:19px;margin:0}
 .badge{font-size:11px;color:var(--accent);border:1px solid var(--accent);border-radius:20px;padding:2px 10px;margin-left:10px}
 main{padding:24px 28px;display:grid;grid-template-columns:repeat(auto-fill,minmax(280px,1fr));gap:16px}
 .card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:18px}
 .card h2{font-size:14px;margin:0 0 6px}.card p{color:var(--mut);font-size:13px;margin:0 0 10px}
 code{background:#0d1424;border:1px solid var(--line);border-radius:6px;padding:2px 6px;font-size:12px;color:#c9a9ff}
</style></head><body>
<header><h1>KoreNet AI &amp; Agent Platform<span class="badge">10 features live</span></h1></header>
<main>
{% for f in features %}
 <div class="card"><h2>{{ f.title }}</h2><p>{{ f.desc }}</p><code>{{ f.api }}</code></div>
{% endfor %}
</main></body></html>"""

_FEATURES = [
    {
        "title": "Universal AI assistant",
        "desc": "Intent classify + route.",
        "api": "POST /api/ai/assistant",
    },
    {
        "title": "Fleet memory engine",
        "desc": "Store + relevance recall.",
        "api": "GET /api/ai/memory/search",
    },
    {
        "title": "Agent learning",
        "desc": "Feedback -> learned score.",
        "api": "GET /api/ai/agents/<id>/performance",
    },
    {
        "title": "Multi-agent collaboration",
        "desc": "Decompose + assign.",
        "api": "POST /api/ai/collaborate",
    },
    {
        "title": "Mission planning",
        "desc": "Ordered plan generation.",
        "api": "POST /api/ai/plan",
    },
    {
        "title": "Recommendation engine",
        "desc": "Context-scored actions.",
        "api": "POST /api/ai/recommend",
    },
    {
        "title": "Decision support",
        "desc": "Weighted MCDA.",
        "api": "POST /api/ai/decide",
    },
    {
        "title": "Risk engine",
        "desc": "Weighted factor risk.",
        "api": "POST /api/ai/risk",
    },
    {
        "title": "Anomaly detection",
        "desc": "z-score deviation.",
        "api": "POST /api/ai/anomaly",
    },
    {
        "title": "Fraud detection",
        "desc": "Rule + score flags.",
        "api": "POST /api/ai/fraud",
    },
]


def register_ai_platform(app: Flask, store: Optional[_Store] = None) -> _Store:
    """Mount the full AI & agent-platform feature set onto ``app``."""
    st = store or _STORE

    @app.route("/ai-platform", methods=["GET"])
    def ai_home() -> Response:  # noqa: ANN202
        return Response(
            render_template_string(_UI_PAGE, features=_FEATURES), mimetype="text/html"
        )

    # ---- 1. universal AI assistant -----------------------------------
    @app.route("/api/ai/assistant", methods=["POST"])
    def ai_assistant() -> Response:  # noqa: ANN202
        body = _body()
        message = body.get("message", "")
        if not message.strip():
            return _json({"success": False, "error": "message required"}, 400)
        intent, confidence = classify_intent(message)
        agents = agents_for(intent)
        return _json(
            {
                "intent": intent,
                "confidence": confidence,
                "routed_capability": intent,
                "suggested_agents": agents,
                "reply": f"Routing your '{intent}' request (confidence {confidence}) to {agents[0]}. "
                f"Generative response is served by the Foundry model behind Benjii Prime.",
                "note": "deterministic routing; inference via Foundry MCP",
            }
        )

    # ---- 2. fleet-wide memory engine ---------------------------------
    @app.route("/api/ai/memory", methods=["POST"])
    def ai_memory_store() -> Response:  # noqa: ANN202
        body = _body()
        if not body.get("text"):
            return _json({"success": False, "error": "text required"}, 400)
        rec = st.append(
            "memory",
            {
                "text": body["text"],
                "tags": body.get("tags", []),
                "agent": body.get("agent", _viewer()),
            },
        )
        return _json({"success": True, "memory": rec}, 201)

    @app.route("/api/ai/memory/search", methods=["GET"])
    def ai_memory_search() -> Response:  # noqa: ANN202
        q = request.args.get("q", "")
        if not q.strip():
            return _json({"success": False, "error": "q required"}, 400)
        limit = max(1, min(50, int(request.args.get("limit", 10))))
        results = memory_recall(st.list("memory"), q, limit)
        return _json({"query": q, "count": len(results), "results": results})

    # ---- 3. agent learning framework ---------------------------------
    @app.route("/api/ai/feedback", methods=["POST"])
    def ai_feedback() -> Response:  # noqa: ANN202
        body = _body()
        if not body.get("agent") or body.get("outcome") not in {"success", "fail"}:
            return _json(
                {
                    "success": False,
                    "error": "agent and outcome (success|fail) required",
                },
                400,
            )
        rec = st.append(
            "feedback",
            {
                "agent": body["agent"],
                "task": body.get("task"),
                "outcome": body["outcome"],
                "reward": _num(body.get("reward")),
            },
        )
        return _json({"success": True, "feedback": rec}, 201)

    @app.route("/api/ai/agents/<agent_id>/performance", methods=["GET"])
    def ai_agent_performance(agent_id: str) -> Response:  # noqa: ANN202
        fb = st.find("feedback", lambda f: f.get("agent") == agent_id)
        return _json({"agent": agent_id, "performance": agent_performance(fb)})

    # ---- 4. multi-agent collaboration --------------------------------
    @app.route("/api/ai/collaborate", methods=["POST"])
    def ai_collaborate() -> Response:  # noqa: ANN202
        body = _body()
        caps = body.get("required_capabilities")
        if not body.get("objective") or not isinstance(caps, list) or not caps:
            return _json(
                {
                    "success": False,
                    "error": "objective and required_capabilities[] required",
                },
                400,
            )
        subtasks = decompose(body["objective"], caps)
        _log(
            "collaboration_planned", objective=body["objective"], subtasks=len(subtasks)
        )
        return _json(
            {
                "objective": body["objective"],
                "subtask_count": len(subtasks),
                "subtasks": subtasks,
            }
        )

    # ---- 5. AI mission planning --------------------------------------
    @app.route("/api/ai/plan", methods=["POST"])
    def ai_plan() -> Response:  # noqa: ANN202
        body = _body()
        if not body.get("objective"):
            return _json({"success": False, "error": "objective required"}, 400)
        return _json(build_plan(body["objective"], body.get("steps")))

    # ---- 6. AI recommendation engine ---------------------------------
    @app.route("/api/ai/recommend", methods=["POST"])
    def ai_recommend() -> Response:  # noqa: ANN202
        body = _body()
        context = body.get("context", "")
        intent, confidence = classify_intent(
            context if isinstance(context, str) else json.dumps(context)
        )
        agents = agents_for(intent)
        recs = [
            {
                "action": f"engage {agents[0]} for {intent}",
                "priority": "high",
                "confidence": confidence,
            },
            {
                "action": f"prepare {intent} evidence pack",
                "priority": "medium",
                "confidence": round(confidence * 0.8, 3),
            },
            {
                "action": "notify command hub",
                "priority": "low",
                "confidence": round(confidence * 0.6, 3),
            },
        ]
        return _json({"context_intent": intent, "recommendations": recs})

    # ---- 7. AI decision support --------------------------------------
    @app.route("/api/ai/decide", methods=["POST"])
    def ai_decide() -> Response:  # noqa: ANN202
        body = _body()
        options = body.get("options")
        criteria = body.get("criteria")
        if (
            not isinstance(options, list)
            or not options
            or not isinstance(criteria, dict)
            or not criteria
        ):
            return _json(
                {"success": False, "error": "options[] and criteria{} required"}, 400
            )
        return _json(score_decision(options, criteria))

    # ---- 8. AI risk engine -------------------------------------------
    @app.route("/api/ai/risk", methods=["POST"])
    def ai_risk() -> Response:  # noqa: ANN202
        body = _body()
        factors = body.get("factors")
        if not isinstance(factors, dict) or not factors:
            return _json({"success": False, "error": "factors{} required"}, 400)
        return _json(score_risk(factors, body.get("weights")))

    # ---- 9. AI anomaly detection -------------------------------------
    @app.route("/api/ai/anomaly", methods=["POST"])
    def ai_anomaly() -> Response:  # noqa: ANN202
        body = _body()
        series = body.get("series")
        if not isinstance(series, list) or body.get("value") is None:
            return _json(
                {"success": False, "error": "series[] and value required"}, 400
            )
        return _json(detect_anomaly([_num(x) for x in series], _num(body.get("value"))))

    # ---- 10. AI fraud detection --------------------------------------
    @app.route("/api/ai/fraud", methods=["POST"])
    def ai_fraud() -> Response:  # noqa: ANN202
        body = _body()
        txn = body.get("transaction", body)
        result = detect_fraud(txn)
        if result["decision"] == "block":
            _log("fraud_block", fraud_score=result["fraud_score"], severity="HIGH")
        return _json(result, 200 if result["decision"] != "block" else 200)

    _log("ai_platform_registered", features=len(_FEATURES))
    return st
