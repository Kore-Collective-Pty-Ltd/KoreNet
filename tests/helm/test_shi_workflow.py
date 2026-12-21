import os
import shutil
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / ".github/workflows/omega10-shi-cicd.yml"
TARGETS = ("omega10-self-healing", "mcp-self-healing")


def _jobs():
    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))["jobs"]


def test_authentication_state_is_job_scoped():
    jobs = _jobs()
    for name in ("build-and-push", "deploy"):
        steps = jobs[name]["steps"]
        setup = next(
            step for step in steps if step.get("name") == "Isolate authentication state"
        )
        login = next(step for step in steps if step.get("uses") == "azure/login@v2")
        assert steps.index(setup) < steps.index(login)
        assert setup["shell"] == "bash"
        keys = (
            ("AZURE_CONFIG_DIR", "KUBECONFIG")
            if name == "deploy"
            else ("AZURE_CONFIG_DIR",)
        )
        for key in keys:
            line = next(line for line in setup["run"].splitlines() if key in line)
            for variable in (
                "RUNNER_TEMP",
                "GITHUB_RUN_ID",
                "GITHUB_RUN_ATTEMPT",
                "GITHUB_JOB",
                "GITHUB_ENV",
            ):
                assert "$" + variable in line


def test_rollback_requires_attempted_image_update():
    steps = _jobs()["deploy"]["steps"]
    baseline = next(step for step in steps if step.get("id") == "baseline")
    rollout = next(step for step in steps if step.get("name") == "Roll out new images")
    rollback = next(step for step in steps if step.get("name") == "Rollback on failure")
    assert steps.index(baseline) < steps.index(rollout)
    assert (
        rollback["env"]["SHI_ROLLBACK_REVISION"]
        == "${{ steps.baseline.outputs['omega10-self-healing'] }}"
    )
    assert (
        rollback["env"]["MCP_ROLLBACK_REVISION"]
        == "${{ steps.baseline.outputs['mcp-self-healing'] }}"
    )
    assert rollout["id"] == "rollout"
    assert rollback["if"] == (
        "failure() && (steps.rollout.outcome == 'success' || steps.rollout.outcome == 'failure')"
    )


@pytest.mark.parametrize("undo_failure", ("", *TARGETS))
@pytest.mark.parametrize("status_failure", ("", *TARGETS))
def test_rollback_attempts_both_targets_and_propagates_failure(
    undo_failure, status_failure
):
    bash = (
        "C:/Program Files/Git/bin/bash.exe" if os.name == "nt" else shutil.which("bash")
    )
    assert bash and Path(bash).is_file(), "Bash is required for offline workflow tests"
    script = next(
        step["run"]
        for step in _jobs()["deploy"]["steps"]
        if step.get("name") == "Rollback on failure"
    )
    mock = r"""
kubectl() {
  printf 'CALL:%s\n' "$*"
  case "$*" in
    "rollout undo deployment/$UNDO_FAILURE -n default --to-revision="*) return 1 ;;
    "rollout status deployment/$STATUS_FAILURE -n default --timeout=180s") return 1 ;;
    "rollout undo deployment/omega10-self-healing -n default --to-revision=11"|"rollout undo deployment/mcp-self-healing -n default --to-revision=22") return 0 ;;
    "rollout status deployment/omega10-self-healing -n default --timeout=180s"|"rollout status deployment/mcp-self-healing -n default --timeout=180s") return 0 ;;
    *) return 99 ;;
  esac
}
"""
    result = subprocess.run(
        [bash, "--noprofile", "--norc", "-e", "-o", "pipefail", "-c", mock + script],
        env={
            "PATH": "",
            "UNDO_FAILURE": undo_failure,
            "STATUS_FAILURE": status_failure,
            "SHI_ROLLBACK_REVISION": "11",
            "MCP_ROLLBACK_REVISION": "22",
            **({"SYSTEMROOT": os.environ["SYSTEMROOT"]} if os.name == "nt" else {}),
        },
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )
    output = result.stdout + result.stderr
    assert result.returncode == (1 if undo_failure or status_failure else 0), output
    for target, revision in zip(TARGETS, ("11", "22")):
        assert (
            f"CALL:rollout undo deployment/{target} -n default --to-revision={revision}"
            in output
        )
        verification = (
            f"CALL:rollout status deployment/{target} -n default --timeout=180s"
        )
        assert (verification in output) == (target != undo_failure), output
    if undo_failure or status_failure:
        assert "::error::" in output


@pytest.mark.parametrize("revision", ("", "0", "invalid", "11"))
def test_baseline_validation_prevents_updates_on_invalid_revision(revision):
    bash = (
        "C:/Program Files/Git/bin/bash.exe" if os.name == "nt" else shutil.which("bash")
    )
    assert bash and Path(bash).is_file()
    baseline = next(
        step["run"]
        for step in _jobs()["deploy"]["steps"]
        if step.get("id") == "baseline"
    )
    mock = 'kubectl() { if [[ "$1" == get ]]; then printf "%s" "$TEST_REVISION"; else return 0; fi; }\n'
    result = subprocess.run(
        [
            bash,
            "--noprofile",
            "--norc",
            "-e",
            "-o",
            "pipefail",
            "-c",
            mock + baseline + '\nprintf "UPDATES_ALLOWED\\n"',
        ],
        env={
            "PATH": "",
            "TEST_REVISION": revision,
            "GITHUB_OUTPUT": "/dev/null",
            **({"SYSTEMROOT": os.environ["SYSTEMROOT"]} if os.name == "nt" else {}),
        },
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )
    assert result.returncode == (0 if revision == "11" else 1)
    assert ("UPDATES_ALLOWED" in result.stdout) == (revision == "11")


