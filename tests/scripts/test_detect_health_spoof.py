"""Regression guard for G-P0-003 — fabricated HTTP 200 health responders.

The defect: 50 live workloads run a base64 raw-socket responder as their
container ``command:`` and answer every path with ``HTTP/1.1 200 OK``
``{"status":"ok"}``. The cause: ``dotnet publish ... || true`` in the chart
Dockerfiles published empty images, the empty images 502'd, and the responder
was mass-applied to silence the 502s.

This test would have caught both halves.
"""

from __future__ import annotations

import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "Scripts" / "detect_health_spoof.py"
SPEC = importlib.util.spec_from_file_location("detect_health_spoof", SCRIPT)
assert SPEC and SPEC.loader
detector = importlib.util.module_from_spec(SPEC)
# @dataclass resolves its own module from sys.modules during class creation
sys.modules[SPEC.name] = detector
SPEC.loader.exec_module(detector)

# Ratchet, not a target. These tracked files still carry spoof signatures and
# may only shrink. deploy/staging/prod-deploy.yaml — the one spoof carrier that
# was a live deployment input (applied to akskoreneetstage via
# deploy/staging/overlays/) — was remediated to honest-503 fail-closed
# responders; what remains is historical record and an honest responder.
KNOWN_SPOOF_FILES: dict[str, int] = {
    # kubectl get -o yaml export of the korenet namespace — records the spoof,
    # does not cause it; no deploy path references it
    "deploy/staging/prod-ns-korenet.yaml": 4,
    # the injector's patch payload, sibling of the _fix_*_deploys.py scripts —
    # records what the injector applied, not a deployment input
    "_stub_deploy_patch.json": 1,
    # applied regional-spine manifest: koredex has no implementation, so the
    # pod serves an honest HTTP 503 not_implemented responder until a real
    # image exists. Same raw-socket signature, opposite intent — it reports
    # unavailability rather than fabricating health.
    "Infrastructure/k8s/regional-spine/westus2/d-deploy-koredex.yaml": 2,
    # live-state export snapshots moved under rendered/ paths in #8749 — they
    # record the estate as captured, they are not deployment inputs
    "deploy/k8s/rendered/remediated-deployments.yaml": 3,
    "ops/backups/rendered/publication_gate_config_backup_20261120T1840Z.yaml": 1,
    # publication-gate config export captured 2026-12-05 — records that the live
    # sentinel-enforce healthStub still carried the perl fake-200 responder at
    # capture time; a backup snapshot, not a deployment input
    "ops/backups/publication_gate_config_backup_20261205T1200Z.yaml": 1,
    # staging prod export restored by the Dec-21 churn: live staging input whose
    # responders were remediated to honest 503 not_implemented — same
    # signature-carrying honest-responder class as the koredex entry above
    "deploy/staging/prod-deploy.yaml": 96,
    # remediation record of what the responder patch applied — records the
    # estate, does not cause it (sibling of the rendered/ entry above)
    "deploy/k8s/remediated-deployments.yaml": 3,
    # umbrella chart rendered output — generated artifact recording the estate
    # at render time, not a deployment input
    "Infrastructure/helm/korenet-umbrella/rendered.yaml": 1,
}

PYTHON_RESPONDER_B64 = (
    "aW1wb3J0IHNvY2tldDtzPXNvY2tldC5zb2NrZXQoKTtzLnNldHNvY2tvcHQoc29ja2V0LlNPTF9TT0NLRVQs"
    "c29ja2V0LlNPX1JFVVNFQUREUiwxKTtzLmJpbmQoKCIiLDgwODApKQ=="
)

# Same ratchet, for the sibling defect: 55 edge-<bank>-<region> nodes answered /health
# with a hardcoded "status":"LIVE" naming 53 institutions, while every proxy_pass went
# back into KoreNet. The generator and its artifacts are fixed; the only carrier left is
# a kubectl export, which records the defect rather than causing it.
KNOWN_ASSERTED_CONNECTIVITY: dict[str, int] = {
    "deploy/staging/prod-ns-korenet.yaml": 53,
}


