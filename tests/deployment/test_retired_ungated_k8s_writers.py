"""Retired ungated financial writers stay neutralised (remed/retire-ungated-writers-k8s).

Each artifact below writes settlement / ledger / balance / payment state with no
runbook gate (``CONFIRM RUNBOOK EXECUTION`` + PNR preflight). They are retired
reversibly - never deleted - so that re-applying or re-running them cannot write:

* Job      -> ``spec.suspend: true`` + ``korenet.cloud/retired`` annotations
* CronJob  -> ``spec.suspend: true`` + annotations
* Deployment -> ``spec.replicas: 0`` + annotations (no HPA may scale it back up)
* shell / ConfigMap script -> fail-closed ``exit 13`` straight after shebang/set

Rebuild any of them as a gated runbook rather than un-retiring in place.
"""

from __future__ import annotations

import re
import shutil
import subprocess
from functools import lru_cache
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
STAGING = ROOT / "deploy" / "staging"

RETIRED_KEY = "korenet.cloud/retired"
RETIRED_VALUE = "ungated-financial-write"
REASON_KEY = "korenet.cloud/retired-reason"
GUARD = 'echo "RETIRED (fail-closed): ungated ledger/settlement write; rebuild as gated runbook" >&2'
EXIT_CODE = 13

_LOADER = getattr(yaml, "CSafeLoader", yaml.SafeLoader)
_WRITE_SQL = re.compile(
    r"\b(INSERT|UPDATE|DELETE|UPSERT|MERGE|TRUNCATE|ALTER|DROP|CREATE)\b", re.I
)


@lru_cache(maxsize=None)
def _objects(rel: str) -> tuple[dict[str, Any], ...]:
    """All Kubernetes objects in a file, flattening ``kind: List`` dumps."""
    path = ROOT / rel
    if not path.exists():
        pytest.skip(f"{rel} not present in this checkout")
    out: list[dict[str, Any]] = []
    for doc in yaml.load_all(path.read_text(encoding="utf-8"), Loader=_LOADER):
        if not doc:
            continue
        if doc.get("kind") == "List":
            out.extend(doc.get("items") or [])
        else:
            out.append(doc)
    return tuple(out)


def _get(
    rel: str, kind: str, name: str, namespace: str | None = None
) -> dict[str, Any]:
    hits = [
        o
        for o in _objects(rel)
        if o.get("kind") == kind
        and o["metadata"]["name"] == name
        and (namespace is None or o["metadata"].get("namespace") == namespace)
    ]
    assert (
        len(hits) == 1
    ), f"{rel}: expected exactly one {kind}/{name}, found {len(hits)}"
    return hits[0]


def _assert_retired_annotations(obj: dict[str, Any], where: str) -> None:
    ann = obj["metadata"].get("annotations") or {}
    assert ann.get(RETIRED_KEY) == RETIRED_VALUE, where
    reason = ann.get(REASON_KEY, "")
    assert "no runbook gate" in reason and "gated runbook" in reason, where


def _bash() -> str:
    git_bash = Path(r"C:\Program Files\Git\bin\bash.exe")
    if git_bash.exists():
        return str(git_bash)
    found = shutil.which("bash")
    if not found:
        pytest.skip("bash not available")
    return found


def _run_bash(args: list[str]) -> subprocess.CompletedProcess[str]:
    r = subprocess.run([_bash(), *args], capture_output=True, text=True, timeout=60)
    if r.returncode != 0 and "WSL" in (r.stderr + r.stdout):
        pytest.skip("only a WSL bash shim is available")
    return r


# --------------------------------------------------------------------------- Jobs

RETIRED_JOBS = [
    (
        "Infrastructure/k8s/banking-portal-seed-job.yaml",
        "banking-portal-seed",
        "default",
    ),
    (
        "deploy/k8s/jobs/settlement-status-migration-job.yaml",
        "settlement-status-migration",
        "korenetprod",
    ),
    (
        "entry-to-entry-settlement-job.yaml",
        "entry-to-entry-settlement-100k",
        "korenet-prod",
    ),
    ("deploy_vault_pairings_job.yaml", "deploy-vault-pairings", "korenet"),
]


