"""Offline harness for RB-DEUTSCHE-USDT10K-ULL-KRAKEN-001.

Proves, with zero network access:
  - exact confirmation-phrase gate (never paraphrased)
  - execution-intent object validation
  - forbidden outcome-writing parameter refusal (NO_INTERNAL_MINT)
  - dry-run is the default and submits ZERO state-changing calls (no POSTs at all)
  - ambiguous-outcome classification (timeout mid-POST / unreadable ack NEVER success)
  - handler refusals distinct from transport ambiguity
  - phase isolation / STOP_ON_FIRST_FAILURE
  - execute mode aborted unless every preflight gate PASSes
"""

import io
import json
import os
import sys
import contextlib

import pytest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "runbooks"))

import importlib
rb = importlib.import_module("RB-DEUTSCHE-USDT10K-ULL-KRAKEN-001")

RB = rb.RUNBOOK_ID
PHRASE = rb.CONFIRMATION_PHRASE
INTENT = {"runbookId": RB, "requestedAction": rb.REQUESTED_ACTION}

HEALTH_OK = {"success": True, "failGated": True, "status": "ready", "ready": True,
             "ullReachable": True, "overrideArmed": True}
BALANCE_OK = {"spendable": 50000.0, "assets": {"USDT": 50000.0}}


class FakeTransport:
    """Programmable offline transport recording every call."""

    def __init__(self, routes=None, default=(0, {"error": "offline"}, "transport")):
        self.routes = routes or {}
        self.default = default
        self.calls = []

    def request(self, method, url, payload=None, headers=None, timeout=60):
        self.calls.append({"method": method, "url": url, "payload": payload})
        key = (method, url.split("korenet.cloud")[-1])
        for (m, frag), resp in self.routes.items():
            if m == method and frag in url:
                return resp(self, payload) if callable(resp) else resp
        return self.default

    def posts(self):
        return [c for c in self.calls if c["method"] == "POST"]


def green_routes():
    return {
        ("GET", "blockchain-bridge/health"): (200, dict(HEALTH_OK), "ok"),
        ("GET", "blockchain-bridge/readiness"): (200, dict(HEALTH_OK), "ok"),
        ("GET", "aggregated-balance"): (200, dict(BALANCE_OK), "ok"),
    }


def valid_params(**over):
    p = {"executionIntentObject": dict(INTENT), "approvedExecution": True,
         "krakenWithdrawalKey": "Ak", "operatorId": "bryan@korenet.cloud"}
    p.update(over)
    return p


@pytest.fixture(autouse=True)
def pass_gates(monkeypatch, tmp_path):
    """Make evidence/secrets gates deterministic offline."""
    monkeypatch.setattr(rb, "EVIDENCE_DIR", tmp_path)
    monkeypatch.setattr(rb, "check_kraken_secrets_exist",
                        lambda: {"gate": "krakenSecretsExistence", "status": "PASS",
                                 "found": {"KRAKEN_API_KEY": "KRAKEN-API-KEY"}, "missing": []})
    ev = tmp_path
    for rel in rb.SOVEREIGN_EVIDENCE_ARTIFACTS.values():
        f = ev / rel
        f.parent.mkdir(parents=True, exist_ok=True)
        if "full-onboard" in rel:
            content = {"bankSlug": "deutsche-bank", "swiftBic": "DEUTDEFF",
                       "dryRun": False,
                       "results": [{"slug": "deutsche-bank", "overallOk": True}]}
        else:
            content = {"bankSlug": "deutsche-bank", "swiftBic": "DEUTDEFF",
                       "sovereignStackOverride": True}
        f.write_text(json.dumps(content))
    yield


def run_rb(phrase=PHRASE, params=None, transport=None, cli_execute=None, monkeypatch=None):
    transport = transport or FakeTransport(green_routes())
    if monkeypatch is not None:
        monkeypatch.setattr(rb, "resolve_fleet_jwt", lambda: ("fake-jwt", "test"))
        monkeypatch.delenv("KORENET_RUNBOOK_ID", raising=False)
        monkeypatch.delenv("KORENET_CONFIRMATION_PHRASE", raising=False)
    buf = io.StringIO()
    code = None
    with contextlib.redirect_stdout(buf):
        try:
            rb.execute(phrase, correlation_id="test-corr-0001", cli_execute=cli_execute,
                       transport=transport, api_base="https://api.korenet.cloud",
                       params_override=params if params is not None else valid_params())
        except SystemExit as exc:
            code = exc.code
    out = buf.getvalue()
    try:
        result = json.loads(out)
    except json.JSONDecodeError:
        result = {"_raw": out}
    return result, code, transport


