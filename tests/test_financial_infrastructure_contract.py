"""Unit tests for the OMEGA777 Workstream I financial-infrastructure contract."""

import copy
import importlib.util
from pathlib import Path
from unittest import TestCase

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "Scripts" / "build_financial_infrastructure_evidence.py"
spec = importlib.util.spec_from_file_location("fin_infra", SCRIPT)
gen = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gen)

CONTRACT = gen.load()


def _contract():
    return copy.deepcopy(CONTRACT)


def _component(contract, cid):
    return next(c for c in contract["components"] if c["id"] == cid)


def _obs(state, authority, source):
    return {"state": state, "authority": authority, "source": source}


PRE_BANK = [
    _obs("INSTRUCTION_CREATED", "INTERNAL", "railsync.canonical_payment"),
    _obs("AUTHORIZED", "INTERNAL", "executor_persistence.runs"),
    _obs("DISPATCHED", "INTERNAL", "universal_settlement"),
    _obs("TECHNICALLY_ACCEPTED", "RAIL", "swift.pacs002.ACTC"),
]


class ContractValidationTests(TestCase):
    def test_committed_contract_is_valid(self):
        self.assertEqual(gen.validate(_contract()), [])

    def test_committed_outputs_are_current(self):
        json_text, md_text = gen.render(_contract())
        self.assertEqual(gen.JSON_OUT.read_text(encoding="utf-8"), json_text)
        self.assertEqual(gen.MD_OUT.read_text(encoding="utf-8"), md_text)

    def test_output_is_deterministic(self):
        self.assertEqual(gen.render(_contract()), gen.render(_contract()))

    def test_all_seven_components_declared(self):
        names = {c["displayName"] for c in CONTRACT["components"]}
        for needle in (
            "Universal Settlement",
            "Payment Confirmation Fabric",
            "ULL",
            "KoreVaults",
            "KoreChain",
            "Ledger Truth Mesh",
            "Ledger Finality Mesh",
        ):
            self.assertTrue(any(needle in n for n in names), needle)

    def test_no_component_may_prove_external_settlement(self):
        c = _contract()
        _component(c, "FIN-KOREVAULTS")["provesExternalSettlement"] = True
        self.assertTrue(any("provesExternalSettlement" in e for e in gen.validate(c)))

    def test_component_cannot_claim_bank_authority(self):
        c = _contract()
        _component(c, "FIN-UNIVERSAL-SETTLEMENT")["evidenceAuthority"] = "BANK"
        self.assertTrue(any("INTERNAL evidence" in e for e in gen.validate(c)))

    def test_sovereign_asserted_must_stay_internal(self):
        c = _contract()
        c["internalAssertions"] = [
            a for a in c["internalAssertions"] if a["source"] != "SOVEREIGN_ASSERTED"
        ]
        self.assertTrue(any("SOVEREIGN_ASSERTED" in e for e in gen.validate(c)))

    def test_every_pcf_internal_source_is_listed(self):
        c = _contract()
        c["internalAssertions"] = [
            a for a in c["internalAssertions"] if a["source"] != "common_ledger"
        ]
        self.assertTrue(any("'common_ledger'" in e for e in gen.validate(c)))

    def test_read_surface_must_be_declared_get(self):
        c = _contract()
        _component(c, "FIN-KORECHAIN")["readSurfaces"].append(
            {
                "method": "GET",
                "route": "/api/v1/assets/{asset_id}/mint",
                "file": "services/korechain-settlement/app.py",
            }
        )
        self.assertTrue(any("is not declared" in e for e in gen.validate(c)))

    def test_write_route_cannot_be_a_read_surface(self):
        c = _contract()
        _component(c, "FIN-ULL")["readSurfaces"].append(
            {
                "method": "POST",
                "route": "/api/v1/ledger/sync",
                "file": "ULL.Module/Program.cs",
            }
        )
        self.assertTrue(any("must be GET" in e for e in gen.validate(c)))

    def test_route_method_must_match_declaration(self):
        flask = '@app.route("/a")\n@app.route("/b", methods=["POST"])\n'
        self.assertTrue(gen.declares(flask, "GET", "/a"))
        self.assertFalse(gen.declares(flask, "POST", "/a"))
        self.assertFalse(gen.declares(flask, "GET", "/b"))
        self.assertTrue(gen.declares(flask, "POST", "/b"))
        self.assertFalse(gen.declares('[HttpPost("x")]', "PUT", "x"))
        self.assertFalse(gen.declares('@app.post("/x")', "GET", "/x"))

    def test_gated_surface_method_must_match(self):
        c = _contract()
        _component(c, "FIN-ULL")["gatedSurfaces"][0]["method"] = "PUT"
        self.assertTrue(any("PUT /api/v1/ledger/sync" in e for e in gen.validate(c)))

    def test_bank_states_require_bank_authority(self):
        c = _contract()
        step = next(s for s in c["finalityLadder"] if s["state"] == "SETTLED")
        step["minAuthority"] = "INTERNAL"
        errors = gen.validate(c)
        self.assertTrue(any("SETTLED: requires BANK" in e for e in errors))

    def test_ladder_order_is_fixed(self):
        c = _contract()
        c["finalityLadder"][5], c["finalityLadder"][6] = (
            c["finalityLadder"][6],
            c["finalityLadder"][5],
        )
        self.assertTrue(any("finalityLadder must be" in e for e in gen.validate(c)))

    def test_ladder_maps_onto_real_pcf_and_sentinel_states(self):
        c = _contract()
        c["finalityLadder"][0]["pcfState"] = "NOT_A_STATE"
        c["finalityLadder"][1]["sentinel"] = "NOT_A_STATE"
        errors = gen.validate(c)
        self.assertTrue(any("not a PCF canonical state" in e for e in errors))
        self.assertTrue(any("not a Sentinel LedgerState" in e for e in errors))

    def test_unobserved_component_needs_owner_blocker(self):
        c = _contract()
        _component(c, "FIN-ULL")["blockers"] = []
        self.assertTrue(any("NOT_OBSERVED requires" in e for e in gen.validate(c)))

    def test_registry_node_must_exist(self):
        c = _contract()
        _component(c, "FIN-PCF")["registryNode"] = "SN-DOES-NOT-EXIST"
        self.assertTrue(any("not in SuperNode registry" in e for e in gen.validate(c)))


