"""Unit tests for the OMEGA777 Part VIII (Workstream G) Copilot integration matrix."""

import copy
import fnmatch
import importlib.util
from pathlib import Path
from unittest import TestCase

import yaml

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "Scripts" / "build_copilot_integration_matrix.py"
spec = importlib.util.spec_from_file_location("copilot_matrix", SCRIPT)
gen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gen)

CONTRACT = yaml.safe_load(gen.CONTRACT.read_text(encoding="utf-8"))


def _contract():
    return copy.deepcopy(CONTRACT)


def _platform(contract, pid):
    return next(p for p in contract["platforms"] if p["id"] == pid)


class CopilotIntegrationMatrixTests(TestCase):
    def test_contract_is_valid(self):
        self.assertEqual(gen.validate(_contract()), [])

    def test_committed_outputs_are_current(self):
        json_text, md_text = gen.render(_contract())
        self.assertEqual(gen.JSON_OUT.read_text(encoding="utf-8"), json_text)
        self.assertEqual(gen.MD_OUT.read_text(encoding="utf-8"), md_text)

    def test_output_is_deterministic(self):
        self.assertEqual(gen.render(_contract()), gen.render(_contract()))

    def test_nothing_is_certified_while_blocked(self):
        matrix = gen.build(_contract())
        self.assertEqual(matrix["summary"]["platformsCertified"], 0)
        for p in matrix["platforms"]:
            self.assertEqual(p["certification"], "NOT_CERTIFIED")

    def test_self_asserted_certification_rejected(self):
        c = _contract()
        _platform(c, "TEAMS")["certified"] = True
        self.assertTrue(any("certification is computed" in e for e in gen.validate(c)))

    def test_platform_without_blocker_rejected(self):
        c = _contract()
        _platform(c, "TEAMS")["blockers"] = []
        self.assertTrue(any("no blocker recorded" in e for e in gen.validate(c)))

    def test_blocker_requires_owner_and_evidence(self):
        c = _contract()
        del _platform(c, "FOUNDRY")["blockers"][0]["evidenceNeeded"]
        self.assertTrue(
            any("blocker missing evidenceNeeded" in e for e in gen.validate(c))
        )

    def test_missing_repo_token_fails(self):
        c = _contract()
        _platform(c, "TEAMS")["repo"][0]["contains"] = "ThisTokenDoesNotExist"
        self.assertTrue(any("does not contain" in e for e in gen.validate(c)))

    def test_live_http_requires_2xx_probe(self):
        c = _contract()
        _platform(c, "TEAMS")["probes"] = [
            {"url": "https://x.invalid/health", "observed": 503}
        ]
        self.assertTrue(
            any("LIVE_HTTP requires a 2xx probe" in e for e in gen.validate(c))
        )

    def test_repo_only_cannot_hide_live_probe(self):
        c = _contract()
        _platform(c, "COPILOT_STUDIO")["probes"] = [
            {"url": "https://x.invalid/", "observed": 200}
        ]
        _platform(c, "COPILOT_STUDIO")["status"] = "REPO_ONLY"
        self.assertTrue(
            any("must be LIVE_HTTP or DEGRADED" in e for e in gen.validate(c))
        )

    def test_external_general_benjii_stays_not_verified(self):
        c = _contract()
        for p in c["federation"]["participants"]:
            if p["id"] == "GENERAL_BENJII_EXTERNAL":
                p["status"] = "LIVE_HTTP"
        self.assertTrue(any("GENERAL_BENJII_EXTERNAL" in e for e in gen.validate(c)))

    def test_all_part_viii_platforms_and_workflows_required(self):
        c = _contract()
        c["platforms"] = [p for p in c["platforms"] if p["id"] != "DLP"]
        c["workflows"] = [w for w in c["workflows"] if w["id"] != "FOUR_EYES"]
        errors = gen.validate(c)
        self.assertTrue(any("DLP" in e for e in errors))
        self.assertTrue(any("FOUR_EYES" in e for e in errors))

    def test_response_capture_fields_exist_on_dto(self):
        c = _contract()
        c["responseCapture"]["fields"]["outcome"] = "noSuchProperty"
        self.assertTrue(any("responseCapture outcome" in e for e in gen.validate(c)))

    def test_partial_workflow_needs_note(self):
        c = _contract()
        w = next(w for w in c["workflows"] if w["state"] == "PARTIAL")
        w["note"] = ""
        self.assertTrue(any("needs a note" in e for e in gen.validate(c)))

    def test_no_financial_execution_exposed_to_copilot(self):
        audit = gen.audit_manifests()
        self.assertEqual(audit["flaggedFunctions"]["FINANCIAL_EXECUTION"], [])

    def test_financial_classifier(self):
        self.assertIn("FINANCIAL_EXECUTION", gen._classify("executePayment", "POST"))
        self.assertIn("FINANCIAL_EXECUTION", gen._classify("transferFunds", "POST"))
        self.assertNotIn(
            "FINANCIAL_EXECUTION", gen._classify("getPendingSettlements", "GET")
        )
        self.assertIn("POSTGRESQL", gen._classify("runPostgresQuery", "POST"))

    def test_every_canonical_agent_has_a_package(self):
        self.assertEqual(gen.audit_manifests()["canonicalWithoutPackage"], [])

    def test_registry_node_keeps_financial_capabilities_none(self):
        c = _contract()
        c["registryNode"] = "SN-DOES-NOT-EXIST"
        self.assertTrue(any("not in supernode registry" in e for e in gen.validate(c)))

    def test_workflow_triggers_on_every_evidence_path(self):
        wf = yaml.safe_load(
            (
                ROOT / ".github" / "workflows" / "copilot-integration-matrix-check.yml"
            ).read_text(encoding="utf-8")
        )
        globs = wf[True]["pull_request"]["paths"]
        evidence = {
            gen.SUPERNODE_REGISTRY.relative_to(ROOT).as_posix(),
            CONTRACT["responseCapture"]["dtoPath"],
        }

        def walk(node):
            if isinstance(node, dict):
                if "path" in node and "contains" in node:
                    evidence.add(node["path"])
                for v in node.values():
                    walk(v)
            elif isinstance(node, list):
                for v in node:
                    walk(v)

        walk(CONTRACT)
        uncovered = sorted(
            p for p in evidence if not any(fnmatch.fnmatch(p, g) for g in globs)
        )
        self.assertEqual(uncovered, [])

    def test_malformed_openapi_fails_closed(self):
        import tempfile

        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "x-openapi.json").write_text("{not json", encoding="utf-8")
            with self.assertRaises(gen.ContractError):
                gen._operations(Path(d))

    def test_shared_key_finding_counts_only_plugin_packages(self):
        audit = gen.audit_manifests()
        expected = sum(1 for a in audit["agents"] if a["plugin"])
        self.assertEqual(audit["pluginPackages"], expected)
        matrix = gen.build(_contract())
        shared = [f for f in matrix["findings"] if "shared key" in f]
        self.assertTrue(
            shared[0].startswith(
                f"{expected - audit['delegatedAuthAgents']}/{expected} "
            )
        )
