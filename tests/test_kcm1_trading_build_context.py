"""The KCM1 backend image builds from a materialized context, not the repo root,
so every `COPY shared/...` must be staged by the workflow or the ACR build fails.
"""

import re
from pathlib import Path

import yaml

ROOT = Path(__file__).parents[1]
WORKFLOW = ROOT / ".github" / "workflows" / "kcm1-trading-frontend-cicd.yml"
DOCKERFILE = ROOT / "services" / "koretradex-platform" / "Dockerfile"

_SHARED_COPY = re.compile(r"^COPY\s+shared/(\S+)", re.MULTILINE)


def _required_shared_files() -> set[str]:
    return set(_SHARED_COPY.findall(DOCKERFILE.read_text(encoding="utf-8")))


def test_dockerfile_declares_shared_dependencies():
    assert _required_shared_files(), "backend Dockerfile declares no shared/ COPY"


def test_every_shared_dependency_exists_in_the_repository():
    for name in _required_shared_files():
        assert (ROOT / "services" / "shared" / name).is_file(), f"missing services/shared/{name}"


def test_every_shared_dependency_is_staged_into_the_build_context():
    text = WORKFLOW.read_text(encoding="utf-8")
    for name in _required_shared_files():
        expected = f"cp services/shared/{name} .artifacts/koretradex-context/shared/"
        assert expected in text, f"workflow does not stage services/shared/{name}"


def test_shared_dependencies_retrigger_the_build():
    parsed = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    # PyYAML parses the `on:` key as the boolean True.
    triggers = parsed.get("on", parsed.get(True))
    for name in _required_shared_files():
        path = f"services/shared/{name}"
        assert path in triggers["push"]["paths"], f"push trigger missing {path}"
        assert path in triggers["pull_request"]["paths"], f"pull_request trigger missing {path}"