class ProjectionTests(TestCase):
    def test_internal_sources_never_reach_bank_states(self):
        obs = PRE_BANK + [
            _obs("BANK_ACCEPTED", "BANK", "universal_settlement"),
            _obs("SETTLED", "BANK", "SOVEREIGN_ASSERTED"),
            _obs("FINALIZED", "BANK", "korevaults.balance"),
        ]
        p = gen.project_payment(CONTRACT, obs)
        self.assertEqual(p["state"], "TECHNICALLY_ACCEPTED")
        self.assertTrue(p["escalate"])
        self.assertEqual(
            {r["effectiveAuthority"] for r in p["insufficientAuthority"]}, {"INTERNAL"}
        )

    def test_no_skipping_required_states(self):
        obs = PRE_BANK[:3] + [_obs("SETTLED", "BANK", "swift.gpi.ACCC")]
        self.assertEqual(gen.project_payment(CONTRACT, obs)["state"], "DISPATCHED")

    def test_optional_processing_may_be_skipped(self):
        obs = PRE_BANK + [
            _obs("BANK_ACCEPTED", "BANK", "swift.pacs002.ACSP"),
            _obs("SETTLED", "BANK", "swift.gpi.ACCC"),
        ]
        self.assertEqual(gen.project_payment(CONTRACT, obs)["state"], "SETTLED")

    def test_rail_ack_is_not_bank_acceptance(self):
        obs = PRE_BANK + [_obs("BANK_ACCEPTED", "RAIL", "swift.pacs002.ACTC")]
        p = gen.project_payment(CONTRACT, obs)
        self.assertEqual(p["state"], "TECHNICALLY_ACCEPTED")
        self.assertEqual(p["insufficientAuthority"][0]["requiredAuthority"], "BANK")

    def test_exceptions_escalate_and_stay_distinct(self):
        obs = PRE_BANK + [
            _obs("RETURNED", "BANK", "camt.056.return"),
            _obs("TIMED_OUT", "INTERNAL", "sentinel.ledger_state"),
        ]
        p = gen.project_payment(CONTRACT, obs)
        self.assertEqual(p["exceptions"], ["RETURNED", "TIMED_OUT"])
        self.assertTrue(p["escalate"])

    def test_unrecognised_observations_escalate(self):
        p = gen.project_payment(CONTRACT, [_obs("PAID", "BANK", "x")])
        self.assertIsNone(p["state"])
        self.assertEqual(p["unrecognised"], 1)
        self.assertTrue(p["escalate"])

    def test_summary_reports_zero_external_settlement_proof(self):
        self.assertEqual(
            gen.build(_contract())["summary"]["provingExternalSettlement"], 0
        )
