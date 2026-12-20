"""KALEF.ControlPlane + KALEF.Dashboard — FastAPI surface.

Single deployable for the KoreNet Agent Learning and Evolution Fabric:
agent/capability registry, universal feedback loop, verified outcome
learning, knowledge + memory governance, improvement pipeline, model
routing + champion/challenger, federated learning modes, predictions,
release control and the MCP federation tool surface.

Durable persistence: MSSQL via env (KALEF_*); in-memory for dev/test with
KALEF_REQUIRE_MSSQL=1 to fail closed in production — the feedback loop
must survive sessions, not depend on them (Omega-50 §4).
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import os
import sys
import threading
import time
from typing import Any, Dict, Optional, Tuple

import adapters
import approvals as approv
import evolution as evo
import feedback as fb
import knowledge as kn
import learning as learn
import models
import predictive as pred
import registry as reg
import routing as rt
import store as storemod
from events import EventPublisher, EventValidationError, new_correlation_id
from fastapi import (
    Body,
    Depends,
    FastAPI,
    Header,
    HTTPException,
    Query,
    Request,
    Response,
)
from fastapi.responses import JSONResponse
from mcp_tools import McpToolSurface
from pydantic import BaseModel, Field

import db as dbmod
import release as rel

try:
    import agent_self_heartbeat as _agent_hb
except Exception:  # optional shared module in local/test layouts
    _agent_hb = None

VERSION = "0.1.1"
SERVICE = "kalef"

logging.basicConfig(level=logging.INFO, stream=sys.stdout, format="%(message)s")
_log = logging.getLogger(SERVICE)

_publisher = EventPublisher(service=SERVICE, version=VERSION, logger=_log)
_store = storemod.get_store()

_registry = reg.AgentRegistry(_store, _publisher)
_capabilities = reg.CapabilityRegistry(_store, _publisher)
_feedback = fb.FeedbackPipeline(_store, _publisher)
_knowledge = kn.KnowledgeEngine(_store, _publisher)
_memory = kn.MemoryGovernor(_store, _publisher)
_evolution = evo.ImprovementPipeline(_store, _publisher)
_models = rt.ModelRegistry(_store, _publisher)
_router = rt.ModelRouter(_store)
_experiments = rt.ExperimentManager(_store, _publisher)
_learning = learn.MultiAgentLearning(_store, _publisher)
_federated = learn.FederatedAdapters(_store)
_predictive = pred.PredictiveEngine(_store, _publisher)
_releases = rel.ReleaseController(_store, _publisher)
_approvals = approv.ApprovalCards(_store, _publisher)

_state = {
    "registry": _registry,
    "feedback": _feedback,
    "approvals": _approvals,
}
_mcp = McpToolSurface(_store, _state)

app = FastAPI(title="KoreNet K-ALEF", version=VERSION)
_SELF_HEARTBEAT = (
    _agent_hb.start_agent_self_heartbeat(SERVICE, logger=_log)
    if _agent_hb is not None
    else None
)


# --------------------------------------------------------------- error map


def _map(exc: Exception) -> HTTPException:
    if isinstance(exc, reg.AgentNotFound):
        return HTTPException(404, str(exc))
    if isinstance(exc, storemod.NotFoundError):
        return HTTPException(404, str(exc))
    if isinstance(exc, storemod.DuplicateError):
        return HTTPException(409, str(exc))
    if isinstance(
        exc,
        (
            reg.RegistryError,
            fb.FeedbackError,
            kn.KnowledgeError,
            kn.MemoryError_,
            evo.EvolutionError,
            rt.RoutingError,
            learn.LearningError,
            pred.PredictiveError,
            rel.ReleaseError,
            approv.ApprovalError,
        ),
    ):
        return HTTPException(400, str(exc))
    if isinstance(exc, EventValidationError):
        return HTTPException(500, f"event validation failed: {exc}")
    if isinstance(exc, storemod.StoreError):
        return HTTPException(400, str(exc))
    return HTTPException(500, "internal error")


def _call(fn, *args, **kwargs):
    try:
        return fn(*args, **kwargs)
    except HTTPException:
        raise
    except Exception as exc:
        raise _map(exc)


# -------------------------------------------------------------------- health


@app.get("/health")
def health() -> Dict[str, Any]:
    backend = type(_store).__name__
    required = bool(os.getenv("KALEF_REQUIRE_MSSQL"))
    healthy = (backend == "MssqlStore") if required else True
    return {
        "service": SERVICE,
        "version": VERSION,
        "status": "healthy" if healthy else "degraded",
        "backend": backend,
        "mssqlConfigured": dbmod.mssql_configured(),
        "mssqlConnected": dbmod.get_connection() is not None,
        "requireMssql": required,
        "durable": backend == "MssqlStore",
        "eventBus": "service-bus" if _publisher._sb_sender else "stdout",
    }


# ------------------------------------------------------------------- agents


@app.post("/api/v1/agents", status_code=201)
def register_agent(req: models.AgentRegisterRequest) -> Dict[str, Any]:
    return _call(_registry.register, req)


@app.get("/api/v1/agents")
def list_agents(
    status: Optional[str] = None,
    kind: Optional[str] = None,
    domain: Optional[str] = None,
) -> Dict[str, Any]:
    return {"agents": _call(_registry.list, status, kind, domain)}


@app.get("/api/v1/agents/{agent_id}")
def get_agent(agent_id: str) -> Dict[str, Any]:
    return _call(_registry.get, agent_id)


@app.post("/api/v1/agents/{agent_id}/activate")
def activate_agent(agent_id: str, actor: str = "api") -> Dict[str, Any]:
    return _call(_registry.activate, agent_id, actor)


@app.post("/api/v1/agents/{agent_id}/suspend")
def suspend_agent(agent_id: str, reason: str, actor: str = "api") -> Dict[str, Any]:
    return _call(_registry.suspend, agent_id, actor, reason)


@app.post("/api/v1/agents/{agent_id}/heartbeat")
def agent_heartbeat(agent_id: str, actor: str = "agent") -> Dict[str, Any]:
    return _call(_registry.heartbeat, agent_id, actor)


@app.get("/api/v1/agents/{agent_id}/capabilities")
def agent_capabilities(agent_id: str) -> Dict[str, Any]:
    return _call(_capabilities.catalogue, agent_id)


@app.get("/api/v1/registry/participation")
def participation() -> Dict[str, Any]:
    return _call(_registry.participation_matrix)


@app.get("/api/v1/registry/match")
def match(tags: str, domains: Optional[str] = None) -> Dict[str, Any]:
    tag_list = [t for t in tags.split(",") if t]
    domain_list = [d for d in (domains or "").split(",") if d]
    return {"matches": _call(_registry.match_capabilities, tag_list, domain_list)}


# ----------------------------------------------------------------- feedback


@app.post("/api/v1/feedback", status_code=201)
def submit_feedback(req: models.FeedbackSubmitRequest) -> Dict[str, Any]:
    return _call(_feedback.submit_feedback, req)


@app.post("/api/v1/outcomes", status_code=201)
def report_outcome(req: models.OutcomeReportRequest) -> Dict[str, Any]:
    return _call(_feedback.report_outcome, req)


@app.get("/api/v1/agents/{agent_id}/learning-status")
def learning_status(agent_id: str) -> Dict[str, Any]:
    return _call(_feedback.learning_status, agent_id)


@app.get("/api/v1/agents/{agent_id}/evaluation-status")
def evaluation_status(agent_id: str) -> Dict[str, Any]:
    return _call(_feedback.evaluation_status, agent_id)


# ---------------------------------------------------------------- knowledge


@app.post("/api/v1/knowledge", status_code=201)
def submit_knowledge(req: models.KnowledgeSubmitRequest) -> Dict[str, Any]:
    return _call(_knowledge.submit, req)


@app.post("/api/v1/knowledge/{knowledge_id}/validate")
def validate_knowledge(knowledge_id: str, actor: str = "api") -> Dict[str, Any]:
    return _call(_knowledge.validate, knowledge_id, actor)


@app.post("/api/v1/knowledge/{knowledge_id}/classify")
def classify_knowledge(
    knowledge_id: str, actor: str = "api", classifications: Optional[str] = None
) -> Dict[str, Any]:
    cls = [c for c in (classifications or "").split(",") if c] or None
    return _call(_knowledge.classify, knowledge_id, actor, cls)


@app.post("/api/v1/knowledge/{knowledge_id}/index")
def index_knowledge(knowledge_id: str, actor: str = "api") -> Dict[str, Any]:
    return _call(_knowledge.index, knowledge_id, actor)


@app.post("/api/v1/knowledge/freshness-sweep")
def freshness_sweep() -> Dict[str, Any]:
    return _call(_knowledge.freshness_sweep)


@app.get("/api/v1/knowledge/search")
def search_knowledge(
    q: Optional[str] = None,
    classifications: Optional[str] = None,
    tenantId: Optional[str] = None,
) -> Dict[str, Any]:
    cls = [c for c in (classifications or "").split(",") if c] or None
    return {"results": _call(_knowledge.search, q, cls, tenantId)}


# ------------------------------------------------------------------- memory


@app.post("/api/v1/memory", status_code=201)
def write_memory(req: models.MemoryWriteRequest) -> Dict[str, Any]:
    return _call(_memory.write, req)


@app.get("/api/v1/agents/{agent_id}/memory")
def read_memory(
    agent_id: str,
    tier: Optional[str] = None,
    minRelevance: float = 0.0,
    requesterTenant: Optional[str] = None,
) -> Dict[str, Any]:
    return {
        "memory": _call(_memory.read, agent_id, tier, minRelevance, requesterTenant)
    }


@app.post("/api/v1/memory/expire-sweep")
def expire_sweep() -> Dict[str, Any]:
    return _call(_memory.expire_sweep)


@app.get("/api/v1/memory/contradictions")
def contradictions() -> Dict[str, Any]:
    return {"contradictions": _call(_memory.contradictions)}


# ------------------------------------------------------------- improvements


@app.post("/api/v1/improvements", status_code=201)
def propose_improvement(req: models.ImprovementCandidateRequest) -> Dict[str, Any]:
    return _call(_evolution.propose, req)


@app.post("/api/v1/improvements/{improvement_id}/transition")
def transition_improvement(
    improvement_id: str, req: models.ImprovementTransitionRequest
) -> Dict[str, Any]:
    return _call(_evolution.transition, improvement_id, req)


@app.post("/api/v1/improvements/{improvement_id}/rollback")
def rollback_improvement(
    improvement_id: str, reason: str, actor: str = "api"
) -> Dict[str, Any]:
    return _call(_evolution.rollback, improvement_id, actor, reason)


@app.get("/api/v1/improvements")
def list_improvements(
    stage: Optional[str] = None, targetAgentId: Optional[str] = None
) -> Dict[str, Any]:
    return {"improvements": _call(_evolution.list, stage, targetAgentId)}


# ------------------------------------------------------------- models/route


@app.post("/api/v1/models", status_code=201)
def register_model(req: models.ModelRegisterRequest) -> Dict[str, Any]:
    return _call(_models.register, req)


@app.get("/api/v1/models")
def list_models(status: Optional[str] = None) -> Dict[str, Any]:
    return {"models": _call(_models.list, status)}


@app.post("/api/v1/models/{model_id}/evaluate")
def evaluate_model(
    model_id: str,
    version: str,
    evalScore: float,
    driftScore: Optional[float] = None,
    actor: str = "api",
) -> Dict[str, Any]:
    return _call(
        _models.record_evaluation, model_id, version, evalScore, driftScore, actor
    )


@app.post("/api/v1/routing/route")
def route(req: models.RouteRequest) -> Dict[str, Any]:
    return _call(_router.route, req)


# -------------------------------------------------------------- experiments


@app.post("/api/v1/experiments", status_code=201)
def create_experiment(req: models.ExperimentCreateRequest) -> Dict[str, Any]:
    return _call(_experiments.create, req)


@app.post("/api/v1/experiments/{exp_id}/metrics")
def experiment_metrics(
    exp_id: str, arm: str, metrics: Dict[str, Any], actor: str = "api"
) -> Dict[str, Any]:
    return _call(_experiments.record_metrics, exp_id, arm, metrics, actor)


@app.post("/api/v1/experiments/{exp_id}/transition")
def experiment_transition(
    exp_id: str, toStatus: str, approvalRef: Optional[str] = None, actor: str = "api"
) -> Dict[str, Any]:
    return _call(_experiments.transition, exp_id, toStatus, actor, approvalRef)


@app.get("/api/v1/experiments")
def list_experiments(status: Optional[str] = None) -> Dict[str, Any]:
    return {"experiments": _call(_experiments.list, status)}


# ----------------------------------------------------------------- learning


@app.post("/api/v1/learning/share")
def share_knowledge(
    knowledgeId: str, fromAgent: str, toAgent: str, actor: str = "api"
) -> Dict[str, Any]:
    return _call(_learning.share_knowledge, knowledgeId, fromAgent, toAgent, actor)


@app.get("/api/v1/learning/collaboration")
def collaboration() -> Dict[str, Any]:
    return _call(_learning.collaboration_report)


@app.get("/api/v1/learning/specialists")
def specialists(tags: str, domains: Optional[str] = None) -> Dict[str, Any]:
    return {
        "specialists": _call(
            _learning.recommend_specialists,
            [t for t in tags.split(",") if t],
            [d for d in (domains or "").split(",") if d] or None,
        )
    }


@app.get("/api/v1/learning/training-eligibility/{agent_id}")
def training_eligibility(
    agent_id: str, modelId: Optional[str] = None, version: Optional[str] = None
) -> Dict[str, Any]:
    return _call(_federated.training_eligibility, agent_id, modelId, version)


@app.post("/api/v1/learning/aggregation-plan")
def aggregation_plan(req: models.AggregationPlanRequest) -> Dict[str, Any]:
    return _call(_federated.aggregation_plan, req.participantIds)


# --------------------------------------------------------------- predictive


@app.get("/api/v1/agents/{agent_id}/failure-risk")
def failure_risk(agent_id: str) -> Dict[str, Any]:
    return _call(_predictive.failure_risk, agent_id)


class PredictionBody(BaseModel):
    subject: str = Field(min_length=1)
    subjectRef: str = Field(min_length=1)
    risk: str = Field(min_length=1)
    confidence: float = Field(ge=0, le=1)
    evidenceRefs: list = Field(min_length=1)
    simulated: bool = False
    actor: str = Field(min_length=1)


@app.post("/api/v1/predictions", status_code=201)
def publish_prediction(req: PredictionBody) -> Dict[str, Any]:
    return _call(
        _predictive.publish_prediction,
        req.subject,
        req.subjectRef,
        req.risk,
        req.confidence,
        req.evidenceRefs,
        req.actor,
        req.simulated,
    )


@app.get("/api/v1/predictions/drift")
def drift_report() -> Dict[str, Any]:
    return {"drift": _call(_predictive.drift_report)}


@app.get("/api/v1/predictions/regressions")
def regressions() -> Dict[str, Any]:
    return {"regressions": _call(_predictive.regression_candidates)}


@app.get("/api/v1/improvements/{improvement_id}/safety")
def safety(improvement_id: str) -> Dict[str, Any]:
    return _call(_predictive.safety_evaluation, improvement_id)


# ----------------------------------------------------------------- releases


@app.post("/api/v1/releases", status_code=201)
def start_release(
    subjectKind: str, subjectId: str, actor: str = "api"
) -> Dict[str, Any]:
    return _call(_releases.start_release, subject_kind, subject_id, actor)


@app.post("/api/v1/releases/{release_id}/advance")
def advance_release(
    release_id: str, toState: str, actor: str = "api"
) -> Dict[str, Any]:
    return _call(_releases.advance, release_id, toState, actor)


@app.post("/api/v1/releases/{release_id}/rollback")
def rollback_release(
    release_id: str, reason: str, actor: str = "api"
) -> Dict[str, Any]:
    return _call(_releases.rollback, release_id, actor, reason)


@app.get("/api/v1/releases")
def list_releases(state: Optional[str] = None) -> Dict[str, Any]:
    return {"releases": _call(_releases.list, state)}


# ---------------------------------------------------------------- approvals


@app.post("/api/v1/approvals", status_code=201)
def issue_approval(req: models.ApprovalIssueRequest) -> Dict[str, Any]:
    return _call(_approvals.issue, req)


@app.post("/api/v1/approvals/callback")
def approval_callback(req: models.ApprovalCallbackRequest) -> Dict[str, Any]:
    return _call(_approvals.callback, req)


@app.get("/api/v1/approvals/inbox")
def approval_inbox(state: str = "PENDING") -> Dict[str, Any]:
    return {"inbox": _call(_approvals.inbox, state)}


@app.get("/api/v1/approvals/{approval_id}/card")
def approval_card(approval_id: str) -> Dict[str, Any]:
    return _call(_approvals.render_card, approval_id)


@app.get("/api/v1/agents/{agent_id}/feedback-card")
def feedback_card(agent_id: str, subjectRef: str = "") -> Dict[str, Any]:
    return _call(_approvals.render_feedback_card, agent_id, subjectRef)


# ------------------------------------------------------------------ adapters


@app.get("/api/v1/adapters")
def adapter_catalog() -> Dict[str, Any]:
    return adapters.adapter_catalog()


@app.get("/api/v1/adapters/{provider}/participation")
def adapter_participation(provider: str) -> Dict[str, Any]:
    return adapters.participation_for(provider)


# -------------------------------------------------------------- MCP surface


@app.get("/mcp/tools")
def mcp_tools() -> Dict[str, Any]:
    return _call(_mcp.list_tools)


@app.post("/mcp/invoke/{tool_name}")
def mcp_invoke(tool_name: str, args: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    return _call(_mcp.invoke, tool_name, args)


MCP_PROTOCOL_VERSION = "2025-03-26"
MCP_TOKEN_ENV = "KALEF_MCP_TOKEN"
MCP_JWT_PUBLIC_KEY_ENV = "KORENET_JWT_PUBLIC_KEY"
MCP_JWT_ISSUER = os.getenv("KORENET_JWT_ISSUER", "https://auth.korenet.cloud")
MCP_JWT_AUDIENCE = os.getenv("KORENET_JWT_AUDIENCE", "korenet-fleet")
# Comma-separated JWT `sub` values granted kalef-mcp/mqsga-mcp; empty disables the JWT path.
MCP_JWT_SUBJECTS_ENV = "KALEF_MCP_JWT_SUBJECTS"
# JSON object {keyId: key}; one Key Vault-sourced LICK key per calling agent.
MCP_LICK_KEYS_ENV = "KALEF_MCP_LICK_KEYS"
MCP_LICK_MAX_SKEW_SECONDS = 300
_lick_seen_nonces: Dict[Tuple[str, str], float] = {}
_lick_nonce_lock = threading.Lock()
_HEX_DIGITS = frozenset("0123456789abcdef")

_S = {"type": "string"}
_AGENT = {"agentId": _S}
_FEEDBACK = {
    "agentId": _S,
    "channel": _S,
    "sentiment": _S,
    "outcomeClass": _S,
    "subjectRef": _S,
    "detail": _S,
    "evidenceRefs": {"type": "array", "items": _S},
    "idempotencyKey": _S,
}
MCP_INPUT_SCHEMAS: Dict[str, Dict[str, Any]] = {
    "kpaef_get_campaign_status": {"properties": {"programId": _S}},
    "kpaef_get_task_evidence": {
        "properties": {"missionId": _S},
        "required": ["missionId"],
    },
    "mqsga_get_certification_evidence": {
        "properties": {"improvementId": _S},
        "required": ["improvementId"],
    },
    "agent_submit_feedback": {"properties": _FEEDBACK, "required": ["agentId"]},
    "agent_report_incorrect_output": {"properties": _FEEDBACK, "required": ["agentId"]},
    "agent_submit_correction": {"properties": _FEEDBACK, "required": ["agentId"]},
    "agent_get_evaluation_status": {"properties": _AGENT, "required": ["agentId"]},
    "agent_get_learning_status": {"properties": _AGENT, "required": ["agentId"]},
    "agent_get_recent_improvements": {"properties": _AGENT},
}


def _input_schema(name: str) -> Dict[str, Any]:
    return {"type": "object", **MCP_INPUT_SCHEMAS.get(name, {"properties": {}})}


def _jsonrpc_error(req_id: Any, code: int, message: str) -> Dict[str, Any]:
    return {"jsonrpc": "2.0", "id": req_id, "error": {"code": code, "message": message}}


def _mcp_auth_rejected(reason: str, subject: Optional[str] = None) -> None:
    correlation_id = new_correlation_id()
    payload = {"reason": reason, "subject": subject}
    _log.warning(
        json.dumps(
            {
                "event": "kalef.mcp.auth_rejected",
                "correlationId": correlation_id,
                **payload,
            }
        )
    )
    _publisher.emit("kalef.mcp.auth_rejected", correlation_id, payload, severity="HIGH")


def _fleet_jwt_subject(token: str, public_key: str) -> Optional[str]:
    """RS256 fleet JWT against the unified issuer/audience contract, limited to
    the subjects granted these MCP servers. Returns the subject when allowed."""
    try:
        import jwt  # PyJWT[crypto]

        claims = jwt.decode(
            token,
            public_key,
            algorithms=["RS256"],
            audience=MCP_JWT_AUDIENCE,
            issuer=MCP_JWT_ISSUER,
            options={"require": ["exp", "iat", "iss", "aud", "sub"]},
        )
    except Exception as exc:  # noqa: BLE001 - any verification failure refuses
        _mcp_auth_rejected(f"jwt_invalid:{type(exc).__name__}")
        return None
    subject = str(claims.get("sub", ""))
    granted = {
        s.strip() for s in os.getenv(MCP_JWT_SUBJECTS_ENV, "").split(",") if s.strip()
    }
    if subject not in granted:
        _mcp_auth_rejected("jwt_subject_not_granted", subject)
        return None
    return subject


def _mcp_unauthorised() -> Response:
    return JSONResponse(_jsonrpc_error(None, -32001, "unauthorised"), status_code=401)


def _mcp_authorised(
    authorization: Optional[str],
) -> Tuple[Optional[Response], Optional[str]]:
    """Fail closed: accepts the shared MCP token, or a fleet RS256 JWT whose
    subject is granted these servers; anything else refuses the call.
    Returns ``(refusal, jwt_subject)``; the subject is None on the token path."""
    expected = os.getenv(MCP_TOKEN_ENV, "")
    public_key = os.getenv(MCP_JWT_PUBLIC_KEY_ENV, "")
    if not expected and not public_key:
        return (
            JSONResponse(
                _jsonrpc_error(
                    None,
                    -32001,
                    f"{MCP_TOKEN_ENV} / {MCP_JWT_PUBLIC_KEY_ENV} not configured",
                ),
                status_code=503,
            ),
            None,
        )
    scheme, _, presented = (authorization or "").partition(" ")
    if scheme.lower() == "bearer" and presented:
        if expected and hmac.compare_digest(presented, expected):
            return None, None
        if public_key and presented.count(".") == 2:
            subject = _fleet_jwt_subject(presented, public_key)
            if subject is not None:
                return None, subject
            return _mcp_unauthorised(), None
    _mcp_auth_rejected("credential_missing_or_wrong")
    return _mcp_unauthorised(), None


def _lick_keys() -> Dict[str, str]:
    raw = os.getenv(MCP_LICK_KEYS_ENV, "").strip()
    try:
        keys = json.loads(raw) if raw else {}
    except json.JSONDecodeError:
        return {}
    if not isinstance(keys, dict):
        return {}
    return {
        str(k).strip(): v
        for k, v in keys.items()
        if str(k).strip() and isinstance(v, str) and v
    }


def lick_message(
    timestamp: str, nonce: str, method: str, path: str, body: bytes
) -> bytes:
    """Canonical LICK input: ``{ts}.{nonce}.{METHOD}.{path}.{sha256(body)}``."""
    digest = hashlib.sha256(body).hexdigest()
    return f"{timestamp}.{nonce}.{method.upper()}.{path}.{digest}".encode("utf-8")


def lick_signature(
    key: str, timestamp: str, nonce: str, method: str, path: str, body: bytes
) -> str:
    message = lick_message(timestamp, nonce, method, path, body)
    return hmac.new(key.encode("utf-8"), message, hashlib.sha256).hexdigest()


def _mcp_lick_verified(
    request: Request, body: bytes, subject: Optional[str]
) -> Optional[Response]:
    """Per-agent inbound LICK HMAC-SHA256 check. Fail closed: no keys -> 503;
    missing, unknown, stale, replayed or wrong signature -> 401. On the JWT path
    the signing key id must be the JWT subject."""
    keys = _lick_keys()
    if not keys:
        _mcp_auth_rejected("lick_keys_not_configured")
        return JSONResponse(
            _jsonrpc_error(None, -32001, f"{MCP_LICK_KEYS_ENV} not configured"),
            status_code=503,
        )
    headers = request.headers
    key_id = headers.get("x-kore-lick-keyid", "")
    signature = headers.get("x-kore-lick-signature", "")
    timestamp = headers.get("x-kore-lick-timestamp", "")
    nonce = headers.get("x-kore-lick-nonce", "")

    def refuse(reason: str) -> Response:
        _mcp_auth_rejected(reason, subject or key_id or None)
        return _mcp_unauthorised()

    if not (key_id and signature and timestamp and nonce):
        return refuse("lick_missing")
    if subject is not None and key_id != subject:
        return refuse("lick_key_not_bound_to_subject")
    key = keys.get(key_id)
    if key is None:
        return refuse("lick_key_unknown")
    if not (timestamp.isascii() and timestamp.isdigit() and len(timestamp) <= 12):
        return refuse("lick_timestamp_invalid")
    sent_at = int(timestamp)
    now = time.time()
    if abs(int(now) - sent_at) > MCP_LICK_MAX_SKEW_SECONDS:
        return refuse("lick_timestamp_skew")
    if len(signature) != 64 or not all(c in _HEX_DIGITS for c in signature.lower()):
        return refuse("lick_signature_invalid")
    expected = lick_signature(
        key, timestamp, nonce, request.method, request.url.path, body
    )
    if not hmac.compare_digest(expected, signature.lower()):
        return refuse("lick_signature_invalid")
    with _lick_nonce_lock:
        horizon = now - 2 * MCP_LICK_MAX_SKEW_SECONDS
        for seen in [k for k, at in _lick_seen_nonces.items() if at < horizon]:
            del _lick_seen_nonces[seen]
        if (key_id, nonce) in _lick_seen_nonces:
            return refuse("lick_nonce_replayed")
        _lick_seen_nonces[(key_id, nonce)] = now
    return None


async def _raw_body(request: Request) -> bytes:
    return await request.body()


def _mcp_guard(
    request: Request, raw: bytes, authorization: Optional[str]
) -> Optional[Response]:
    denied, subject = _mcp_authorised(authorization)
    if denied is not None:
        return denied
    return _mcp_lick_verified(request, raw, subject)


def _mcp_rpc(body: Any, prefix: str, server_name: str) -> Optional[Dict[str, Any]]:
    """Minimal MCP JSON-RPC over HTTP backed by the same McpToolSurface as /mcp/invoke.

    ``prefix`` scopes the served catalog (e.g. ``mqsga_``); a tool outside it is
    refused, so a scoped endpoint never reaches beyond its own tools.
    """
    if not isinstance(body, dict) or body.get("jsonrpc") != "2.0":
        return _jsonrpc_error(None, -32600, "invalid JSON-RPC request")
    req_id = body.get("id")
    method = body.get("method")
    params = body.get("params") or {}
    if req_id is None:
        return None
    tools = [t for t in _mcp.list_tools()["tools"] if t["name"].startswith(prefix)]
    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "protocolVersion": MCP_PROTOCOL_VERSION,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": server_name, "version": VERSION},
            },
        }
    if method == "ping":
        return {"jsonrpc": "2.0", "id": req_id, "result": {}}
    if method == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "tools": [
                    {
                        "name": t["name"],
                        "description": t.get("description", ""),
                        "inputSchema": _input_schema(t["name"]),
                        "annotations": {"readOnlyHint": t.get("tier") == "Read"},
                    }
                    for t in tools
                ]
            },
        }
    if method == "tools/call":
        name = params.get("name")
        tiers = {t["name"]: t.get("tier") for t in tools}
        if name not in tiers:
            return _jsonrpc_error(req_id, -32602, f"unknown tool {name}")
        raw_args = params.get("arguments") or {}
        if not isinstance(raw_args, dict):
            return _jsonrpc_error(req_id, -32602, "arguments must be an object")
        args = dict(raw_args)
        if tiers[name] != "Read":
            # The bearer token authenticates the server, not a person, so the
            # caller may not pick the attribution recorded on a write.
            args["submittedBy"] = server_name
        correlation_id = new_correlation_id()
        try:
            result = _mcp.invoke(name, args)
        except Exception as exc:  # surfaced as a tool error, never a silent success
            _log.error(
                json.dumps(
                    {
                        "event": "kalef.mcp.tool_failed",
                        "tool": name,
                        "correlationId": correlation_id,
                        "error": type(exc).__name__,
                    }
                )
            )
            _publisher.emit(
                "kalef.mcp.tool_failed",
                correlation_id,
                {
                    "server": server_name,
                    "tool": name,
                    "error": type(exc).__name__,
                    "message": str(exc),
                },
                severity="HIGH",
            )
            return {
                "jsonrpc": "2.0",
                "id": req_id,
                "result": {
                    "isError": True,
                    "content": [
                        {
                            "type": "text",
                            "text": json.dumps(
                                {
                                    "error": type(exc).__name__,
                                    "message": str(exc),
                                    "correlationId": correlation_id,
                                }
                            ),
                        }
                    ],
                },
            }
        return {
            "jsonrpc": "2.0",
            "id": req_id,
            "result": {
                "isError": "error" in result,
                "content": [{"type": "text", "text": json.dumps(result, default=str)}],
            },
        }
    return _jsonrpc_error(req_id, -32601, f"method not found: {method}")


@app.post("/mcp")
def mcp_rpc(
    request: Request,
    body: Any = Body(None),
    raw: bytes = Depends(_raw_body),
    authorization: Optional[str] = Header(None),
) -> Response:
    denied = _mcp_guard(request, raw, authorization)
    if denied is not None:
        return denied
    reply = _mcp_rpc(body, "", "kalef-mcp")
    return Response(status_code=202) if reply is None else JSONResponse(reply)


@app.post("/mqsga/mcp")
def mqsga_mcp_rpc(
    request: Request,
    body: Any = Body(None),
    raw: bytes = Depends(_raw_body),
    authorization: Optional[str] = Header(None),
) -> Response:
    denied = _mcp_guard(request, raw, authorization)
    if denied is not None:
        return denied
    reply = _mcp_rpc(body, "mqsga_", "mqsga-mcp")
    return Response(status_code=202) if reply is None else JSONResponse(reply)


# ---------------------------------------------------------------- dashboard


@app.get("/api/v1/dashboard")
def dashboard() -> Dict[str, Any]:
    agents = _store.find("agent")
    imps = _store.find("improvement")
    return {
        "agents": {
            "total": len(agents),
            "active": len([a for a in agents if a.get("status") == "ACTIVE"]),
            "learningEligible": len(
                [a for a in agents if a.get("trainingEligibility") != "NONE"]
            ),
        },
        "feedback": {"count": len(_store.find("feedback"))},
        "outcomes": {"count": len(_store.find("outcome"))},
        "knowledge": {"indexed": len(_store.find("knowledge", status="INDEXED"))},
        "memory": {
            "records": len(_store.find("memory")),
            "contradictions": len(_store.find("memory", contradictionFlag=True)),
        },
        "improvements": {
            "total": len(imps),
            "certified": len([i for i in imps if i.get("stage") == "CERTIFIED"]),
            "inPipeline": len(
                [i for i in imps if i.get("stage") not in models.IMPROVEMENT_TERMINAL]
            ),
        },
        "models": {"registered": len(_store.find("model"))},
        "experiments": {"total": len(_store.find("experiment"))},
        "approvals": {"pending": len(_store.find("approval", state="PENDING"))},
        "releases": {
            "active": len(
                [
                    r
                    for r in _store.find("release")
                    if r.get("state") in ("STAGING", "CANARY", "MEASURING")
                ]
            )
        },
        "predictions": {"published": len(_store.find("prediction"))},
        "participation": _registry.participation_matrix(),
        "adapters": list(adapters.ADAPTERS.keys()),
    }


@app.get("/api/v1/audit")
def audit(
    entity: Optional[str] = None, entityId: Optional[str] = None
) -> Dict[str, Any]:
    return {"history": _call(_store.list_history, entity, entityId)}
