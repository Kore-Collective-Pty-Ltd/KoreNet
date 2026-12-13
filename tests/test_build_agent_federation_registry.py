import copy
import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "Scripts"))

import build_agent_federation_registry as fed  # noqa: E402


class AgentFederationRegistryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.federation = fed._load_yaml(fed.DEFAULT_FEDERATION)
        cls.sources = fed.load_sources(cls.federation)
        cls.registry, cls.errors = fed.build(cls.federation, cls.sources)

    def build(self, federation=None, sources=None):
        return fed.build(federation or self.federation, sources or self.sources)

    def test_committed_inputs_build_without_errors(self):
        self.assertEqual(self.errors, [])

    def test_committed_outputs_are_current(self):
        json_text, md_text = fed.render(self.federation, self.sources)
        self.assertEqual(fed.JSON_OUT.read_text(encoding="utf-8"), json_text)
        self.assertEqual(fed.MD_OUT.read_text(encoding="utf-8"), md_text)

    def test_every_manifest_is_registered_once(self):
        slugs = [a["slug"] for a in self.registry["agents"]]
        self.assertEqual(len(slugs), len(set(slugs)))
        self.assertEqual(set(slugs), set(self.sources["manifests"]))
        self.assertNotIn("UNREGISTERED", self.registry["summary"]["byLifecycle"])

    def test_single_master_orchestrator(self):
        masters = [
            a["slug"]
            for a in self.registry["agents"]
            if a["federationRole"] == "MASTER_ORCHESTRATOR"
        ]
        self.assertEqual(masters, ["benjii-prime"])

    def test_no_external_peer_is_verified_without_evidence(self):
        for peer in self.registry["externalPeers"]:
            self.assertFalse(peer["identityVerified"], peer["id"])
            self.assertTrue(peer["blockers"], peer["id"])
        gb = next(
            p for p in self.registry["externalPeers"] if p["id"] == "general-benjii"
        )
        self.assertEqual(gb["status"], "NOT_VERIFIED")
        self.assertEqual(gb["supernode"], "SN-AI-GENERAL-BENJII-EXTERNAL")

    def test_external_peers_hold_no_control_authority(self):
        for peer in self.registry["externalPeers"]:
            for domain in fed.EXTERNAL_LOCKED:
                self.assertEqual(peer["authority"][domain], "NONE")

    def test_candidates_are_blocked_on_identity(self):
        for a in self.registry["agents"]:
            if a["lifecycle"] == "CANDIDATE":
                self.assertIn("NO_LIVE_IDENTITY", a["gaps"], a["slug"])
                self.assertEqual(a["integrationStatus"], "REPO_ONLY", a["slug"])

    def test_live_status_only_from_supernode_evidence(self):
        for a in self.registry["agents"]:
            if a["integrationStatus"] == "LIVE_HTTP":
                self.assertTrue(a["supernodes"], a["slug"])
            self.assertFalse(a["identity"]["observedInTenant"])

    def test_rejects_external_authority_over_financial_controls(self):
        f = copy.deepcopy(self.federation)
        f["authorityMatrix"]["domains"]["financialExecution"]["levels"][
            "EXTERNAL"
        ] = "GATED"
        _, errors = self.build(federation=f)
        self.assertTrue(any("rule IX.2" in e for e in errors), errors)

    def test_rejects_second_master_orchestrator(self):
        f = copy.deepcopy(self.federation)
        f["authorityMatrix"]["roles"]["admiral-togo"] = "MASTER_ORCHESTRATOR"
        _, errors = self.build(federation=f)
        self.assertTrue(any("rule XX.9" in e for e in errors), errors)

    def test_rejects_agent_holding_human_approval(self):
        f = copy.deepcopy(self.federation)
        f["authorityMatrix"]["domains"]["humanApproval"]["levels"][
            "MASTER_ORCHESTRATOR"
        ] = "GATED"
        _, errors = self.build(federation=f)
        self.assertTrue(any("rule XX.19" in e for e in errors), errors)

    def test_rejects_owner_level_for_any_agent(self):
        f = copy.deepcopy(self.federation)
        f["authorityMatrix"]["domains"]["security"]["levels"]["SPECIALIST"] = "OWNER"
        _, errors = self.build(federation=f)
        self.assertTrue(any("holds OWNER" in e for e in errors), errors)

    def test_rejects_specialist_gated_on_financial_execution(self):
        f = copy.deepcopy(self.federation)
        f["authorityMatrix"]["domains"]["financialExecution"]["levels"][
            "SPECIALIST"
        ] = "GATED"
        _, errors = self.build(federation=f)
        self.assertTrue(
            any("only the master orchestrator" in e for e in errors), errors
        )

    def test_rejects_external_peer_aliasing_internal_agent(self):
        f = copy.deepcopy(self.federation)
        f["externalPeers"][0] = dict(f["externalPeers"][0], id="benjii-prime")
        _, errors = self.build(federation=f)
        self.assertTrue(any("rule XX.2" in e for e in errors), errors)

    def test_rejects_unresolved_roster_entry(self):
        f = copy.deepcopy(self.federation)
        f["directiveRoster"].append({"name": "Ghost", "agent": "ghost-agent"})
        _, errors = self.build(federation=f)
        self.assertTrue(any("Ghost" in e for e in errors), errors)

    def test_rejects_conflicting_orchestrator_in_fleet_config(self):
        s = copy.deepcopy(self.sources)
        s["orchestration"]["orchestrator"]["authority"] = "orchestrator"
        _, errors = self.build(sources=s)
        self.assertTrue(any("orchestrator.authority" in e for e in errors), errors)

    def test_rejects_agent_missing_from_both_registries(self):
        s = copy.deepcopy(self.sources)
        s["canonical"]["agents"] = [
            a for a in s["canonical"]["agents"] if a["slug"] != "admiral-togo"
        ]
        _, errors = self.build(sources=s)
        self.assertTrue(any("admiral-togo: not in" in e for e in errors), errors)

    def test_rejects_ungoverned_manifest(self):
        s = copy.deepcopy(self.sources)
        s["manifests"]["admiral-togo"]["governed"] = False
        _, errors = self.build(sources=s)
        self.assertTrue(any("lacks embedded governance" in e for e in errors), errors)

    def test_rejects_peer_verified_without_operator_evidence(self):
        s = copy.deepcopy(self.sources)
        for node in s["supernodes"]["nodes"]:
            if node["id"] == "SN-AI-GENERAL-BENJII-EXTERNAL":
                node["externalIdentity"] = {"verified": True, "level": 3}
                node["evidence"] = [
                    e
                    for e in node.get("evidence") or []
                    if e.get("authority") not in ("OPERATOR", "BANK")
                ]
        _, errors = self.build(sources=s)
        self.assertTrue(
            any("verified without operator evidence" in e for e in errors), errors
        )

    def test_rejects_registration_without_manifest(self):
        s = copy.deepcopy(self.sources)
        s["canonical"]["agents"].append({"slug": "ghost-agent", "tier": "production"})
        s["runtime"]["candidateAgents"].append({"slug": "ghost-candidate"})
        _, errors = self.build(sources=s)
        self.assertTrue(
            any("'ghost-agent' with no agent manifest" in e for e in errors), errors
        )
        self.assertTrue(
            any("'ghost-candidate' with no agent manifest" in e for e in errors), errors
        )

    def test_rejects_duplicate_registration(self):
        s = copy.deepcopy(self.sources)
        s["canonical"]["agents"].append(dict(s["canonical"]["agents"][0]))
        _, errors = self.build(sources=s)
        self.assertTrue(any("more than once" in e for e in errors), errors)

    def test_empty_capability_tags_are_a_gap(self):
        s = copy.deepcopy(self.sources)
        for a in s["kalef"]["agents"]:
            if (a.get("manifest") or "").endswith("/admiral-togo.agent.md"):
                a["capabilityTags"] = []
        reg, _ = self.build(sources=s)
        togo = next(a for a in reg["agents"] if a["slug"] == "admiral-togo")
        self.assertIn("NO_CAPABILITY_TAGS", togo["gaps"])

    def test_resolved_supernode_blockers_are_not_replaced(self):
        s = copy.deepcopy(self.sources)
        for node in s["supernodes"]["nodes"]:
            if node["id"] == "SN-AI-CHATGPT":
                node["blockers"] = []
        reg, _ = self.build(sources=s)
        peer = next(p for p in reg["externalPeers"] if p["id"] == "chatgpt")
        self.assertEqual(peer["blockers"], [])

    def test_postgres_grant_finding_names_sql_mcp(self):
        s = copy.deepcopy(self.sources)
        s["inheritance"].setdefault("inheritedCapabilities", {})["tools"] = [
            "postgres_read"
        ]
        reg, _ = self.build(sources=s)
        finding = next(
            f for f in reg["policyFindings"] if "No PostgreSQL" in f["rule"]
        )
        self.assertIn(fed.SQL_MCP_SERVER, finding["recommendation"])
        self.assertIn("mcp-sql.korenet.cloud", finding["recommendation"])
        self.assertNotIn("postgres-mcp", finding["recommendation"])

    def test_no_postgres_finding_without_postgres_grant(self):
        s = copy.deepcopy(self.sources)
        s["inheritance"]["inheritedCapabilities"] = {
            k: v
            for k, v in (s["inheritance"].get("inheritedCapabilities") or {}).items()
            if "postgres" not in json.dumps(v)
        }
        reg, _ = self.build(sources=s)
        self.assertFalse(
            any("No PostgreSQL" in f["rule"] for f in reg["policyFindings"])
        )

    def test_output_is_valid_json_and_not_binding(self):
        data = json.loads(fed.JSON_OUT.read_text(encoding="utf-8"))
        self.assertFalse(data["binding"])
        self.assertEqual(data["summary"]["externalPeersVerified"], 0)


if __name__ == "__main__":
    unittest.main()
