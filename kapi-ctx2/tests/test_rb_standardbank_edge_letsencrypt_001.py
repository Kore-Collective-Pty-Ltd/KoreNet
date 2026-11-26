import hashlib
import importlib.util
import io
import json
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
SCRIPT = ROOT / "Scripts" / "rb_standardbank_edge_letsencrypt_001.py"
SPEC = importlib.util.spec_from_file_location(
    "rb_standardbank_edge_letsencrypt_001", SCRIPT
)
assert SPEC and SPEC.loader
runbook = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runbook)

PNR_SCRIPT = ROOT / "Scripts" / "execute_pnr_golive_route_repair_20260612.py"
PNR_SPEC = importlib.util.spec_from_file_location(
    "execute_pnr_golive_route_repair_20260612", PNR_SCRIPT
)
assert PNR_SPEC and PNR_SPEC.loader
pnr = importlib.util.module_from_spec(PNR_SPEC)
PNR_SPEC.loader.exec_module(pnr)


def test_manifest_hash_is_bound(tmp_path):
    path = tmp_path / "manifest.yaml"
    path.write_text("kind: Certificate\n", encoding="utf-8")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()

    assert runbook.require_manifest_hash({"manifestSha256": digest}, path) == digest
    with pytest.raises(runbook.RunbookError, match="mismatch"):
        runbook.require_manifest_hash({"manifestSha256": "0" * 64}, path)


