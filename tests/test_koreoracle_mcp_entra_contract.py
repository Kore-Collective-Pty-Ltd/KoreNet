from __future__ import annotations

import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]


def read(relative_path: str) -> str:
    return (ROOT / relative_path).read_text(encoding="utf-8")


def test_mcp_config_uses_explicit_entra_scope_and_fail_closed_pnr() -> None:
    config = yaml.safe_load(read("deploy/k8s/mcp-koreoracle/configmap.yaml"))
    assert config["data"]["KORENET_API_SCOPE"] == "api://korenet-production/.default"
    assert config["data"]["KORE_ORACLE_HEALTH_PATH"] == "/health/ready"
    assert (
        config["data"]["PNR_PREFLIGHT_URL"]
        == "http://koreops-pnr.korenet.svc.cluster.local"
    )
    assert config["data"]["PNR_PREFLIGHT_DISABLED"] == "false"


def test_mcp_readiness_exercises_the_authenticated_backend_chain() -> None:
    deployment = next(
        doc
        for doc in yaml.safe_load_all(read("deploy/k8s/mcp-koreoracle/deployment.yaml"))
        if isinstance(doc, dict) and doc.get("kind") == "Deployment"
    )
    pod = deployment["spec"]["template"]
    container = pod["spec"]["containers"][0]
    assert pod["metadata"]["labels"]["azure.workload.identity/use"] == "true"
    assert pod["spec"]["serviceAccountName"] == "mcp-koreoracle-sa"
    assert container["readinessProbe"]["httpGet"]["path"] == "/readyz"


def test_mcp_source_has_no_host_derived_scope_fallback() -> None:
    source = read("Tools/mcp-koreoracle-server/src/index.ts")
    # An empty default only narrows the type for getToken; the required-env loop
    # still exits on an unset scope, so no host-derived value can be substituted.
    assert re.search(
        r"const KORENET_API_SCOPE = process\.env\['KORENET_API_SCOPE'\](?: \?\? '')?;",
        source,
    )
    assert "['KORENET_API_SCOPE', KORENET_API_SCOPE]" in source
    assert "`${KORENET_API_BASE_URL}/.default`" not in source


def test_backend_requires_entra_read_role_and_has_no_inline_jwt_secret() -> None:
    program = read("KoreOracle.Module/Program.cs")
    manifest = read("KoreOracle.Module/k8s.yaml")
    assert 'RequireAuthorization("KoreOracle.Read")' in program
    assert 'policy.RequireRole("KoreOracle.Read")' in program
    assert (
        'options.Authority = $"https://login.microsoftonline.com/{tenantId}/v2.0"'
        in program
    )
    # v2 Entra tokens carry the API application's client id as the audience.
    assert 'value: "40509499-c09d-481f-ba4b-8e514efcad0f"' in manifest
    assert "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade" not in manifest