@pytest.fixture(scope="module")
def findings() -> list:
    return detector.run(ROOT)


def test_no_masked_dotnet_build_steps(findings) -> None:
    """`dotnet restore|build|publish ... || true` publishes an empty image."""
    masked = [f for f in findings if f.check == "masked-build"]
    assert masked == [], "\n".join(f"{f.path}:{f.locator} {f.excerpt}" for f in masked)


def test_spoof_confined_to_known_files(findings) -> None:
    """No deployable file outside the owner-gated set may carry a spoof responder."""
    offenders = {f.path for f in findings if f.check == "spoof-manifest"}
    new = sorted(offenders - KNOWN_SPOOF_FILES.keys())
    assert not new, f"spoof responder reintroduced in: {new}"


def test_generated_deliverables_are_not_deployment_inputs() -> None:
    assert not any(
        path.startswith("deliverables/sovereign-certification/")
        for path in detector.candidate_manifests(ROOT)
    )


def test_known_spoof_counts_only_decrease(findings) -> None:
    for path, ceiling in KNOWN_SPOOF_FILES.items():
        actual = sum(
            1 for f in findings if f.check == "spoof-manifest" and f.path == path
        )
        assert (
            actual <= ceiling
        ), f"{path}: {actual} spoof signatures, baseline {ceiling}"


def test_asserted_connectivity_confined_to_known_files(findings) -> None:
    """No file outside the owner-gated set may assert a counterparty is reachable."""
    offenders = {f.path for f in findings if f.check == "asserted-connectivity"}
    new = sorted(offenders - KNOWN_ASSERTED_CONNECTIVITY.keys())
    assert not new, f"hardcoded connectivity reintroduced in: {new}"


def test_known_asserted_connectivity_counts_only_decrease(findings) -> None:
    for path, ceiling in KNOWN_ASSERTED_CONNECTIVITY.items():
        actual = sum(
            1 for f in findings if f.check == "asserted-connectivity" and f.path == path
        )
        assert actual <= ceiling, f"{path}: {actual} assertions, baseline {ceiling}"


def test_detects_hardcoded_live_beside_a_named_bank() -> None:
    conf = (
        "location /health {\n"
        '  return 200 \'{"edgeId":"edge-absa-southafricanorth",'
        '"bank":"Absa Bank Limited","bic":"ABSAZAJJ","status":"LIVE"}\';\n'
        "}\n"
    )
    hits = detector.scan_connectivity(
        "config/edge-routing/nginx-edge-absa-sa.conf", conf
    )
    assert len(hits) == 1
    assert hits[0].check == "asserted-connectivity"
    assert "LIVE" in hits[0].signature


def test_proxied_readiness_is_not_a_finding() -> None:
    """The remediated form states what it routes to and proves readiness by proxy."""
    conf = (
        "location /health {\n"
        '  return 200 \'{"edgeId":"edge-absa-southafricanorth",'
        '"bank":"Absa Bank Limited","bic":"ABSAZAJJ","role":"corridor-ingress",'
        '"upstream":"api-southafricanorth.korenet.cloud"}\';\n'
        "}\n"
        "location = /ready {\n"
        "  proxy_pass https://api-southafricanorth.korenet.cloud/health;\n"
        "}\n"
    )
    assert (
        detector.scan_connectivity("config/edge-routing/nginx-edge-absa-sa.conf", conf)
        == []
    )


def test_bare_status_without_a_counterparty_is_not_a_finding() -> None:
    """A service reporting on itself is honest; naming someone else's bank is not."""
    conf = 'location /health { return 200 \'{"status":"LIVE"}\'; }\n'
    assert (
        detector.scan_connectivity("config/edge-routing/nginx-edge-usa.conf", conf)
        == []
    )


def test_detects_base64_python_responder() -> None:
    manifest = f"""
apiVersion: apps/v1
kind: Deployment
spec:
  template:
    spec:
      containers:
      - name: app
        image: korenetsacr.azurecr.io/korenet/example:1.0.0
        command:
        - sh
        - -c
        - echo {PYTHON_RESPONDER_B64} | base64 -d | python3
"""
    hits = detector.scan_manifest("charts/example/templates/deployment.yaml", manifest)
    assert [h.signature for h in hits] == ["aW1wb3J0IHNvY2tldD"]