def test_exact_confirmation_and_intent_are_required(monkeypatch):
    monkeypatch.setenv("KORENET_RUNBOOK_ID", runbook.RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", "wrong")
    with pytest.raises(runbook.RunbookError, match="Exact confirmation"):
        runbook.require_gates(
            {"executionIntentObject": {"runbookId": runbook.RUNBOOK_ID}}
        )

    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", runbook.CONFIRMATION)
    with pytest.raises(runbook.RunbookError, match="executionIntentObject"):
        runbook.require_gates({})


def test_main_defaults_to_server_dry_run(monkeypatch, tmp_path):
    manifest = tmp_path / "standardbank-edge.yaml"
    manifest.write_text("kind: Certificate\n", encoding="utf-8")
    digest = hashlib.sha256(manifest.read_bytes()).hexdigest()
    calls = []

    monkeypatch.setenv("REPO_ROOT", str(tmp_path))
    monkeypatch.setenv("KORENET_RUNBOOK_ID", runbook.RUNBOOK_ID)
    monkeypatch.setenv("KORENET_CONFIRMATION_PHRASE", runbook.CONFIRMATION)
    monkeypatch.setenv(
        "KORENET_RUNBOOK_PARAMETERS",
        json.dumps(
            {
                "manifestSha256": digest,
                "executionIntentObject": {"runbookId": runbook.RUNBOOK_ID},
            }
        ),
    )
    monkeypatch.setattr(runbook, "MANIFEST", Path("standardbank-edge.yaml"))
    monkeypatch.setattr(
        runbook, "verify_prerequisites", lambda: calls.append("prerequisites")
    )
    monkeypatch.setattr(
        runbook,
        "apply_manifest",
        lambda path, dry_run=False: calls.append((path.name, dry_run)),
    )
    monkeypatch.setattr(
        runbook,
        "get_resource",
        lambda *args: pytest.fail("dry-run must not snapshot or mutate resources"),
    )

    assert runbook.main() == 0
    assert calls == ["prerequisites", ("standardbank-edge.yaml", True)]


def test_ingress_contract_is_exact(monkeypatch):
    ingress = {
        "spec": {
            "tls": [{"hosts": [runbook.HOST], "secretName": runbook.TLS_SECRET_NAME}],
            "rules": [
                {
                    "host": runbook.HOST,
                    "http": {
                        "paths": [
                            {
                                "path": path,
                                "backend": {
                                    "service": {
                                        "name": runbook.BACKEND_SERVICE_NAME,
                                        "port": {"number": 8080},
                                    }
                                },
                            }
                            for path in ("/api/v1/standardbank", "/health")
                        ]
                    },
                }
            ],
        }
    }
    monkeypatch.setattr(runbook, "get_resource", lambda kind, name: ingress)
    runbook.verify_ingress_contract()


def test_executor_registration_and_image_are_complete():
    source = (ROOT / "Tools" / "runbook-executor" / "src" / "index.ts").read_text(
        encoding="utf-8"
    )
    dockerfile = (ROOT / "Tools" / "runbook-executor" / "Dockerfile").read_text(
        encoding="utf-8"
    )
    deployment = (
        ROOT / "deploy" / "k8s" / "mcp-runbook-executor" / "deployment.yaml"
    ).read_text(encoding="utf-8")
    staging = (
        ROOT / "Scripts" / "deploy" / "stage-runbook-executor-context.ps1"
    ).read_text(encoding="utf-8")

    assert (
        "const STANDARDBANK_EDGE_LETSENCRYPT_RUNBOOK_ID = "
        "'RB-STANDARDBANK-EDGE-LETSENCRYPT-001'"
    ) in source
    assert (
        "parseBooleanEnv('RUNBOOK_DISABLE_STANDARDBANK_EDGE_LETSENCRYPT', false)"
        in source
    )
    assert "pnrPreflightRequired: true" in source
    assert "approvalEnvelopeRequired: true" in source
    assert "Scripts/rb_standardbank_edge_letsencrypt_001.py" in source
    manifest = (
        (ROOT / "Tools" / "runbook-executor" / "runtime-payload-manifest.txt")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    assert "COPY Tools/runbook-executor/runtime-payload-manifest.txt" in dockerfile
    assert "COPY --from=payload-assembler /payload/ ./" in dockerfile
    for asset in (
        "Scripts/rb_standardbank_edge_letsencrypt_001.py",
        "Scripts/execute_pnr_golive_route_repair_20260612.py",
        "deploy/k8s/standardbank-edge.yaml",
    ):
        assert f"{asset}|{asset}" in manifest
    assert "RUNBOOK_DISABLE_STANDARDBANK_EDGE_LETSENCRYPT" in deployment
    assert 'value: "false"' in deployment
    assert '"Scripts/rb_standardbank_edge_letsencrypt_001.py"' in staging
    assert '"Scripts/execute_pnr_golive_route_repair_20260612.py"' in staging


def test_standardbank_rbac_is_resource_scoped():
    rbac = (
        ROOT / "deploy" / "k8s" / "mcp-runbook-executor" / "rbac-standardbank-edge.yaml"
    ).read_text(encoding="utf-8")

    assert 'resourceNames: ["standardbank-edge"]' in rbac
    assert 'resourceNames: ["standardbank-edge-korenet-cloud-tls"]' in rbac
    assert 'resourceNames: ["azure-sp-issuer"]' in rbac
    assert 'resources: ["clusterissuers"]' in rbac
    assert "wildcardcloudcert-fullchain" not in rbac


def test_pnr_repair_targets_real_pnr_service():
    documents = [json.loads(part) for part in pnr.pnr_manifest().split("\n---\n")]
    service, ingress = documents

    assert service["kind"] == "Service"
    assert service["metadata"]["name"] == "koreops-pnr-xref"
    assert service["spec"]["type"] == "ExternalName"
    assert service["spec"]["externalName"] == "koreops-pnr.korenet.svc.cluster.local"
    assert (
        ingress["spec"]["rules"][0]["http"]["paths"][0]["backend"]["service"]["name"]
        == "koreops-pnr-xref"
    )
    assert (
        ingress["metadata"]["annotations"][
            "nginx.ingress.kubernetes.io/service-upstream"
        ]
        == "true"
    )
    assert (
        ingress["metadata"]["annotations"]["nginx.ingress.kubernetes.io/upstream-vhost"]
        == "koreops-pnr.korenet.svc.cluster.local"
    )


def test_pnr_status_requires_token_and_gate_fields(monkeypatch):
    monkeypatch.delenv("PNR_PREFLIGHT_TOKEN", raising=False)
    with pytest.raises(SystemExit):
        pnr.pnr_status("https://pnr.example/status")

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self):
            return b'{"state":"Armed","killSwitchArmed":false}'

    observed = {}

    def urlopen(request, timeout):
        observed["authorization"] = request.headers["Authorization"]
        observed["timeout"] = timeout
        return Response()

    monkeypatch.setenv("PNR_PREFLIGHT_TOKEN", "test-token")
    from types import SimpleNamespace

    monkeypatch.setattr(
        pnr.urllib.request,
        "build_opener",
        lambda handler: SimpleNamespace(open=urlopen),
    )

    assert pnr.pnr_status("https://pnr.example/status") == {
        "state": "Armed",
        "killSwitchArmed": False,
    }
    assert observed == {"authorization": "Bearer test-token", "timeout": 20}


def pnr_ingress_fixture():
    ingress = json.loads(pnr.pnr_manifest().split("\n---\n")[1])
    ingress["metadata"].update(uid="fixture-uid", resourceVersion="42")
    ingress["spec"]["rules"][0]["http"]["paths"][0]["backend"]["service"][
        "name"
    ] = "existing-backend"
    return ingress


def test_pnr_status_patch_preserves_other_routes_authentication_and_source():
    ingress = pnr_ingress_fixture()
    original = json.loads(json.dumps(ingress))
    patch = pnr.status_route_patch(ingress)
    assert ingress == original
    assert patch[:4] == [
        {"op": "test", "path": "/metadata/uid", "value": "fixture-uid"},
        {"op": "test", "path": "/metadata/resourceVersion", "value": "42"},
        {
            "op": "test",
            "path": "/metadata/annotations",
            "value": ingress["metadata"]["annotations"],
        },
        {"op": "test", "path": "/spec", "value": ingress["spec"]},
    ]
    assert patch[4]["path"] == "/spec/rules"
    paths = patch[4]["value"][0]["http"]["paths"]
    assert paths[0] == {
        "path": pnr.STATUS_PATH,
        "pathType": "Exact",
        "backend": {"service": {"name": pnr.SERVICE_NAME, "port": {"number": 8080}}},
    }
    assert paths[1:] == ingress["spec"]["rules"][0]["http"]["paths"]
    ingress["spec"]["rules"] = patch[4]["value"]
    assert pnr.status_route_patch(ingress)[4]["value"] == patch[4]["value"]


@pytest.mark.parametrize(
    "change", ["auth", "uid", "duplicate-host", "duplicate-path", "gitops"]
)
def test_pnr_status_patch_refuses_unsafe_baseline(change):
    ingress = pnr_ingress_fixture()
    if change == "auth":
        ingress["metadata"]["annotations"].pop("nginx.ingress.kubernetes.io/auth-url")
    elif change == "uid":
        ingress["metadata"].pop("uid")
    elif change == "gitops":
        ingress["metadata"]["annotations"]["argocd.argoproj.io/tracking-id"] = "owned"
    elif change == "duplicate-host":
        ingress["spec"]["rules"] *= 2
    else:
        ingress["spec"]["rules"][0]["http"]["paths"] = [{"path": pnr.STATUS_PATH}] * 2
    with pytest.raises(ValueError):
        pnr.status_route_patch(ingress)


def test_pnr_bootstrap_exception_does_not_remove_human_gates():
    source = (ROOT / "Tools" / "runbook-executor" / "src" / "index.ts").read_text(
        encoding="utf-8"
    )

    assert "runbookId === PNR_GOLIVE_ROUTE_REPAIR_RUNBOOK_ID" in source
    assert "Signed approval envelope accepted" in source
    assert "confirmation phrase mismatch" in source
    assert "bootstrapExemption: true" in source


@pytest.mark.parametrize("dry_run", [True, False])
def test_pnr_apply_only_patches_status_and_never_applies_whole_ingress(
    monkeypatch, dry_run
):
    from types import SimpleNamespace

    ingress = pnr_ingress_fixture()
    service = json.loads(pnr.pnr_manifest().split("\n---\n")[0])
    candidate = json.loads(json.dumps(ingress))
    candidate["spec"]["rules"] = pnr.status_route_patch(ingress)[-1]["value"]
    calls = []
    monkeypatch.setattr(pnr, "get_json", lambda args: ingress)
    monkeypatch.setattr(
        pnr, "pnr_status", lambda url: {"state": "Armed", "killSwitchArmed": False}
    )

    def run(args, **kwargs):
        calls.append((args, kwargs))
        return SimpleNamespace(
            returncode=0,
            stdout=json.dumps(service if "get" in args else candidate),
            stderr="",
        )

    monkeypatch.setattr(pnr, "run_kubectl", run)
    assert pnr.apply_route_manifest(pnr.pnr_manifest(), dry_run=dry_run).returncode == 0
    assert not any("delete" in args or "apply" in args for args, _ in calls)
    patches = [(args, kwargs) for args, kwargs in calls if "patch" in args]
    assert len(patches) == (1 if dry_run else 2)
    assert "--dry-run=server" in patches[0][0]
    assert json.loads(patches[0][1]["stdin"])[-1]["path"] == "/spec/rules"


def test_pnr_bridge_conflict_never_deletes_or_patches(monkeypatch):
    from types import SimpleNamespace

    monkeypatch.setattr(pnr, "get_json", lambda args: pnr_ingress_fixture())
    calls = []

    def run(args, **kwargs):
        calls.append(args)
        return SimpleNamespace(
            returncode=0, stdout='{"spec":{"type":"ClusterIP"}}', stderr=""
        )

    monkeypatch.setattr(pnr, "run_kubectl", run)
    with pytest.raises(SystemExit):
        pnr.apply_route_manifest(pnr.pnr_manifest(), dry_run=False)
    assert len(calls) == 1
    assert "get" in calls[0]


@pytest.mark.parametrize("failure", ["kill-switch", "not-armed", "admission-drift"])
def test_pnr_route_repair_fails_before_live_mutation(monkeypatch, failure):
    from types import SimpleNamespace

    ingress = pnr_ingress_fixture()
    service = json.loads(pnr.pnr_manifest().split("\n---\n")[0])
    candidate = json.loads(json.dumps(ingress))
    candidate["spec"]["rules"] = pnr.status_route_patch(ingress)[-1]["value"]
    if failure == "admission-drift":
        candidate["metadata"]["annotations"][
            "nginx.ingress.kubernetes.io/auth-url"
        ] = "changed"
    monkeypatch.setattr(pnr, "get_json", lambda args: ingress)
    monkeypatch.setattr(
        pnr,
        "pnr_status",
        lambda url: {
            "state": "NotArmed" if failure == "not-armed" else "Armed",
            "killSwitchArmed": failure == "kill-switch",
        },
    )
    calls = []

    def run(args, **kwargs):
        calls.append(args)
        return SimpleNamespace(
            returncode=0,
            stdout=json.dumps(service if "get" in args else candidate),
            stderr="",
        )

    monkeypatch.setattr(pnr, "run_kubectl", run)
    with pytest.raises(SystemExit):
        pnr.apply_route_manifest(pnr.pnr_manifest(), dry_run=False)
    assert all("get" in args or "--dry-run=server" in args for args in calls)


def test_pnr_public_status_requires_separate_ingress_credential(monkeypatch):
    monkeypatch.setenv("PNR_PREFLIGHT_TOKEN", "test-operations-key")
    monkeypatch.delenv("PNR_INGRESS_BEARER", raising=False)
    with pytest.raises(SystemExit):
        pnr.pnr_status(pnr.PUBLIC_STATUS_URL)
    observed = {}

    class Response:
        def __enter__(self):
            return self

        def __exit__(self, *_args):
            return False

        def read(self):
            return b'{"state":"Armed","killSwitchArmed":false}'

    def urlopen(request, timeout):
        observed.update(request.header_items())
        return Response()

    monkeypatch.setenv("PNR_INGRESS_BEARER", "test-ingress-bearer")
    from types import SimpleNamespace

    monkeypatch.setattr(
        pnr.urllib.request,
        "build_opener",
        lambda handler: SimpleNamespace(open=urlopen),
    )
    pnr.pnr_status(pnr.PUBLIC_STATUS_URL)
    assert observed["Authorization"] == "Bearer test-ingress-bearer"
    assert observed["X-api-key"] == "test-operations-key"


def test_pnr_verification_rejects_redirect_without_forwarding_credentials():
    request = pnr.urllib.request.Request(
        pnr.PUBLIC_STATUS_URL, headers={"X-API-Key": "synthetic"}
    )
    with pytest.raises(pnr.urllib.error.HTTPError):
        pnr.RejectPnrRedirect().redirect_request(
            request, None, 302, "Found", {}, "https://other.invalid"
        )


def test_rbac_binds_the_in_pod_service_account():
    """The handler runs in-process in the executor pod, so the RBAC subjects must
    include the ServiceAccount that in-pod kubectl authenticates as.

    Regression guard: the binding was originally copied from the BOFA edge RBAC,
    which targets mcp-eventbus-sa only. The live Deployment runs as
    mcp-runbook-executor-sa, so every kubectl call the runbook makes was denied.
    """
    rbac = (
        ROOT / "deploy" / "k8s" / "mcp-runbook-executor" / "rbac-standardbank-edge.yaml"
    ).read_text(encoding="utf-8")

    # Both the RoleBinding and the ClusterRoleBinding must carry the pod SA.
    assert (
        rbac.count("name: mcp-runbook-executor-sa") == 2
    ), "RoleBinding and ClusterRoleBinding must both bind mcp-runbook-executor-sa"
    assert (
        rbac.count("kind: ServiceAccount") == 4
    ), "each binding should list both the pod SA and the rollout Job SA"
    # The grant must stay scoped -- no wildcard verbs or resources.
    assert '"*"' not in rbac and "- '*'" not in rbac