@pytest.mark.parametrize("rel,name,ns", RETIRED_JOBS)
def test_ungated_writer_job_is_suspended(rel: str, name: str, ns: str) -> None:
    job = _get(rel, "Job", name, ns)
    assert job["spec"].get("suspend") is True, f"{rel}: Job/{name} must be suspended"
    _assert_retired_annotations(job, f"{rel}: Job/{name}")


def test_banking_portal_seed_checker_stays_read_only() -> None:
    rel = "Infrastructure/k8s/banking-portal-seed-check-job.yaml"
    job = _get(rel, "Job", "banking-portal-seed-check", "default")
    script = "\n".join(job["spec"]["template"]["spec"]["containers"][0]["command"])
    # PG-retirement (epic #7978) ported the checker from psql to sqlcmd; accept
    # either read form — the contract is SELECT-only, not the client binary.
    queries = re.findall(r'psql -tAc "(.*)"', script)
    queries += [
        q.split(";", 1)[-1]
        for q in re.findall(r'sqlcmd[^\n]*?-Q "(.*?)"', script)
    ]
    assert queries, "checker no longer issues the expected read queries"
    for q in queries:
        assert q.lstrip().upper().startswith("SELECT"), q
        assert not _WRITE_SQL.search(q), q


# ---------------------------------------------------------------- staging dumps


def test_lick_autofix_cronjob_is_suspended() -> None:
    cj = _get(
        "deploy/staging/prod-cronjob.yaml", "CronJob", "korenet-lick-autofix", "default"
    )
    assert cj["spec"].get("suspend") is True
    _assert_retired_annotations(cj, "CronJob/korenet-lick-autofix")


def test_no_staging_cronjob_mounts_lick_autofix_unsuspended() -> None:
    for rel in (
        "deploy/staging/prod-cronjob.yaml",
        "deploy/staging/prod-ns-korenet.yaml",
    ):
        for o in _objects(rel):
            if o.get("kind") != "CronJob":
                continue
            vols = (
                o["spec"]["jobTemplate"]["spec"]["template"]["spec"].get("volumes")
                or []
            )
            cms = {(v.get("configMap") or {}).get("name", "") for v in vols}
            if any("lick-autofix" in c for c in cms):
                assert (
                    o["spec"].get("suspend") is True
                ), f"{rel}: CronJob/{o['metadata']['name']}"


def test_ms_vale_proxy_is_scaled_to_zero() -> None:
    rel = "deploy/staging/prod-ns-korenet.yaml"
    dep = _get(rel, "Deployment", "ms-vale-proxy", "korenet")
    assert dep["spec"].get("replicas") == 0
    _assert_retired_annotations(dep, "Deployment/ms-vale-proxy")
    for o in _objects(rel):
        if o.get("kind") == "HorizontalPodAutoscaler":
            ref = o["spec"].get("scaleTargetRef") or {}
            assert (
                ref.get("name") != "ms-vale-proxy"
            ), "an HPA would scale the retired proxy back up"


LICK_SCRIPTS = [
    ("deploy/staging/prod-ns-korenet.yaml", "lick-autofix", "korenet"),
    (
        "deploy/staging/prod-ns-korenet.yaml",
        "korenet-akskoreneet-lick-autofix",
        "korenet",
    ),
    ("deploy/staging/prod-configmap.yaml", "korenet-lick-autofix", "default"),
]


def _guard_index(lines: list[str]) -> int:
    assert lines[0].startswith("#!"), lines[0]
    i = 1
    while i < len(lines) and (lines[i].startswith("set ") or not lines[i].strip()):
        if lines[i] == GUARD:
            break
        i += 1
    assert (
        lines[i] == GUARD
    ), f"guard missing directly after shebang/set: {lines[: i + 1]}"
    assert lines[i + 1].strip() == f"exit {EXIT_CODE}"
    return i


