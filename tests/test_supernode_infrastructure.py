"""Unit tests for the SuperNode lifecycle controller, topology and deployment factory."""

import copy
import importlib.util
from pathlib import Path
from unittest import TestCase

import yaml

ROOT = Path(__file__).resolve().parents[1]


def _load(name):
    spec = importlib.util.spec_from_file_location(name, ROOT / "Scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


infra = _load("supernode_infrastructure")
factory_mod = _load("supernode_deployment_factory")
REGISTRY, FACTORY, PLACEMENT = infra.load_inputs()
IMAGE = "korenetsacr.azurecr.io/korenet/koreid@sha256:" + "a" * 64
CLIENT = "00000000-0000-0000-0000-000000000000"


def _inputs():
    return copy.deepcopy(REGISTRY), copy.deepcopy(FACTORY), copy.deepcopy(PLACEMENT)


def _node(reg, node_id):
    return next(n for n in reg["nodes"] if n["id"] == node_id)


def _stage(lc, stage_id):
    return next(s for s in lc["onboarding"] if s["stage"] == stage_id)


class InfrastructureStateTests(TestCase):
    def test_inputs_validate(self):
        self.assertEqual(infra.validate(*_inputs()), [])

    def test_committed_outputs_are_current(self):
        json_text, md_text = infra.render(*_inputs())
        self.assertEqual(infra.JSON_OUT.read_text(encoding="utf-8"), json_text)
        self.assertEqual(infra.MD_OUT.read_text(encoding="utf-8"), md_text)

    def test_output_is_deterministic(self):
        self.assertEqual(infra.render(*_inputs()), infra.render(*_inputs()))

    def test_lifecycle_has_all_19_part_iv_stages(self):
        lc = FACTORY["lifecycle"]
        ids = [s["id"] for s in lc["onboarding"] + lc["operate"] + lc["exit"]]
        self.assertEqual(len(ids), 19)
        self.assertEqual(ids[0], "DISCOVERY")
        self.assertEqual(ids[-1], "CONTROLLED_RETIREMENT")

    def test_no_node_is_active_without_evidence(self):
        state = infra.build(*_inputs())
        self.assertEqual(state["summary"]["active"], 0)
        for row in state["nodes"]:
            self.assertIsNotNone(row["nextStage"], row["id"])
            self.assertTrue(row["waitingOn"]["owner"], row["id"])

    def test_every_class_resolves(self):
        for n in REGISTRY["nodes"]:
            self.assertIsNotNone(infra.resolve_class(n, FACTORY), n["id"])

    def test_stages_are_sequential(self):
        reg, fac, pla = _inputs()
        node = _node(reg, "SN-CORE-KOREID")
        node["evidence"] = list(node.get("evidence") or []) + [
            {"kind": "TRUST_RELATIONSHIP", "authority": "INTERNAL", "ref": "x"}
        ]
        lc = infra.lifecycle(node, fac, pla)
        self.assertEqual(_stage(lc, "TRUST_ENROLLMENT")["result"], infra.PASS)
        self.assertEqual(lc["currentStage"], "REGISTRATION")
        self.assertEqual(lc["nextStage"], "IDENTITY_ISSUANCE")

    def test_declared_placement_is_not_provisioning(self):
        lc = infra.lifecycle(_node(REGISTRY, "SN-CORE-KOREMESH"), FACTORY, PLACEMENT)
        self.assertEqual(_stage(lc, "PROVISIONING")["result"], infra.NOT_EVIDENCED)

    def test_observed_placement_is_provisioning(self):
        lc = infra.lifecycle(_node(REGISTRY, "SN-CORE-KOREID"), FACTORY, PLACEMENT)
        self.assertEqual(_stage(lc, "PROVISIONING")["result"], infra.PASS)

    def test_internal_evidence_cannot_authorise_an_institution(self):
        reg, fac, pla = _inputs()
        node = _node(reg, "SN-BANK-ZA-FNB")
        node["evidence"] = list(node.get("evidence") or []) + [
            {"kind": "GOVERNANCE_APPROVAL", "authority": "INTERNAL", "ref": "x"},
            {"kind": "INSTITUTION_AGREEMENT", "authority": "INTERNAL", "ref": "x"},
        ]
        res = infra.evaluate_stage(
            next(
                s
                for s in fac["lifecycle"]["onboarding"]
                if s["id"] == "INSTITUTIONAL_AUTHORIZATION"
            ),
            node,
            fac,
            pla,
        )
        self.assertEqual(res["result"], infra.NOT_EVIDENCED)
        self.assertEqual(res["owner"], "Institution (bank)")

    def test_failed_probe_does_not_count(self):
        node = {
            "evidence": [
                {"kind": "HTTP_PROBE", "authority": "PUBLIC_PROBE", "result": "FAILED"}
            ]
        }
        self.assertEqual(infra.evidence_kinds(node), set())

    def test_external_nodes_wait_on_external_operator(self):
        lc = infra.lifecycle(
            _node(REGISTRY, "SN-AI-GENERAL-BENJII-EXTERNAL"), FACTORY, PLACEMENT
        )
        self.assertEqual(lc["nextStage"], "PROVISIONING")
        self.assertEqual(lc["waitingOn"]["owner"], "External operator")

    def test_ai_nodes_have_no_edge_to_financial_nodes(self):
        topo = infra.topology(REGISTRY, FACTORY)
        cats = {n["id"]: n["category"] for n in REGISTRY["nodes"]}
        for e in topo["edges"]:
            if cats.get(e["from"]) == "AI_FEDERATION":
                self.assertNotIn(
                    cats.get(e["to"]), {"INSTITUTIONAL", "SETTLEMENT", "TREASURY"}
                )
        self.assertEqual(topo["violations"], [])

    def test_forbidden_edge_fails_validation(self):
        reg, fac, pla = _inputs()
        fac["topology"]["root"] = "SN-BANK-ZA-FNB"
        self.assertTrue(
            any("forbidden edge" in e for e in infra.validate(reg, fac, pla))
        )

    def test_no_edge_is_claimed_observed_without_handshake_evidence(self):
        for e in infra.topology(REGISTRY, FACTORY)["edges"]:
            self.assertFalse(e["observed"], e)

    def test_external_group_without_gateway_is_a_gap_not_an_edge(self):
        topo = infra.topology(REGISTRY, FACTORY)
        self.assertNotIn("SN-AI-CHATGPT", {e["from"] for e in topo["edges"]})
        self.assertIn("SN-AI-CHATGPT", {g["node"] for g in topo["gaps"]})

    def test_observed_placement_requires_observed_cluster(self):
        reg, fac, pla = _inputs()
        pla["placements"].append(
            {
                "node": "SN-CORE-KOREMESH",
                "cluster": "akskoreneet-westus2",
                "namespace": "k",
                "workload": "w",
                "status": "OBSERVED",
                "observedAt": "2026-11-22",
                "ref": "r",
            }
        )
        self.assertTrue(
            any("unobserved cluster" in e for e in infra.validate(reg, fac, pla))
        )

    def test_unenforced_control_needs_owner(self):
        reg, fac, pla = _inputs()
        fac["deploymentControls"].append({"id": "x", "status": "PARTIAL"})
        self.assertIn(
            "control x: unenforced control needs an owner",
            infra.validate(reg, fac, pla),
        )

    def test_declared_clusters_cover_topology_file(self):
        cl = infra.clusters(PLACEMENT)
        self.assertEqual(cl["declaredTotal"], 45)
        self.assertEqual(sum(1 for c in cl["clusters"] if c["status"] == "OBSERVED"), 1)


class DeploymentFactoryTests(TestCase):
    def render(
        self,
        node="SN-CORE-KOREID",
        image=IMAGE,
        client=CLIENT,
        inputs=None,
        uid=10001,
        live="/health",
        ready=None,
    ):
        return factory_mod.render_node(
            node,
            image,
            client,
            "corr-test-0001",
            "korenet",
            *(inputs or _inputs()),
            run_as_user=uid,
            live_path=live,
            ready_path=ready,
        )

    def test_renders_full_control_set(self):
        manifests, record = self.render()
        kinds = [m["kind"] for m in manifests]
        self.assertEqual(
            kinds,
            [
                "ServiceAccount",
                "Deployment",
                "Service",
                "HorizontalPodAutoscaler",
                "PodDisruptionBudget",
                "NetworkPolicy",
            ],
        )
        pod = manifests[1]["spec"]["template"]["spec"]
        c = pod["containers"][0]
        self.assertEqual(c["image"], IMAGE)
        for probe in ("startupProbe", "livenessProbe", "readinessProbe"):
            self.assertIn(probe, c)
        self.assertIn("limits", c["resources"])
        self.assertIn("podAntiAffinity", pod["affinity"])
        self.assertEqual(
            pod["topologySpreadConstraints"][0]["topologyKey"],
            "topology.kubernetes.io/zone",
        )
        self.assertFalse(record["applied"])

    def test_no_secret_values_in_manifests(self):
        manifests, _ = self.render()
        text = yaml.safe_dump_all(manifests)
        self.assertNotIn("kind: Secret", text)
        self.assertNotIn("secretKeyRef", text)

    def test_network_policy_is_default_deny_with_topology_peers(self):
        manifests, record = self.render()
        np = manifests[-1]["spec"]
        self.assertEqual(np["policyTypes"], ["Ingress", "Egress"])
        self.assertEqual(
            record["networkPeers"], ["CP-KOREFABRIC-WRITE-GATE", "SN-CORE-KOREMESH"]
        )
        peer_labels = [
            p["podSelector"]["matchLabels"] for p in np["ingress"][0]["from"]
        ]
        self.assertIn({"app.kubernetes.io/name": "mcp-fabric-proxy"}, peer_labels)

    def test_render_is_idempotent(self):
        self.assertEqual(
            self.render()[1]["manifestSha256"], self.render()[1]["manifestSha256"]
        )

    def test_refuses_tagged_image(self):
        with self.assertRaises(factory_mod.Refused):
            self.render(image="korenetsacr.azurecr.io/korenet/koreid:77.7.7")

    def test_refuses_foreign_registry(self):
        with self.assertRaises(factory_mod.Refused):
            self.render(image="docker.io/korenet/koreid@sha256:" + "a" * 64)

    def test_refuses_bad_client_id(self):
        with self.assertRaises(factory_mod.Refused):
            self.render(client="not-a-uuid")

    def test_refuses_external_operator(self):
        with self.assertRaisesRegex(factory_mod.Refused, "EXTERNAL_OPERATOR"):
            self.render(node="SN-AI-GENERAL-BENJII-EXTERNAL")

    def test_refuses_undiscovered_node(self):
        reg, fac, pla = _inputs()
        node = _node(reg, "SN-AI-BENJII-MIRROR")
        node["status"] = "UNCLAIMED"
        node["evidence"] = [e for e in node["evidence"] if e.get("result") == "FAILED"]
        node["blockers"] = [{"owner": "Engineering", "requirement": "Claim the host"}]
        with self.assertRaisesRegex(factory_mod.Refused, "DISCOVERY"):
            self.render(node="SN-AI-BENJII-MIRROR", inputs=(reg, fac, pla))

    def test_refuses_bank_resident_without_bank_authorisation(self):
        reg, fac, pla = _inputs()
        node = _node(reg, "SN-BANK-ZA-FNB")
        node["hosting"] = "BANK_RESIDENT"
        ok, why = factory_mod.eligibility(node, fac, pla)
        self.assertFalse(ok)
        self.assertIn("INSTITUTIONAL_AUTHORIZATION", why)
        with self.assertRaisesRegex(factory_mod.Refused, "INSTITUTION_AGREEMENT"):
            self.render(node="SN-BANK-ZA-FNB", inputs=(reg, fac, pla))

    def test_plan_lists_every_node_once(self):
        plan = factory_mod.plan(*_inputs())
        self.assertEqual(
            sorted(p["node"] for p in plan), sorted(n["id"] for n in REGISTRY["nodes"])
        )
        self.assertEqual(plan[0]["node"], FACTORY["topology"]["root"])

    def test_uses_caller_uid_and_health_paths(self):
        manifests, _ = self.render(uid=1000, live="/healthz", ready="/ready")
        pod = manifests[1]["spec"]["template"]["spec"]
        self.assertEqual(pod["securityContext"]["runAsUser"], 1000)
        c = pod["containers"][0]
        self.assertEqual(c["livenessProbe"]["httpGet"]["path"], "/healthz")
        self.assertEqual(c["startupProbe"]["httpGet"]["path"], "/healthz")
        self.assertEqual(c["readinessProbe"]["httpGet"]["path"], "/ready")

    def test_refuses_root_or_missing_uid_and_bad_path(self):
        for kwargs in ({"uid": 0}, {"uid": None}, {"live": "health"}):
            with self.assertRaises(factory_mod.Refused):
                self.render(**kwargs)

    def test_peers_are_namespace_scoped(self):
        manifests, _ = self.render()
        for peer in manifests[-1]["spec"]["ingress"][0]["from"]:
            self.assertIn(
                "kubernetes.io/metadata.name", peer["namespaceSelector"]["matchLabels"]
            )
        names = {
            p["namespaceSelector"]["matchLabels"]["kubernetes.io/metadata.name"]
            for p in manifests[-1]["spec"]["ingress"][0]["from"]
        }
        self.assertEqual(names, {"default", "korenet-copilot"})

    def test_unplaced_peer_defaults_to_render_namespace(self):
        reg, fac, pla = _inputs()
        pla["placements"] = [
            p for p in pla["placements"] if p["node"] != "SN-CORE-KOREMESH"
        ]
        manifests, _ = self.render(inputs=(reg, fac, pla))
        names = {
            p["namespaceSelector"]["matchLabels"]["kubernetes.io/metadata.name"]
            for p in manifests[-1]["spec"]["ingress"][0]["from"]
        }
        self.assertEqual(names, {"korenet", "korenet-copilot"})

    def test_retired_node_is_not_renderable(self):
        reg, fac, pla = _inputs()
        pla["retirements"] = [
            {"node": "SN-CORE-KOREID", "decidedBy": "Bryan", "ref": "r"}
        ]
        ok, why = factory_mod.eligibility(_node(reg, "SN-CORE-KOREID"), fac, pla)
        self.assertFalse(ok)
        self.assertIn("retired", why)

    def test_plan_refuses_invalid_topology(self):
        reg, fac, pla = _inputs()
        fac["topology"]["root"] = "SN-BANK-ZA-FNB"
        with self.assertRaises(factory_mod.Refused):
            factory_mod.plan(reg, fac, pla)

    def test_unknown_cluster_is_reported_not_raised(self):
        reg, fac, pla = _inputs()
        pla["placements"].append(
            {
                "node": "SN-CORE-KOREMESH",
                "cluster": "no-such-cluster",
                "namespace": "k",
                "workload": "w",
                "status": "OBSERVED",
                "observedAt": "2026-11-22",
                "ref": "r",
            }
        )
        errors = infra.validate(reg, fac, pla)
        self.assertTrue(any("unknown cluster" in e for e in errors))
