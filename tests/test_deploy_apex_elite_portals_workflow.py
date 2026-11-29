import os
import re
import shutil
import stat
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "deploy-apex-elite-portals.yml"
AUTH = ROOT / "services" / "shared" / "korenet_auth.py"
WORKLOAD_KINDS = {"Deployment": "deployment.apps", "StatefulSet": "statefulset.apps"}

FAKE_KUBECTL = r"""#!/usr/bin/env python3
import os, sys, yaml
args = sys.argv[1:]
manifest = os.environ["FAKE_MANIFEST"]
docs = [d for d in yaml.safe_load_all(open(manifest)) if d]
kinds = {"Deployment": "deployment.apps", "StatefulSet": "statefulset.apps"}
if args[:2] == ["get", "-f"]:
    for d in docs:
        prefix = kinds.get(d["kind"], d["kind"].lower())
        print(f"{prefix}/{d['metadata']['name']}")
elif args[:2] == ["rollout", "status"]:
    open(os.environ["FAKE_LOG"], "a").write(args[2] + "\n")
else:
    raise SystemExit(f"unexpected kubectl call: {args}")
"""


def _workflow() -> dict:
    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))


def _steps() -> dict:
    return {s["name"]: s for s in _workflow()["jobs"]["deploy"]["steps"]}


def _portals() -> list[str]:
    return _workflow()["jobs"]["deploy"]["strategy"]["matrix"]["portal"]


def _workload(portal: str) -> dict:
    docs = yaml.safe_load_all((ROOT / "services" / portal / "k8s.yaml").read_text())
    matches = [
        d
        for d in docs
        if d and d.get("kind") in WORKLOAD_KINDS and d["metadata"]["name"] == portal
    ]
    assert len(matches) == 1, portal
    return matches[0]


def _default_bypass() -> set[str]:
    block = re.search(r"_DEFAULT_BYPASS = \{(.*?)\}", AUTH.read_text(), re.S).group(1)
    return set(re.findall(r'"([^"]+)"', block))


def test_workflow_checks_workload_from_manifest_not_hardcoded_deployment() -> None:
    steps = _steps()
    rollout = steps["Verify Workload Rollout"]["run"]
    health = steps["Readiness Endpoint Check"]["run"]

    assert "deployment/${{ matrix.portal }}" not in rollout
    assert 'kubectl get -f "$MANIFEST"' in rollout
    assert "kubectl exec" not in health
    assert "/api/apex-elite/master-dashboard" not in health
    assert "kubectl port-forward" in health
    assert "readinessProbe.httpGet" in health
    assert "|| echo" not in rollout + health


@pytest.mark.parametrize("portal", ["ncd-portal", "crm-portal"])
def test_rollout_step_targets_declared_workload_kind(
    portal: str, tmp_path: Path
) -> None:
    kubectl = tmp_path / "kubectl"
    kubectl.write_text(FAKE_KUBECTL)
    kubectl.chmod(kubectl.stat().st_mode | stat.S_IEXEC)
    # The fake kubectl is a python3 script; guarantee a python3 on PATH that
    # has PyYAML by shimming to the interpreter running this test suite.
    python3_shim = tmp_path / "python3"
    python3_shim.write_text(
        '#!/bin/bash\nexec "%s" "$@"\n' % sys.executable.replace(os.sep, "/")
    )
    python3_shim.chmod(python3_shim.stat().st_mode | stat.S_IEXEC)
    log = tmp_path / "rollout.log"
    env_file = tmp_path / "github_env"
    script = re.sub(
        r"\$\{\{\s*(matrix\.portal|inputs\.namespace)\s*\}\}",
        lambda m: portal if m.group(1) == "matrix.portal" else "default",
        _steps()["Verify Workload Rollout"]["run"],
    )
    env = {
        **os.environ,
        "PATH": f"{tmp_path}{os.pathsep}{os.environ['PATH']}",
        "FAKE_MANIFEST": str(ROOT / "services" / portal / "k8s.yaml"),
        "FAKE_LOG": str(log),
        "GITHUB_ENV": str(env_file),
    }
    bash = shutil.which("bash")
    assert bash is not None, "POSIX bash is required to exercise the workflow step"
    subprocess.run(
        [bash, "-eo", "pipefail", "-c", script], cwd=ROOT, env=env, check=True
    )

    expected = f"{WORKLOAD_KINDS[_workload(portal)['kind']]}/{portal}"
    assert log.read_text().split() == [expected]
    assert env_file.read_text().strip() == f"WORKLOAD={expected}"


def test_ncd_portal_is_a_statefulset() -> None:
    assert _workload("ncd-portal")["kind"] == "StatefulSet"


@pytest.mark.parametrize("portal", _portals())
def test_portal_readiness_probe_is_unauthenticated_http(portal: str) -> None:
    workload = _workload(portal)
    container = next(
        c
        for c in workload["spec"]["template"]["spec"]["containers"]
        if c["name"] == portal
    )
    probe = container["readinessProbe"]["httpGet"]
    assert probe["path"] and probe["port"]

    extra = {
        p.strip()
        for e in container.get("env", [])
        if e.get("name") == "AUTH_BYPASS_PATHS"
        for p in e.get("value", "").split(",")
        if p.strip()
    }
    bypass = _default_bypass() | extra
    assert any(
        probe["path"] == p or probe["path"].startswith(p.rstrip("/") + "/")
        for p in bypass
    ), f"{portal} readiness path {probe['path']} requires auth"
