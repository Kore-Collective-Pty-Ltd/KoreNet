"""Static guards: deploy/verify scripts target mcp-sql, not retired mcp-postgres.

Epic #7978 replaced Deployment/Service mcp-postgres with mcp-sql
(namespace korenet-copilot, port name ``health`` 8080, manifests in
deploy/k8s/mcp-sql/). These tests never execute the scripts; they only read
them and run the read-only manifest-contract snippet embedded in
verify-production-readiness.sh against the checked-in manifests.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
DEPLOY_FLEET = REPO_ROOT / "Scripts" / "deploy" / "deploy-mcp-fleet.sh"
VERIFY = REPO_ROOT / "Scripts" / "deploy" / "verify-production-readiness.sh"
MCP_SQL_DIR = REPO_ROOT / "deploy" / "k8s" / "mcp-sql"


def _bash_array(text: str, name: str) -> list[str]:
    match = re.search(rf"^{name}=\((.*?)^\)", text, re.MULTILINE | re.DOTALL)
    assert match, f"array {name} not found"
    return match.group(1).split()


@pytest.fixture(scope="module")
def fleet_text() -> str:
    return DEPLOY_FLEET.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def verify_text() -> str:
    return VERIFY.read_text(encoding="utf-8")


def test_deploy_fleet_rolls_sql_not_postgres(fleet_text: str) -> None:
    servers = _bash_array(fleet_text, "ALL_SERVERS")
    assert "sql" in servers
    assert "postgres" not in servers
    # Image pattern must resolve to the mcp/sql repository used by the manifest.
    assert 'IMAGE="${REGISTRY}/mcp/${SERVER}:${TAG}"' in fleet_text
    assert 'DEP="mcp-${SERVER}"' in fleet_text


def test_deploy_fleet_probes_mcp_sql_host(fleet_text: str) -> None:
    hosts = _bash_array(fleet_text, "MCP_HOSTS")
    assert "mcp-sql.korenet.cloud" in hosts
    assert "mcp-postgres.korenet.cloud" not in hosts


def test_deploy_fleet_rejects_legacy_postgres_before_cluster_access(
    fleet_text: str,
) -> None:
    guard = fleet_text.index("is retired; use '--servers sql'")
    assert guard < fleet_text.index("az aks get-credentials")


def test_verify_checks_sql_not_postgres(verify_text: str) -> None:
    servers = _bash_array(verify_text, "MCP_SERVERS")
    assert "sql" in servers
    assert "postgres" not in servers
    manifests = _bash_array(verify_text, "MCP_INGRESS_MANIFESTS")
    assert not any("mcp-postgres" in m for m in manifests)


def test_no_live_mcp_postgres_references(fleet_text: str, verify_text: str) -> None:
    for text in (fleet_text, verify_text):
        code = "\n".join(
            line for line in text.splitlines() if not line.lstrip().startswith("#")
        )
        assert "mcp-postgres.korenet.cloud" not in code
        assert "deploy/k8s/mcp-postgres-crm/ingress.yaml" not in code


def _embedded_contract_check(verify_text: str) -> str:
    start = verify_text.index('python3 - "${MCP_SQL_DIR}/deployment.yaml"')
    body = verify_text[start:]
    return body.split("<<'PY'\n", 1)[1].split("\nPY\n", 1)[0]


@pytest.mark.skipif(
    not (MCP_SQL_DIR / "deployment.yaml").is_file(),
    reason="mcp-sql manifests not checked out",
)
def test_embedded_mcp_sql_contract_passes_on_repo_manifests(verify_text: str) -> None:
    pytest.importorskip("yaml")
    result = subprocess.run(
        [
            sys.executable,
            "-",
            str(MCP_SQL_DIR / "deployment.yaml"),
            str(MCP_SQL_DIR / "service.yaml"),
        ],
        input=_embedded_contract_check(verify_text),
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.skipif(
    not (MCP_SQL_DIR / "deployment.yaml").is_file(),
    reason="mcp-sql manifests not checked out",
)
def test_embedded_mcp_sql_contract_rejects_wrong_port(
    verify_text: str, tmp_path: Path
) -> None:
    pytest.importorskip("yaml")
    bad = tmp_path / "service.yaml"
    bad.write_text(
        (MCP_SQL_DIR / "service.yaml")
        .read_text(encoding="utf-8")
        .replace("port: 8080", "port: 5432"),
        encoding="utf-8",
    )
    result = subprocess.run(
        [sys.executable, "-", str(MCP_SQL_DIR / "deployment.yaml"), str(bad)],
        input=_embedded_contract_check(verify_text),
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert result.returncode == 1
    assert "expected 8080" in result.stdout
