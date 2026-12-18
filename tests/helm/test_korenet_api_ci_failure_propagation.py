import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]


def test_api_build_requires_successful_install_and_tests():
    workflow = yaml.safe_load(
        (ROOT / ".github/workflows/korenet-api-deploy.yml").read_text(encoding="utf-8")
    )
    jobs = workflow["jobs"]
    steps = {step.get("name"): step for step in jobs["test"]["steps"]}
    install = steps["Install dependencies"]
    tests = steps["Run tests"]
    assert install["shell"] == "bash"
    assert "set -euo pipefail" in install["run"]
    assert "python -m pip install -r requirements.txt" in install["run"]
    assert "|| true" not in install["run"]
    assert not install.get("continue-on-error", False)
    assert not tests.get("continue-on-error", False)
    assert not jobs["test"].get("continue-on-error", False)
    assert tests["shell"] == "bash"
    assert "|| true" not in tests["run"]
    commands = [
        line.strip()
        for line in tests["run"].splitlines()
        if line.strip() and not line.lstrip().startswith("#")
    ]
    assert commands[0] == "pytest --collect-only -q"
    bounded_runs = [
        command
        for command in commands
        if re.fullmatch(
            r"timeout [1-9][0-9]*m pytest -rfE -o faulthandler_timeout=300 "
            r"> pytest-report\.txt 2>&1",
            command,
        )
    ]
    assert len(bounded_runs) == 1
    bounded_run = bounded_runs[0]
    canonical_ci = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    assert bounded_run in canonical_ci
    run_index = commands.index(bounded_run)
    assert commands[run_index - 1] == "set +e"
    assert commands[run_index + 1 : run_index + 3] == ["pytest_status=$?", "set -e"]
    assert commands[-1] == (
        "python Scripts/check_test_ratchet.py tests/known-failures.txt "
        "--report pytest-report.txt"
    )
    assert jobs["build"]["needs"] == "test"
    assert "always()" not in jobs["build"].get("if", "")


def test_root_ci_installs_ncd_barcode_dependency():
    root_requirements = (ROOT / "requirements.txt").read_text().splitlines()
    ncd_requirements = (
        (ROOT / "services/ncd-portal/requirements.txt").read_text().splitlines()
    )
    for dependency in ("python-barcode==", "qrcode[pil]=="):
        requirement = next(
            line for line in ncd_requirements if line.startswith(dependency)
        )
        assert requirement in root_requirements


def test_mutating_hooks_are_isolated_from_test_checkout():
    workflow = yaml.safe_load(
        (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    )
    test_steps = workflow["jobs"]["test"]["steps"]
    assert not any("pre-commit run" in step.get("run", "") for step in test_steps)
    lint = workflow["jobs"]["format-hooks"]
    # GitHub-hosted is the default runner posture (.github/runner-posture-exemptions.yml).
    assert lint["runs-on"] == "ubuntu-latest"
    assert lint["steps"][0]["uses"] == "actions/checkout@v4"
    assert lint["steps"][0]["with"]["fetch-depth"] == 0
    hook = next(
        step for step in lint["steps"] if step.get("name") == "Run pre-commit checks"
    )
    assert 'pre-commit run --from-ref="origin/${BASE_REF}" --to-ref=HEAD' in hook["run"]
    assert "|| true" not in hook["run"]
    for name, expected in (
        ("Check formatting (black)", "black --check"),
        ("Check import order (isort)", "isort --check-only"),
    ):
        step = next(step for step in test_steps if step.get("name") == name)
        assert expected in step["run"]