@pytest.mark.parametrize("rel,name,ns", LICK_SCRIPTS)
def test_lick_autofix_script_fails_closed_before_requeue(
    rel: str, name: str, ns: str
) -> None:
    cm = _get(rel, "ConfigMap", name, ns)
    script = cm["data"]["run_all.sh"]
    lines = script.split("\n")
    g = _guard_index(lines)
    requeue = next(
        i
        for i, x in enumerate(lines)
        if "UPDATE settlements SET status = 'requeued'" in x
    )
    assert g < requeue


@pytest.mark.parametrize("rel,name,ns", LICK_SCRIPTS)
def test_lick_autofix_script_exits_13_when_run(
    rel: str, name: str, ns: str, tmp_path: Path
) -> None:
    script = _get(rel, "ConfigMap", name, ns)["data"]["run_all.sh"]
    target = tmp_path / "run_all.sh"
    target.write_bytes(script.encode("utf-8"))
    r = _run_bash([str(target)])
    assert r.returncode == EXIT_CODE, (r.returncode, r.stderr)
    assert "RETIRED (fail-closed)" in r.stderr
    assert r.stdout == ""


# ------------------------------------------------------------------ shell scripts

RETIRED_SHELL = [
    "Operations/TransactionRealignment/scripts/orchestrate_realignment.sh",
    "Scripts/TransactionRealignment/bash/full_realign_fix.sh",
]


@pytest.mark.parametrize("rel", RETIRED_SHELL)
def test_realignment_shell_is_retired(rel: str) -> None:
    path = ROOT / rel
    if not path.exists():
        pytest.skip(f"{rel} not present in this checkout")
    _guard_index(path.read_text(encoding="utf-8").split("\n"))
    assert _run_bash(["-n", str(path)]).returncode == 0


@pytest.mark.parametrize("rel", RETIRED_SHELL)
def test_realignment_shell_exits_13_when_run(rel: str) -> None:
    path = ROOT / rel
    if not path.exists():
        pytest.skip(f"{rel} not present in this checkout")
    r = _run_bash([str(path)])
    assert r.returncode == EXIT_CODE, (r.returncode, r.stderr)
    assert "RETIRED (fail-closed)" in r.stderr
    assert r.stdout == ""


LICK_CHART = ROOT / "Infrastructure" / "helm" / "korenet-umbrella" / "charts" / "lick"


def test_lick_chart_autofix_cronjob_is_suspended_by_default() -> None:
    """The live lick-autofix CronJobs come from this chart; it must render suspended."""
    template = (LICK_CHART / "templates" / "cronjob-autofix.yaml").read_text(
        encoding="utf-8"
    )
    assert re.search(
        r'^\s*suspend: \{\{ if hasKey \.Values\.autoRecovery "suspend" \}\}'
        r"\{\{ \.Values\.autoRecovery\.suspend \}\}\{\{ else \}\}true\{\{ end \}\}\s*$",
        template,
        re.M,
    ), "cronjob-autofix.yaml must default spec.suspend to true"
    values = yaml.load(
        (LICK_CHART / "values.yaml").read_text(encoding="utf-8"), Loader=_LOADER
    )
    assert values["autoRecovery"]["suspend"] is True


def test_ms_vale_proxy_approved_replicas_is_zero() -> None:
    docs = _objects("deploy/staging/prod-ns-korenet.yaml")
    dep = next(
        o
        for o in docs
        if o.get("kind") == "Deployment"
        and o["metadata"]["name"] == "ms-vale-proxy"
        and o["metadata"].get("namespace") == "korenet"
    )
    assert dep["metadata"]["annotations"]["korenet.io/approved-replicas"] == "0"