# --- confirmation phrase gate -------------------------------------------------

def test_exact_phrase_required_wrong(monkeypatch):
    result, code, _ = run_rb(phrase="CONFIRM RUNBOOK EXECUTION: RB-OTHER", monkeypatch=monkeypatch)
    assert code == 2
    assert "confirmation phrase mismatch" in result["reason"]
    assert result["securityEvent"]["code"] == "RUNBOOK_CONFIRMATION_MISMATCH"


def test_paraphrased_phrase_rejected(monkeypatch):
    result, code, _ = run_rb(phrase=PHRASE.lower(), monkeypatch=monkeypatch)
    assert code == 2
    result2, code2, _ = run_rb(phrase=PHRASE + " ", monkeypatch=monkeypatch)  # trailing space stripped but inner mutation next
    result3, code3, _ = run_rb(phrase="CONFIRM RUNBOOK EXECUTION RB-DEUTSCHE-USDT10K-ULL-KRAKEN-001", monkeypatch=monkeypatch)
    assert code3 == 2


def test_missing_phrase_rejected(monkeypatch):
    result, code, _ = run_rb(phrase="", monkeypatch=monkeypatch)
    assert code == 2


# --- forbidden params / intent -------------------------------------------------

@pytest.mark.parametrize("bad", ["vaultCredit", "markSettled", "internalMint", "forceSuccess",
                                 "txHash", "krakenApiSecret", "skipPreflight", "autoRetry",
                                 "treatAmbiguousAsSuccess", "balance"])
def test_forbidden_parameters_refused(monkeypatch, bad):
    result, code, _ = run_rb(params=valid_params(**{bad: True}), monkeypatch=monkeypatch)
    assert code == 2
    assert "NO_INTERNAL_MINT" in result["reason"]


def test_missing_execution_intent(monkeypatch):
    p = valid_params()
    del p["executionIntentObject"]
    result, code, _ = run_rb(params=p, monkeypatch=monkeypatch)
    assert code == 2
    assert "executionIntentObject is required" in result["reason"]


def test_wrong_intent_action(monkeypatch):
    p = valid_params(executionIntentObject={"runbookId": RB, "requestedAction": "FUND_VAULT"})
    result, code, _ = run_rb(params=p, monkeypatch=monkeypatch)
    assert code == 2
    assert "execution intent mismatch" in result["reason"]


def test_amount_deviation_refused(monkeypatch):
    result, code, _ = run_rb(params=valid_params(amount=9999), monkeypatch=monkeypatch)
    assert code == 2
    assert "amount must be exactly" in result["reason"]


# --- dry-run default + zero submission proof -----------------------------------

def test_dry_run_is_default(monkeypatch):
    result, code, transport = run_rb(params=valid_params(), monkeypatch=monkeypatch)
    assert result["dryRun"] is True
    assert code == 0
    assert result["status"] == "DRY_RUN_COMPLETE"


def test_dry_run_zero_submissions(monkeypatch):
    """Preflight may issue read-only GETs but NEVER a single POST."""
    result, code, transport = run_rb(params=valid_params(), monkeypatch=monkeypatch)
    assert transport.posts() == [], f"dry-run submitted POSTs: {transport.posts()}"
    assert result["submissions"] == []
    gets = [c for c in transport.calls if c["method"] == "GET"]
    assert any("blockchain-bridge/health" in c["url"] for c in gets)
    assert any("aggregated-balance" in c["url"] for c in gets)


def test_dry_run_evidence_sealed(monkeypatch):
    result, code, _ = run_rb(params=valid_params(), monkeypatch=monkeypatch)
    assert "evidenceSeal" in result
    assert "evidencePath" in result
    gates = result["preflight"]["gates"]
    for name in ("sovereignEvidence", "pairingConfig", "ullBridgeHealth",
                 "krakenSecretsExistence", "sourceVaultBalance"):
        assert name in gates


