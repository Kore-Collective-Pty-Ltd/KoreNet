"""pg2sql regression: deploy/staging wires Azure SQL, not PostgreSQL.

The prod-*.yaml files are ``kubectl get -o yaml`` dumps applied to the staging
cluster by deploy/staging/Invoke-StagingSetup.ps1 / create-staging-cluster.sh.
Database access must use KORENET_SQL_CONNECTION_STRING from secret
korenet-secrets key sql-connection-string (never an inline value).
"""

from __future__ import annotations

import importlib.util
import re
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
STAGING = ROOT / "deploy" / "staging"
PROVISION = STAGING / "provision-backing-and-secrets.sh"
PROD_DEPLOY = STAGING / "prod-deploy.yaml"
PROD_NS_KORENET = STAGING / "prod-ns-korenet.yaml"
PROD_CONFIGMAP = STAGING / "prod-configmap.yaml"

_GUARD = ROOT / "Scripts" / "guards" / "check_no_postgres.py"
_spec = importlib.util.spec_from_file_location("check_no_postgres", _GUARD)
assert _spec and _spec.loader
_guard = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_guard)
PATTERNS = _guard.PATTERNS

SQL_ENV = "KORENET_SQL_CONNECTION_STRING"


def _lines(path: Path) -> list[str]:
    return path.read_text(encoding="utf-8").split("\n")


def _pg_hits(path: Path) -> list[str]:
    hits = []
    for n, line in enumerate(_lines(path), 1):
        for pat, desc in PATTERNS:
            if pat.search(line):
                hits.append(f"{path.name}:{n}: [{desc}]")
                break
    return hits


def test_prod_deploy_has_no_postgres_references() -> None:
    assert _pg_hits(PROD_DEPLOY) == []


def test_sql_env_is_always_a_korenet_secrets_secret_key_ref() -> None:
    for path in (PROD_DEPLOY, PROD_NS_KORENET):
        lines = _lines(path)
        for i, line in enumerate(lines):
            if re.match(rf"^\s*- name: {SQL_ENV}\s*$", line):
                block = "\n".join(x.strip() for x in lines[i + 1 : i + 5])
                assert block.startswith(
                    "valueFrom:\nsecretKeyRef:\nkey: sql-connection-string\nname: korenet-secrets"
                ), f"{path.name}:{i + 1}"


@pytest.mark.parametrize(
    "path,count",
    [(PROD_DEPLOY, 7), (PROD_NS_KORENET, 2)],
)
def test_ported_workloads_carry_sql_env(path: Path, count: int) -> None:
    n = sum(1 for x in _lines(path) if re.match(rf"^\s*- name: {SQL_ENV}\s*$", x))
    assert n >= count


def test_remaining_configmap_postgres_refs_are_only_the_excluded_autofix() -> None:
    # korenet-lick-autofix is an ungated bulk settlement requeue script and is
    # intentionally left untouched (EXCLUDED-UNGATED-FINANCIAL-WRITE).
    lines = _lines(PROD_CONFIGMAP)
    starts = [i for i, x in enumerate(lines) if x.startswith("- ")] + [len(lines)]
    owners = set()
    for s, e in zip(starts, starts[1:]):
        item = lines[s:e]
        if not any(any(p.search(x) for p, _ in PATTERNS) for x in item):
            continue
        name = next(
            (x.split(":", 1)[1].strip() for x in item if x.startswith("    name:")),
            None,
        )
        owners.add(name)
    # No references is a valid, stronger end-state; if any remain they may only
    # belong to the explicitly excluded ungated autofix artifact.
    assert owners <= {"korenet-lick-autofix"}, owners


def test_provision_script_wires_sql_without_ungated_legacy_pg() -> None:
    text = PROVISION.read_text(encoding="utf-8")
    # Current staging provisioning creates/reuses the Azure SQL backing service
    # itself, then makes the canonical keys authoritative in korenet-secrets.
    assert "az sql db create" in text
    assert "fill-korenet-secrets.py" in text
    assert '"sql-connection-string":"%s"' in text
    assert f'"{SQL_ENV}":"%s"' in text
    assert "postgresql://" not in text
    if "az postgres flexible-server create" in text:
        legacy = text.index('if [[ "${STAGING_PROVISION_LEGACY_PG:-0}" == "1" ]]; then')
        create = text.index("az postgres flexible-server create")
        assert create > legacy
        # The legacy password is only demanded inside the opt-in branch.
        assert text.index("STAGING_PG_ADMIN_PASSWORD:?") > legacy


def test_provision_script_parses() -> None:
    bash = shutil.which("bash")
    git_bash = Path(r"C:\Program Files\Git\bin\bash.exe")
    if git_bash.exists():
        bash = str(git_bash)
    if not bash:
        pytest.skip("bash not available")
    r = subprocess.run([bash, "-n", str(PROVISION)], capture_output=True, text=True)
    if r.returncode != 0 and "WSL" in (r.stderr + r.stdout):
        pytest.skip("only a WSL bash shim is available")
    assert r.returncode == 0, r.stderr