def test_detects_inline_perl_responder() -> None:
    manifest = (
        "kind: Deployment\n"
        "command:\n"
        "- /bin/sh\n"
        "- -c\n"
        "- |\n"
        "  perl -MIO::Socket::INET -e 'my $s=IO::Socket::INET->new(LocalPort=>8080);"
        ' print $c "HTTP/1.1 200 OK\\r\\n\\r\\n{\\"status\\":\\"ok\\"}"\'\n'
    )
    hits = detector.scan_manifest("charts/example/values.yaml", manifest)
    assert len(hits) == 1
    assert "raw-socket responder" in hits[0].signature


def test_detects_json_command_form() -> None:
    manifest = (
        '{"kind":"Deployment","spec":{"template":{"spec":{"containers":[{'
        '"name":"app","command":["sh","-c","echo '
        + PYTHON_RESPONDER_B64
        + ' | base64 -d"]'
        "}]}}}}"
    )
    hits = detector.scan_manifest("_patch.json", manifest)
    assert [h.signature for h in hits] == ["aW1wb3J0IHNvY2tldD"]


def test_signature_outside_a_command_is_not_a_finding() -> None:
    """The scan report lists the signatures as data; that is not an injection."""
    report = '[{"kind":"deploy","name":"koreid","sigs":["aW1wb3J0IHNvY2tldD"]}]'
    assert detector.scan_manifest("_health_spoof_report.json", report) == []


def test_indentless_command_stops_before_sibling_metadata() -> None:
    manifest = (
        "command:\n- dotnet\n- App.dll\n"
        f"annotations:\n  historicalPayload: {PYTHON_RESPONDER_B64}\n"
    )
    assert detector.scan_manifest("deployment.yaml", manifest) == []


def test_honest_healthcheck_command_is_not_a_finding() -> None:
    manifest = (
        "kind: Deployment\n"
        "command:\n"
        "- dotnet\n"
        "- KoreNet.Api.dll\n"
        "args:\n"
        "- --urls=http://+:8080\n"
    )
    assert (
        detector.scan_manifest("charts/example/templates/deployment.yaml", manifest)
        == []
    )


def test_masked_build_step_is_detected() -> None:
    dockerfile = (
        "FROM mcr.microsoft.com/dotnet/sdk:8.0 AS build\n"
        "RUN dotnet restore BalkcLedger.csproj || true\n"
        "RUN dotnet publish -c Release -o /app/publish \\\n"
        "    || true\n"
    )
    hits = detector.scan_dockerfile("charts/balkc-ledger/Dockerfile", dockerfile)
    assert [h.locator for h in hits] == ["line 2", "line 3"]


def test_genuine_fallback_chain_is_preserved() -> None:
    dockerfile = (
        "RUN dotnet restore Primary.csproj || dotnet restore Fallback.csproj\n"
        "RUN dotnet publish -c Release -o /app/publish\n"
        "RUN test -f /app/publish/Primary.dll || exit 1\n"
    )
    assert detector.scan_dockerfile("charts/example/Dockerfile", dockerfile) == []


def test_cli_exits_non_zero_on_a_hit(tmp_path: Path) -> None:
    def git(*args: str) -> None:
        subprocess.run(["git", *args], cwd=tmp_path, check=True, capture_output=True)

    git("init", "-q")
    manifest = tmp_path / "deployment.yaml"
    manifest.write_text(
        "kind: Deployment\ncommand:\n- sh\n- -c\n- echo " + PYTHON_RESPONDER_B64 + "\n",
        encoding="utf-8",
    )
    git("add", "deployment.yaml")

    assert detector.main(["--root", str(tmp_path)]) == 1

    manifest.write_text(
        "kind: Deployment\ncommand:\n- dotnet\n- App.dll\n", encoding="utf-8"
    )
    git("add", "deployment.yaml")
    assert detector.main(["--root", str(tmp_path)]) == 0