def test_dry_run_honest_on_ull_unreachable(monkeypatch):
    routes = green_routes()
    degraded = dict(HEALTH_OK, ullReachable=False, status="degraded_ready")
    routes[("GET", "blockchain-bridge/readiness")] = (200, degraded, "ok")
    result, code, transport = run_rb(params=valid_params(), transport=FakeTransport(routes),
                                     monkeypatch=monkeypatch)
    assert result["preflight"]["gates"]["ullBridgeHealth"]["status"] == "FAIL"
    assert result["status"] == "DRY_RUN_GATES_NOT_GREEN"
    assert code == 4
    assert transport.posts() == []


def test_dry_run_honest_on_401_balance(monkeypatch):
    routes = green_routes()
    routes[("GET", "aggregated-balance")] = (401, {"error": "unauthorized"}, "ok")
    result, code, transport = run_rb(params=valid_params(), transport=FakeTransport(routes),
                                     monkeypatch=monkeypatch)
    gate = result["preflight"]["gates"]["sourceVaultBalance"]
    assert gate["status"] == "UNVERIFIABLE"
    assert "401" in gate["problem"]
    assert result["preflight"]["overall"] == "UNVERIFIABLE"
    assert code == 4


# --- execute mode gates ---------------------------------------------------------

def test_execute_aborted_when_preflight_not_green(monkeypatch):
    routes = green_routes()
    routes[("GET", "aggregated-balance")] = (401, {"error": "unauthorized"}, "ok")
    t = FakeTransport(routes)
    result, code, _ = run_rb(params=valid_params(execute=True, dryRun=False),
                             transport=t, cli_execute=True, monkeypatch=monkeypatch)
    assert result["status"] == "ABORTED_PREFLIGHT"
    assert code == 3
    assert t.posts() == [], "aborted execute must submit nothing"


def test_execute_requires_approved_execution(monkeypatch):
    p = valid_params(execute=True, dryRun=False)
    p["approvedExecution"] = False
    result, code, t = run_rb(params=p, cli_execute=True, monkeypatch=monkeypatch)
    assert result["dryRun"] is True  # falls back to dry-run, never live
    assert t.posts() == []


# --- ambiguous-outcome classification -------------------------------------------

def success_post_routes():
    routes = green_routes()

    def ok(t, payload):
        return (200, {"success": True, "transferId": "tx-1"}, "ok")
    for frag in ("transfer-usdt", "blockchain-bridge/anchor", "blockchain-bridge/sync",
                 "blockchain-bridge/bridge", "blockchain-bridge/reconcile",
                 "blockchain-bridge/broadcast", "vale/crypto-transfer"):
        routes[("POST", frag)] = ok
    return routes


def test_execute_success_path(monkeypatch):
    t = FakeTransport(success_post_routes())
    result, code, _ = run_rb(params=valid_params(execute=True, dryRun=False),
                             transport=t, cli_execute=True, monkeypatch=monkeypatch)
    assert result["status"] == "COMPLETED", json.dumps(result)[:800]
    assert code == 0
    post_frags = [c["url"] for c in t.posts()]
    assert any("transfer-usdt" in u for u in post_frags)
    for verb in ("anchor", "sync", "bridge", "reconcile", "broadcast"):
        assert any(f"blockchain-bridge/{verb}" in u for u in post_frags), verb
    assert any("vale/crypto-transfer" in u for u in post_frags)


def test_ambiguous_transport_timeout_never_success(monkeypatch):
    """Timeout mid-POST on vault draw => AMBIGUOUS, halt, no retry, no later phases."""
    routes = success_post_routes()
    routes[("POST", "transfer-usdt")] = (0, {"error": "timed out"}, "transport")
    t = FakeTransport(routes)
    result, code, _ = run_rb(params=valid_params(execute=True, dryRun=False),
                             transport=t, cli_execute=True, monkeypatch=monkeypatch)
    assert result["status"] == "HALTED_AMBIGUOUS"
    assert result["requiresHumanReview"] is True
    assert code == 3
    draws = [c for c in t.posts() if "transfer-usdt" in c["url"]]
    assert len(draws) == 1, "ambiguous financial op must never be auto-retried"
    assert not any("blockchain-bridge" in c["url"] for c in t.posts()), "phase isolation violated"
    assert not any("vale" in c["url"] for c in t.posts())


def test_unreadable_ack_is_ambiguous(monkeypatch):
    routes = success_post_routes()
    routes[("POST", "transfer-usdt")] = (200, {"_raw": "<html>garbled"}, "unparseable_body")
    t = FakeTransport(routes)
    result, code, _ = run_rb(params=valid_params(execute=True, dryRun=False),
                             transport=t, cli_execute=True, monkeypatch=monkeypatch)
    assert result["status"] == "HALTED_AMBIGUOUS"


