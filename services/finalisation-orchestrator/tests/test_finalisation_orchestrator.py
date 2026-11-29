# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
import hashlib
import json

import pytest

from canonical import canonicalize, hash_parameters
from envelope import build_unsigned_envelope, envelope_signing_digest, nonce_sha256
from evidence import EvidenceCache, OMEGAFINAL_TERMINAL_FLAGS, parse_register_verdict
from convergence import Action, ConvergencePlanner, load_convergence_map


# -- canonicalization matches the executor's canonicalize() --------------------

def test_canonicalize_sorted_keys_and_compact():
    assert canonicalize({"b": 1, "a": 2}) == '{"a":2,"b":1}'
    assert canonicalize({"x": [{"y": True, "z": None}]}) == '{"x":[{"y":true,"z":null}]}'
    assert canonicalize("s") == '"s"'
    assert canonicalize([1, "a"]) == '[1,"a"]'


def test_canonicalize_rejects_non_finite():
    with pytest.raises(ValueError):
        canonicalize({"n": float("inf")})


def test_hash_parameters_is_sha256_of_canonical():
    params = {"runbookId": "RB-X", "n": 1}
    assert hash_parameters(params) == hashlib.sha256(
        canonicalize(params).encode()
    ).hexdigest()


# -- envelope ------------------------------------------------------------------

def test_envelope_shape_and_lifetime():
    env = build_unsigned_envelope(
        authority_id="finalisation-orchestrator",
        authority_role="convergence-executor",
        source_channel="finalisation-orchestrator",
        runbook_id="RB-X",
        correlation_id="corr",
        parameters={"a": 1},
        lifetime_s=999999,  # clamps to 300s
    )
    assert env["version"] == 1 and env["algorithm"] == "RS256"
    assert env["parametersSha256"] == hash_parameters({"a": 1})
    assert env["nonce"] and nonce_sha256(env) == hashlib.sha256(env["nonce"].encode()).hexdigest()
    from datetime import datetime
    issued = datetime.fromisoformat(env["issuedAt"].replace("Z", "+00:00"))
    expires = datetime.fromisoformat(env["expiresAt"].replace("Z", "+00:00"))
    assert 0 < (expires - issued).total_seconds() <= 300


def test_envelope_digest_is_stable():
    env = build_unsigned_envelope(
        authority_id="a", authority_role="r", source_channel="c",
        runbook_id="RB", correlation_id="corr", parameters={"p": 1},
    )
    assert envelope_signing_digest(env) == envelope_signing_digest(dict(env))


# -- evidence cache ------------------------------------------------------------

def _digest(tag: str) -> str:
    return hashlib.sha256(tag.encode()).hexdigest()


def test_evidence_cache_pins_only_valid_flags():
    cache = EvidenceCache(pinned={
        "CORE_VERIFIED": _digest("ok"),
        "NOT_A_FLAG": _digest("bogus"),
        "DR_VERIFIED": "not-a-digest",
    })
    assert cache.terminal_evidence == {"CORE_VERIFIED": _digest("ok")}


def test_evidence_cache_absorbs_attesting_artifacts():
    result = {
        "status": "NOT_EVIDENCED",
        "evidence": {
            "artifacts": [{
                "terminalFlag": "CORE_VERIFIED",
                "verdict": "UNVERIFIED",
                "independentlyVerified": True,
                "digest": _digest("core-artifact"),
            }],
        },
    }
    cache = EvidenceCache()
    captured = cache.absorb_result(result)
    assert captured == ["CORE_VERIFIED"]
    assert cache.terminal_evidence["CORE_VERIFIED"] == _digest("core-artifact")


def test_evidence_cache_rejects_non_attesting_artifacts():
    result = {"artifacts": [{
        "terminalFlag": "CORE_VERIFIED",
        "verdict": "FAILED",
        "independentlyVerified": True,
        "digest": _digest("bad"),
    }]}
    cache = EvidenceCache()
    assert cache.absorb_result(result) == []
    assert "CORE_VERIFIED" not in cache.terminal_evidence


def test_evidence_cache_requires_independent_verification():
    result = {"artifact": {
        "terminalFlag": "DR_VERIFIED",
        "verdict": "UNVERIFIED",
        "independentlyVerified": False,
        "digest": _digest("not-independent"),
    }}
    cache = EvidenceCache()
    assert cache.absorb_result(result) == []


def test_parse_register_verdict_full():
    flags = {f: "NOT_CLAIMED" for f in OMEGAFINAL_TERMINAL_FLAGS}
    flags["CORE_VERIFIED"] = "VERIFIED"
    result = {
        "terminalState": {
            "claimed": False,
            "verifiedFlagCount": 1,
            "flags": flags,
            "flagEvidence": [
                {"flag": "CORE_VERIFIED", "status": "UNVERIFIED",
                 "evidenceStatus": "UNVERIFIED", "detail": "ok"},
                {"flag": "DR_VERIFIED", "status": "NOT_CLAIMED",
                 "evidenceStatus": "NO_EVIDENCE_SUPPLIED", "detail": "none"},
            ],
        }
    }
    verdict = parse_register_verdict(result)
    assert verdict["claimed"] is False
    assert verdict["flags"]["CORE_VERIFIED"]["status"] == "VERIFIED"
    assert verdict["flags"]["DR_VERIFIED"]["evidenceStatus"] == "NO_EVIDENCE_SUPPLIED"
    # every flag present even if absent from flagEvidence
    assert set(verdict["flags"].keys()) == set(OMEGAFINAL_TERMINAL_FLAGS)


