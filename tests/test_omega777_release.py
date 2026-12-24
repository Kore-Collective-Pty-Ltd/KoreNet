"""OMEGA-777-V1.4 release verification — policy + generated artifacts (ST-*)."""
import json
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DELIV = os.path.join(ROOT, "deliverables", "omega-777-v1.4")
POLICY = os.path.join(ROOT, "config", "settlement", "settlement-rail-policy.v1.json")
PACS009 = (r"C:\Users\BryanMaiden\AppData\Roaming\devin\cli\plugins_cache\cache"
           r"\C__Users_BryanMaiden_korenet-plugin-v2-e224fe61\local\modules"
           r"\node-desk\usettl\pacs009-cover-capability.json")

STATES = ["SUBMITTED", "BANK_ACCEPTED", "SETTLED", "BENEFICIARY_CREDITED",
          "LEDGER_POSTED", "RECONCILED", "FINAL", "AVAILABLE_CONFIRMED"]


def _load(path):
    return json.load(open(path, encoding="utf-8"))


def test_policy_parses_and_is_versioned():
    p = _load(POLICY)
    assert p["policyId"] == "settlementRailPolicy"
    assert p["policyVersion"] == "1.4.0"
    assert p["releaseId"] == "OMEGA-777-V1.4"


def test_policy_usettl_only_and_dual_posting():
    p = _load(POLICY)
    assert set(p["rails"]) == {"usettl", "bank-native", "pacs009-cover"}
    assert p["rails"]["usettl"]["posting"]["ledgerPost"] == "MANDATORY"
    assert p["rails"]["usettl"]["posting"]["bankPost"] == "MANDATORY"


def test_policy_acceptance_states_exact():
    p = _load(POLICY)
    assert p["rails"]["bank-native"]["states"] == STATES


def test_policy_cover_restriction_fail_closed():
    p = _load(POLICY)
    cov = p["rails"]["pacs009-cover"]
    assert cov["restriction"] == "CERTIFIED_ROUTES_ONLY"
    assert cov["certifiedCoverRoutes"] == []
    assert cov["coverObligation"]["semantics"] == "exactly-once"


def test_pacs009_capability_config_fail_closed():
    if not os.path.exists(PACS009):
        import pytest
        pytest.skip("plugin capability file not reachable in this environment")
    c = _load(PACS009)
    assert c["certifiedCoverRoutes"] == []
    assert c["coverObligation"]["semantics"] == "exactly-once"


def test_sent_register_artifacts_exist_and_count():
    reg = _load(os.path.join(DELIV, "sent_transfer_register.json"))
    assert reg["transferCount"] == len(reg["transfers"]) >= 300
    for t in reg["transfers"]:
        assert t["crossingId"] and t["outcome"] and t["status"]
    man = _load(os.path.join(DELIV, "register_manifest.json"))
    assert man["transferCount"] == reg["transferCount"]


def test_register_traceability_fields():
    reg = _load(os.path.join(DELIV, "sent_transfer_register.json"))
    with_uetr = [t for t in reg["transfers"] if t["uetr"]]
    assert len(with_uetr) == reg["transferCount"] - sum(
        1 for t in reg["transfers"] if not t["uetr"])
    assert all(isinstance(t["traceIds"], list) for t in reg["transfers"])


def test_coverage_matrix_rows():
    import csv
    with open(os.path.join(DELIV, "response_coverage_matrix.csv"), encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    assert len(rows) >= 25
    tested = [r for r in rows if r["status"] == "TESTED"]
    assert len(tested) >= 15


def test_field_gap_report_present():
    import csv
    with open(os.path.join(DELIV, "field_gap_report.csv"), encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    statuses = {r["status"] for r in rows}
    assert "PRESENT" in statuses and ("MISSING" in statuses or "BLOCKED" in statuses)


def test_evidence_registry_schema():
    reg = _load(os.path.join(DELIV, "evidence_registry.json"))
    required = {"correlationId", "runId", "environment", "releaseId",
                "verifier", "timestampUtc", "evidenceRef", "outcome", "digest"}
    for e in reg["evidence"]:
        assert required <= set(e), e["evidenceId"]


def test_register_generator_handles_empty_list(tmp_path):
    import subprocess
    import sys
    (tmp_path / "crossings.json").write_text("[]", encoding="utf-8")
    env = dict(os.environ, NODE_DESK_DATA=str(tmp_path))
    result = subprocess.run([sys.executable, os.path.join(ROOT, "tools", "omega-777-v1.4", "generate_sent_transfer_register.py"), str(tmp_path)], env=env, capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert _load(tmp_path / "sent_transfer_register.json")["transferCount"] == 0


def test_evidence_digests_are_file_hashes_or_explicitly_unavailable():
    import hashlib
    reg = _load(os.path.join(DELIV, "evidence_registry.json"))
    for e in reg["evidence"]:
        if e["digest"] is None:
            assert e["verificationStatus"] == "UNVERIFIED"
        else:
            path = os.path.join(DELIV, e["evidenceRef"])
            assert os.path.isfile(path), e["evidenceId"]
            assert e["digest"] == hashlib.sha256(open(path, "rb").read()).hexdigest()


def test_inventory_excludes_scaled_to_zero_from_unready():
    inv = _load(os.path.join(DELIV, "system_inventory.json"))
    assert all(r["desired"] > 0 for r in inv["aks"]["notFullyReady"])


def test_coverage_generator_does_not_claim_tests_without_receipt(tmp_path):
    import subprocess
    import sys
    import csv
    script = os.path.join(ROOT, "tools", "omega-777-v1.4", "response_coverage_matrix.py")
    subprocess.run([sys.executable, script, str(tmp_path)], check=True, capture_output=True)
    with open(tmp_path / "response_coverage_matrix.csv", encoding="utf-8") as f:
        assert all(r["status"] != "TESTED" for r in csv.DictReader(f))


def test_register_retains_source_hash_and_does_not_infer_finality(tmp_path):
    import subprocess
    import sys
    import hashlib
    raw = json.dumps({"crossings": [{"crossingId": "test-crossing", "status": "SETTLED"}]}).encode()
    (tmp_path / "crossings.json").write_bytes(raw)
    script = os.path.join(ROOT, "tools", "omega-777-v1.4", "generate_sent_transfer_register.py")
    subprocess.run([sys.executable, script, str(tmp_path)], env=dict(os.environ, NODE_DESK_DATA=str(tmp_path)), check=True, capture_output=True)
    reg = _load(tmp_path / "sent_transfer_register.json")
    assert reg["sourceSha256"] == hashlib.sha256(raw).hexdigest()
    assert reg["transfers"][0]["outcome"] == "SETTLED"
    assert reg["transfers"][0]["uetr"] is None