def test_handler_refusal_distinct_from_ambiguity(monkeypatch):
    routes = success_post_routes()
    routes[("POST", "transfer-usdt")] = (422, {"success": False, "error": "insufficient spendable"}, "ok")
    t = FakeTransport(routes)
    result, code, _ = run_rb(params=valid_params(execute=True, dryRun=False),
                             transport=t, cli_execute=True, monkeypatch=monkeypatch)
    assert result["status"] == "HALTED_REFUSED"
    assert "distinct from transport" in result["reason"]
    draws = [c for c in t.posts() if "transfer-usdt" in c["url"]]
    assert len(draws) == 1


def test_stop_on_first_failure_bridge_chain(monkeypatch):
    """If bridge verb 'sync' is refused, bridge/reconcile/broadcast and kraken never run."""
    routes = success_post_routes()
    routes[("POST", "blockchain-bridge/sync")] = (500, {"error": "ull down"}, "ok")
    t = FakeTransport(routes)
    result, code, _ = run_rb(params=valid_params(execute=True, dryRun=False),
                             transport=t, cli_execute=True, monkeypatch=monkeypatch)
    posts = [c["url"] for c in t.posts()]
    assert any("anchor" in u for u in posts)
    assert any("sync" in u for u in posts)
    sync_idx = next(i for i, u in enumerate(posts) if "sync" in u)
    after = posts[sync_idx + 1:]
    assert not any("blockchain-bridge/bridge" in u for u in after)
    assert not any("reconcile" in u for u in after)
    assert not any("broadcast" in u for u in after)
    assert not any("vale" in u for u in after)
    assert result["status"] in ("HALTED_REFUSED", "HALTED_AMBIGUOUS")
    assert code == 3


def test_classification_matrix():
    assert rb.classify_phase_outcome(0, {"error": "x"}, "transport") == "AMBIGUOUS_TRANSPORT"
    assert rb.classify_phase_outcome(200, {}, "unparseable_body") == "AMBIGUOUS_UNREADABLE_ACK"
    assert rb.classify_phase_outcome(200, {"success": True}, "ok") == "SUCCESS"
    assert rb.classify_phase_outcome(200, {"success": False}, "ok") == "REFUSED"
    assert rb.classify_phase_outcome(409, {"error": "dup"}, "ok") == "REFUSED"
    assert rb.classify_phase_outcome(500, {"error": "x"}, "ok") == "AMBIGUOUS_SERVER_ERROR"
    assert rb.classify_phase_outcome(500, {"executed": False}, "ok") == "REFUSED"


if __name__ == "__main__":
    sys.exit(pytest.main([__file__, "-v"]))


# --- probe semantics corrections (2026-12-19) -----------------------------------

def test_vault_balance_prefers_v1_vaults_endpoint(monkeypatch):
    """The verified live read path /api/v1/vaults/{id} is tried first; when it
    answers 200 the aggregated-balance fallback is never called."""
    routes = green_routes()
    routes[("GET", "api/v1/vaults/")] = (200, {"balance": 12240000000, "currency": "USDT"}, "ok")
    del routes[("GET", "aggregated-balance")]
    t = FakeTransport(routes)
    result, code, _ = run_rb(params=valid_params(), transport=t, monkeypatch=monkeypatch)
    gate = result["preflight"]["gates"]["sourceVaultBalance"]
    assert gate["status"] == "PASS"
    assert gate["balanceField"] == "balance"
    assert gate["spendableUsdt"] == 12240000000
    assert not any("aggregated-balance" in c["url"] for c in t.calls)


def test_health_probe_shallow_ullreachability_not_gate_failure(monkeypatch):
    """/health never performs the ULL reachability check server-side, so its
    structural ullReachable:false must not fail the gate when readiness is green."""
    routes = green_routes()
    shallow = dict(HEALTH_OK, ullReachable=False)
    routes[("GET", "blockchain-bridge/health")] = (200, shallow, "ok")
    result, code, _ = run_rb(params=valid_params(), transport=FakeTransport(routes),
                             monkeypatch=monkeypatch)
    assert result["preflight"]["gates"]["ullBridgeHealth"]["status"] == "PASS"
    assert result["status"] == "DRY_RUN_COMPLETE"


