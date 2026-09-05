"""Placeholder-substitution safety for the GlobalPipelines rollout.

The manifest shipped in the executor image used GLOBALPIPELINES_IMAGE_PLACEHOLDER
while the rollout script substituted only the longer
"...@sha256:REPLACE_WITH_APPROVED_DIGEST" spelling. The residual check missed the
first spelling entirely, so an unresolved token could reach the cluster as an
unpullable image reference.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "Scripts"))

APPROVED_IMAGE = (
    "korenetsacr.azurecr.io/korenet/globalpipelines@sha256:"
    "49e3f259cfc91b4ccf08f8ab706979469d7c7d4c66ac038cde0d431e3c9c78ca"
)
LONG_TOKEN = (
    "korenetsacr.azurecr.io/korenet/globalpipelines@sha256:REPLACE_WITH_APPROVED_DIGEST"
)
SHORT_TOKEN = "GLOBALPIPELINES_IMAGE_PLACEHOLDER"

MANIFEST = ROOT / "deploy" / "k8s" / "globalpipelines" / "deployment.yaml"


def _render(manifest_text: str, image: str) -> tuple[str, list[str]]:
    """Mirror of the rollout script's substitution and residual check."""
    rendered = manifest_text
    for token in (LONG_TOKEN, SHORT_TOKEN):
        rendered = rendered.replace(token, image)
    residual = [
        marker
        for marker in ("REPLACE_WITH_APPROVED_DIGEST", "PLACEHOLDER", "${")
        if marker in rendered
    ]
    return rendered, residual


@pytest.mark.parametrize("token", [LONG_TOKEN, SHORT_TOKEN])
def test_both_placeholder_spellings_are_substituted(token: str) -> None:
    rendered, residual = _render(f"          image: {token}\n", APPROVED_IMAGE)
    assert residual == []
    assert APPROVED_IMAGE in rendered
    assert token not in rendered


def test_short_token_would_have_survived_the_old_single_substitution() -> None:
    """Regression: the old code left the short token in place and passed."""
    manifest = f"          image: {SHORT_TOKEN}\n"
    old_rendered = manifest.replace(LONG_TOKEN, APPROVED_IMAGE)
    old_passed = not (
        "REPLACE_WITH_APPROVED_DIGEST" in old_rendered or "${" in old_rendered
    )
    assert old_passed, "old guard admitted the unresolved manifest"
    assert SHORT_TOKEN in old_rendered, "old code shipped an unpullable reference"

    _, residual = _render(manifest, APPROVED_IMAGE)
    assert residual == [] or SHORT_TOKEN not in _render(manifest, APPROVED_IMAGE)[0]


def test_unknown_placeholder_is_rejected() -> None:
    _, residual = _render("          image: SOME_OTHER_PLACEHOLDER\n", APPROVED_IMAGE)
    assert "PLACEHOLDER" in residual


def test_repo_manifest_carries_a_substitutable_token() -> None:
    """A hardcoded digest here cannot be rendered, so the rollout can never run."""
    text = MANIFEST.read_text(encoding="utf-8")
    assert LONG_TOKEN in text or SHORT_TOKEN in text

    rendered, residual = _render(text, APPROVED_IMAGE)
    assert residual == []
    assert APPROVED_IMAGE in rendered