def test_partial_image_update_restores_captured_templates():
    bash = (
        "C:/Program Files/Git/bin/bash.exe" if os.name == "nt" else shutil.which("bash")
    )
    assert bash and Path(bash).is_file()
    steps = _jobs()["deploy"]["steps"]
    baseline = next(step["run"] for step in steps if step.get("id") == "baseline")
    rollout = next(
        step["run"] for step in steps if step.get("id") == "rollout"
    ).replace("${{ needs.build-and-push.outputs.tag }}", "offline-test")
    rollback = next(
        step["run"] for step in steps if step.get("name") == "Rollback on failure"
    )
    mock = r"""
shi_template=baseline
mcp_template=baseline
kubectl() {
    case "$1 $2 $3" in
        "get deployment omega10-self-healing") printf '11' ;;
        "get deployment mcp-self-healing") printf '22' ;;
        "set image deployment/omega10-self-healing") shi_template=candidate ;;
        "set image deployment/mcp-self-healing") return 1 ;;
        "rollout undo deployment/omega10-self-healing")
            [[ "$6" == '--to-revision=11' ]] || return 99
            shi_template=baseline ;;
        "rollout undo deployment/mcp-self-healing")
            [[ "$6" == '--to-revision=22' ]] || return 99
            [[ "$mcp_template" == baseline ]] || return 99 ;;
        "rollout status deployment/omega10-self-healing") [[ "$shi_template" == baseline ]] ;;
        "rollout status deployment/mcp-self-healing") [[ "$mcp_template" == baseline ]] ;;
        *) return 99 ;;
    esac
}
"""
    capture = r"""
while IFS='=' read -r deployment revision; do
    case "$deployment" in
        omega10-self-healing) SHI_ROLLBACK_REVISION="$revision" ;;
        mcp-self-healing) MCP_ROLLBACK_REVISION="$revision" ;;
        *) exit 99 ;;
    esac
done < "$GITHUB_OUTPUT"
"""
    import tempfile

    with tempfile.TemporaryDirectory() as directory:
        result = subprocess.run(
            [
                bash,
                "--noprofile",
                "--norc",
                "-e",
                "-o",
                "pipefail",
                "-c",
                mock
                + baseline
                + capture
                + "\nset +e\n"
                + rollout
                + '\nupdate_status=$?\nset -e\n[[ "$update_status" == 1 ]]\n'
                + '[[ "$shi_template" == candidate && "$mcp_template" == baseline ]]\n'
                + rollback,
            ],
            env={
                "PATH": "",
                "GITHUB_OUTPUT": str(Path(directory) / "outputs").replace("\\", "/"),
                "ACR_NAME": "offline",
                "SHI_IMAGE": "shi",
                "MCP_IMAGE": "mcp",
                **({"SYSTEMROOT": os.environ["SYSTEMROOT"]} if os.name == "nt" else {}),
            },
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
    assert result.returncode == 0, result.stdout + result.stderr


@pytest.mark.parametrize("failed_target", ("", *TARGETS))
@pytest.mark.parametrize("failure_reason", ("unhealthy", "revision changed"))
def test_baseline_health_blocks_image_updates(failed_target, failure_reason):
    bash = (
        "C:/Program Files/Git/bin/bash.exe" if os.name == "nt" else shutil.which("bash")
    )
    assert bash and Path(bash).is_file()
    baseline = next(
        step["run"]
        for step in _jobs()["deploy"]["steps"]
        if step.get("id") == "baseline"
    )
    mock = r"""
kubectl() {
    case "$*" in
        "get deployment omega10-self-healing "*) printf '11' ;;
        "get deployment mcp-self-healing "*) printf '22' ;;
        "rollout status deployment/omega10-self-healing -n default --revision=11 --timeout=30s"|"rollout status deployment/mcp-self-healing -n default --revision=22 --timeout=30s")
            printf 'CHECK:%s\n' "$3"
            if [[ "$3" == "deployment/$FAILED_TARGET" ]]; then
                printf '%s\n' "$FAILURE_REASON" >&2
                return 1
            fi ;;
        *) return 99 ;;
    esac
}
"""
    result = subprocess.run(
        [
            bash,
            "--noprofile",
            "--norc",
            "-e",
            "-o",
            "pipefail",
            "-c",
            mock + baseline + '\nprintf "UPDATES_ALLOWED\\n"',
        ],
        env={
            "PATH": "",
            "FAILED_TARGET": failed_target,
            "FAILURE_REASON": failure_reason,
            "GITHUB_OUTPUT": "/dev/null",
            **({"SYSTEMROOT": os.environ["SYSTEMROOT"]} if os.name == "nt" else {}),
        },
        capture_output=True,
        text=True,
        timeout=10,
        check=False,
    )
    assert result.returncode == (1 if failed_target else 0), (
        result.stdout + result.stderr
    )
    assert ("UPDATES_ALLOWED" in result.stdout) == (not failed_target)
    if failed_target:
        assert "::error::Rollback baseline is not healthy" in result.stdout
        assert failure_reason in result.stderr
    else:
        for target in TARGETS:
            assert f"CHECK:deployment/{target}" in result.stdout