def test_readiness_ull_unreachable_fails_without_degraded(monkeypatch):
    """The deep readiness probe remains the reachability control: ullReachable:false
    there fails the gate even when no degraded status string is present."""
    routes = green_routes()
    unreach = dict(HEALTH_OK, ullReachable=False)
    routes[("GET", "blockchain-bridge/readiness")] = (200, unreach, "ok")
    result, code, transport = run_rb(params=valid_params(), transport=FakeTransport(routes),
                                     monkeypatch=monkeypatch)
    gate = result["preflight"]["gates"]["ullBridgeHealth"]
    assert gate["status"] == "FAIL"
    assert gate["probes"]["readiness"]["ok"] is False
    assert transport.posts() == []


# --- dynamic sovereign evidence resolution (2026-12-19) -------------------------

def _write_json(path, payload):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload))


def test_evidence_newest_artifact_wins(monkeypatch, tmp_path):
    """A fresh genuine artifact must satisfy the gate even when the original
    May correlation is absent or older."""
    monkeypatch.setattr(rb, "EVIDENCE_DIR", tmp_path)
    base = tmp_path / "full_bank_onboarding"
    fresh = {"dryRun": False, "results": [{"slug": "deutsche-bank", "overallOk": True}]}
    _write_json(base / "full-onboard-SOV-REVERIFY-20261219-DEUTSCHE.json", fresh)
    _write_json(base / "board_signoffs" / "deutsche-bank-SOV-REVERIFY-20261219-DEUTSCHE.json",
                {"bankSlug": "deutsche-bank", "swiftBic": "DEUTDEFF"})
    _write_json(tmp_path / "global_activations" / "global-SOV-REVERIFY-20261219-DEUTSCHE.json",
                {"dryRun": False})
    gate = rb.check_sovereign_evidence({})
    assert gate["status"] == "PASS", gate


def test_evidence_rejects_dry_run_artifacts(monkeypatch, tmp_path):
    """A dry-run onboarding report is evidence of nothing and must fail the gate."""
    monkeypatch.setattr(rb, "EVIDENCE_DIR", tmp_path)
    base = tmp_path / "full_bank_onboarding"
    _write_json(base / "full-onboard-X.json",
                {"dryRun": True, "results": [{"slug": "deutsche-bank", "overallOk": True}]})
    _write_json(base / "board_signoffs" / "deutsche-bank-X.json",
                {"bankSlug": "deutsche-bank", "swiftBic": "DEUTDEFF"})
    _write_json(tmp_path / "global_activations" / "global-X.json", {"dryRun": False})
    gate = rb.check_sovereign_evidence({})
    assert gate["status"] == "FAIL"
    assert gate["artifacts"]["fullOnboarding"]["valid"] is False


def test_evidence_rejects_failed_onboarding(monkeypatch, tmp_path):
    monkeypatch.setattr(rb, "EVIDENCE_DIR", tmp_path)
    base = tmp_path / "full_bank_onboarding"
    _write_json(base / "full-onboard-X.json",
                {"dryRun": False, "results": [{"slug": "deutsche-bank", "overallOk": False}]})
    _write_json(base / "board_signoffs" / "deutsche-bank-X.json",
                {"bankSlug": "deutsche-bank", "swiftBic": "DEUTDEFF"})
    _write_json(tmp_path / "global_activations" / "global-X.json", {"dryRun": False})
    gate = rb.check_sovereign_evidence({})
    assert gate["status"] == "FAIL"


def test_evidence_correlation_pin(monkeypatch, tmp_path):
    """The operator may pin a specific correlation; other artifacts are ignored."""
    monkeypatch.setattr(rb, "EVIDENCE_DIR", tmp_path)
    base = tmp_path / "full_bank_onboarding"
    good = {"dryRun": False, "results": [{"slug": "deutsche-bank", "overallOk": True}]}
    _write_json(base / "full-onboard-PINME.json", good)
    _write_json(base / "full-onboard-OTHER.json", {"dryRun": True, "results": []})
    _write_json(base / "board_signoffs" / "deutsche-bank-PINME.json",
                {"bankSlug": "deutsche-bank", "swiftBic": "DEUTDEFF"})
    _write_json(tmp_path / "global_activations" / "global-PINME.json", {"dryRun": False})
    gate = rb.check_sovereign_evidence({"sovereignEvidenceCorrelation": "PINME"})
    assert gate["status"] == "PASS", gate
    assert "PINME" in gate["artifacts"]["fullOnboarding"]["path"]