def test_parse_register_verdict_missing_terminal_state():
    verdict = parse_register_verdict({})
    assert verdict["claimed"] is False
    assert all(v["status"] == "NOT_CLAIMED" for v in verdict["flags"].values())


# -- convergence planner -------------------------------------------------------

def _planner(tmp_map=None, allowlist=frozenset(), cooldown=3600, max_actions=3):
    if tmp_map is None:
        actions = {
            "BANKS_INDEPENDENTLY_CLASSIFIED": [
                Action(type="cronjob", flag="BANKS_INDEPENDENTLY_CLASSIFIED",
                       name="puller", cronjob_name="bank-ledger-puller",
                       cronjob_namespace="korenet"),
                Action(type="runbook", flag="BANKS_INDEPENDENTLY_CLASSIFIED",
                       name="evidence-rb", runbook_id="RB-EVIDENCE-001"),
            ],
            "CORE_VERIFIED": [
                Action(type="proposal", flag="CORE_VERIFIED", name="p1",
                       detail="needs human"),
            ],
        }
    else:
        actions = load_convergence_map(tmp_map)
    return ConvergencePlanner(
        actions, runbook_allowlist=allowlist,
        cooldown_s=cooldown, max_actions=max_actions)


def test_planner_blocks_non_allowlisted_runbooks():
    p = _planner(allowlist=frozenset())
    planned, skipped = p.plan(["BANKS_INDEPENDENTLY_CLASSIFIED"])
    runbook_skips = [s for s in skipped if s["reason"] == "RUNBOOK_NOT_ALLOWLISTED"]
    assert len(runbook_skips) == 1
    assert runbook_skips[0]["runbookId"] == "RB-EVIDENCE-001"
    # cronjob action still planned
    assert any(a.type == "cronjob" for a in planned)


def test_planner_allows_allowlisted_runbook():
    p = _planner(allowlist=frozenset({"RB-EVIDENCE-001"}))
    planned, skipped = p.plan(["BANKS_INDEPENDENTLY_CLASSIFIED"])
    assert any(a.type == "runbook" for a in planned)


def test_planner_cooldown():
    p = _planner(allowlist=frozenset(), cooldown=3600)
    planned1, _ = p.plan(["BANKS_INDEPENDENTLY_CLASSIFIED"])
    for a in planned1:
        p.mark_fired(a)
    planned2, skipped2 = p.plan(["BANKS_INDEPENDENTLY_CLASSIFIED"])
    assert planned2 == []
    # the previously-fired cronjob action is on cooldown; the runbook is
    # still skipped for the allowlist reason, not cooldown
    assert any(s["reason"] == "COOLDOWN" for s in skipped2)
    assert any(s["reason"] == "RUNBOOK_NOT_ALLOWLISTED" for s in skipped2)


def test_planner_max_actions_per_cycle():
    actions = {
        "CORE_VERIFIED": [Action(type="proposal", flag="CORE_VERIFIED",
                                 name=f"p{i}") for i in range(5)],
    }
    p = ConvergencePlanner(actions, runbook_allowlist=frozenset(),
                           cooldown_s=0, max_actions=2)
    planned, skipped = p.plan(["CORE_VERIFIED"])
    assert len(planned) == 2
    assert len([s for s in skipped if s["reason"] == "MAX_ACTIONS_PER_CYCLE"]) == 3


def test_convergence_mode_aliases():
    import os
    import config as cfg
    for raw, expected in [("on", "auto"), ("auto", "auto"), ("verify", "verify"),
                          ("off", "off"), ("armed", "auto"), ("disabled", "off")]:
        os.environ["FIN_CONVERGENCE_MODE"] = raw
        import importlib
        importlib.reload(cfg)
        assert cfg.Config().convergence_mode == expected, raw
    os.environ.pop("FIN_CONVERGENCE_MODE")
    importlib.reload(cfg)


def test_convergence_map_yaml_loads(tmp_path):
    import pathlib
    m = load_convergence_map(
        str(pathlib.Path(__file__).resolve().parents[1] / "convergence-map.yaml")
    )
    assert "BANKS_INDEPENDENTLY_CLASSIFIED" in m
    kinds = {a.type for acts in m.values() for a in acts}
    assert kinds <= {"runbook", "cronjob", "proposal"}
    for acts in m.values():
        for a in acts:
            assert a.flag in OMEGAFINAL_TERMINAL_FLAGS
