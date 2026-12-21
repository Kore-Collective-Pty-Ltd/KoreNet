"""Unit tests for the SuperNode lifecycle controller, topology and deployment factory."""

import copy
import importlib.util
import json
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
        **kwargs,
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
            **kwargs,
        )

    def test_renders_full_control_set(self):
        manifests, record = self.render()
        kinds = [m["kind"] for m in manifests]
        self.assertEqual(
            kinds,
            [
                "ServiceAccount",
                "SecretProviderClass",
                "Certificate",
                "Deployment",
                "Service",
                "HorizontalPodAutoscaler",
                "PodDisruptionBudget",
                "ServiceMonitor",
                "Canary",
                "ConfigMap",
                "NetworkPolicy",
            ],
        )
        pod = manifests[3]["spec"]["template"]["spec"]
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
        self.assertEqual(record["releaseStrategy"], "canary")
        self.assertIn("SecretProviderClass", record["features"])
        self.assertIn("Certificate", record["features"])

    def test_identity_posture_volumes_and_env(self):
        manifests, _ = self.render()
        pod = manifests[3]["spec"]["template"]["spec"]
        c = pod["containers"][0]
        env = {e["name"]: e["value"] for e in c["env"]}
        self.assertEqual(env["KORENET_JWT_ISSUER"], "https://auth.korenet.cloud")
        self.assertEqual(env["KORENET_JWT_AUDIENCE"], "korenet-fleet")
        self.assertEqual(env["KORENET_MTLS_CERT_FILE"], "/tls/tls.crt")
        self.assertIn("lick-hmac-key", env["KORENET_LICK_KEY_FILE"])
        mounts = {m["name"]: m["mountPath"] for m in c["volumeMounts"]}
        self.assertEqual(mounts["tls"], "/tls")
        self.assertEqual(mounts["kv-secrets"], "/mnt/kv-secrets")
        vols = {v["name"]: v for v in pod["volumes"]}
        self.assertEqual(vols["tls"]["secret"]["secretName"], "sn-core-koreid-mtls")
        self.assertEqual(
            vols["kv-secrets"]["csi"]["volumeAttributes"]["secretProviderClass"],
            "sn-core-koreid",
        )

    def test_mtls_certificate_uses_fleet_issuer(self):
        manifests, _ = self.render()
        cert = next(m for m in manifests if m["kind"] == "Certificate")
        self.assertEqual(
            cert["spec"]["issuerRef"],
            {"kind": "ClusterIssuer", "name": "korenet-mtls-ca-g3"},
        )
        self.assertIn("server auth", cert["spec"]["usages"])
        self.assertIn("client auth", cert["spec"]["usages"])
        self.assertIn("sn-core-koreid.korenet.svc", cert["spec"]["dnsNames"])
        self.assertIn("koreid.korenet.cloud", cert["spec"]["dnsNames"])

    def test_keyvault_objects_are_references_only(self):
        manifests, _ = self.render()
        spc = next(m for m in manifests if m["kind"] == "SecretProviderClass")
        params = spc["spec"]["parameters"]
        self.assertEqual(params["keyvaultName"], "koreconfigsa")
        self.assertEqual(
            params["userAssignedIdentityID"], "71ab2b92-a0c1-4c66-a3c7-868df99a822b"
        )
        self.assertIn("korenet-supernode-sn-core-koreid-lick-hmac-key", params["objects"])
        self.assertIn("jwt-signing-key", params["objects"])
        self.assertNotIn("secretObjects", spc["spec"])

    def test_canary_and_bluegreen_release_strategies(self):
        manifests, _ = self.render()
        canary = next(m for m in manifests if m["kind"] == "Canary")
        self.assertEqual(canary["apiVersion"], "flagger.app/v1beta1")
        self.assertEqual(canary["spec"]["targetRef"]["name"], "sn-core-koreid")
        self.assertIn("stepWeights", canary["spec"]["analysis"])
        manifests, record = self.render(release_strategy="bluegreen")
        canary = next(m for m in manifests if m["kind"] == "Canary")
        self.assertIn("iterations", canary["spec"]["analysis"])
        self.assertNotIn("stepWeights", canary["spec"]["analysis"])
        self.assertEqual(record["releaseStrategy"], "bluegreen")

    def test_servicemonitor_and_sbom_rendered(self):
        manifests, _ = self.render()
        smon = next(m for m in manifests if m["kind"] == "ServiceMonitor")
        self.assertEqual(smon["apiVersion"], "azmonitoring.coreos.com/v1")
        self.assertEqual(smon["spec"]["endpoints"][0]["path"], "/metrics")
        sbom = next(m for m in manifests if m["kind"] == "ConfigMap")
        bom = json.loads(sbom["data"]["sbom.json"])
        self.assertEqual(bom["bomFormat"], "CycloneDX")
        names = {c["name"] for c in bom["components"]}
        self.assertIn("Deployment/sn-core-koreid", names)

    def test_ingress_is_opt_in_for_declared_hosts(self):
        manifests, _ = self.render()
        self.assertNotIn("Ingress", [m["kind"] for m in manifests])
        manifests, record = self.render(with_ingress=True)
        ing = next(m for m in manifests if m["kind"] == "Ingress")
        self.assertEqual(ing["spec"]["rules"][0]["host"], "koreid.korenet.cloud")
        self.assertEqual(record["ingressHost"], "koreid.korenet.cloud")
        manifests, _ = self.render(node="SN-CORE-SENTINEL", with_ingress=True)
        self.assertNotIn("Ingress", [m["kind"] for m in manifests])

    def test_infra_namespaces_get_ingress_rule(self):
        manifests, _ = self.render()
        np = manifests[-1]["spec"]
        self.assertEqual(len(np["ingress"]), 2)
        ns = {
            f["namespaceSelector"]["matchLabels"]["kubernetes.io/metadata.name"]
            for f in np["ingress"][1]["from"]
        }
        self.assertEqual(
            ns, {"ingress-nginx", "kip-monitoring", "monitoring", "flagger-system"}
        )

    def test_sbom_and_signature_refs_must_be_digests(self):
        for kwargs in (
            {"sbom_ref": "korenetsacr.azurecr.io/x:tag"},
            {"signature_ref": "not-an-image"},
        ):
            with self.assertRaises(factory_mod.Refused):
                self.render(**kwargs)
        _, record = self.render(
            sbom_ref="korenetsacr.azurecr.io/sbom/supernode@sha256:" + "b" * 64,
            signature_ref="korenetsacr.azurecr.io/sig/supernode@sha256:" + "c" * 64,
        )
        self.assertTrue(record["sbomRef"].endswith("b" * 64))
        self.assertTrue(record["signatureRef"].endswith("c" * 64))

    def test_no_secret_values_in_manifests(self):
        manifests, _ = self.render()
        self.assertNotIn("Secret", [m["kind"] for m in manifests])
        text = yaml.safe_dump_all(manifests)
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

    def test_data_plane_egress_ports_rendered(self):
        manifests, _ = self.render()
        np = manifests[-1]["spec"]
        ports = sorted(
            p["port"]
            for r in np["egress"]
            if "to" not in r
            for p in r["ports"]
            if p["protocol"] == "TCP" and p["port"] != 53
        )
        for expected in (1433, 5671, 5672, 6380, 9354):
            self.assertIn(expected, ports)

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
        pod = manifests[3]["spec"]["template"]["spec"]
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
