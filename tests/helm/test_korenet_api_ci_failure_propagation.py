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
    assert tests["run"] == "python -m pytest -q"
    assert jobs["build"]["needs"] == "test"
    assert "always()" not in jobs["build"].get("if", "")


def test_root_ci_installs_ncd_barcode_dependency():
    root_requirements = (ROOT / "requirements.txt").read_text().splitlines()
    ncd_requirements = (
        (ROOT / "services/ncd-portal/requirements.txt").read_text().splitlines()
    )
    for dependency in ("python-barcode==", "qrcode[pil]=="):
        requirement = next(line for line in ncd_requirements if line.startswith(dependency))
        assert requirement in root_requirements
