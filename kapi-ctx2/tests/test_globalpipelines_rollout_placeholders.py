"""Placeholder-substitution safety for the GlobalPipelines rollout.

The manifest shipped in the executor image used GLOBALPIPELINES_IMAGE_PLACEHOLDER
while the rollout script substituted only the longer
"...@sha256:REPLACE_WITH_APPROVED_DIGEST" spelling. The residual check missed the
first spelling entirely, so an unresolved token could reach the cluster as an
unpullable image reference.
"""

from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from Scripts.rb_globalpipelines_rollout_001 import render_manifest as _render

ROOT = Path(__file__).resolve().parent.parent

APPROVED_IMAGE = (
    "korenetsacr.azurecr.io/korenet/globalpipelines@sha256:"
    "49e3f259cfc91b4ccf08f8ab706979469d7c7d4c66ac038cde0d431e3c9c78ca"
)
LONG_TOKEN = (
    "korenetsacr.azurecr.io/korenet/globalpipelines@sha256:REPLACE_WITH_APPROVED_DIGEST"
)
SHORT_TOKEN = "GLOBALPIPELINES_IMAGE_PLACEHOLDER"

MANIFEST = ROOT / "deploy" / "k8s" / "globalpipelines" / "deployment.yaml"


def _deployment(image: str) -> str:
    return yaml.safe_dump(
        {
            "apiVersion": "apps/v1",
            "kind": "Deployment",
            "metadata": {"name": "globalpipelines", "namespace": "korenet-copilot"},
            "spec": {
                "template": {
                    "spec": {
                        "containers": [
                            {"name": "globalpipelines", "image": image},
                            {
                                "name": "sidecar",
                                "image": "example.invalid/sidecar:unchanged",
                            },
                        ]
                    }
                }
            },
        }
    )


@pytest.mark.parametrize(
    "token",
    [
        LONG_TOKEN,
        SHORT_TOKEN,
        "korenetsacr.azurecr.io/korenet/globalpipelines@sha256:" + "a" * 64,
    ],
)
def test_requested_image_is_rendered_from_tokens_or_digest(token: str) -> None:
    rendered, residual = _render(_deployment(token), APPROVED_IMAGE)
    assert residual == []
    containers = yaml.safe_load(rendered)["spec"]["template"]["spec"]["containers"]
    assert containers[0]["image"] == APPROVED_IMAGE
    assert containers[1]["image"] == "example.invalid/sidecar:unchanged"


def test_short_token_would_have_survived_the_old_single_substitution() -> None:
    """Regression: the old code left the short token in place and passed."""
    manifest = _deployment(SHORT_TOKEN)
    old_rendered = manifest.replace(LONG_TOKEN, APPROVED_IMAGE)
    old_passed = not (
        "REPLACE_WITH_APPROVED_DIGEST" in old_rendered or "${" in old_rendered
    )
    assert old_passed, "old guard admitted the unresolved manifest"
    assert SHORT_TOKEN in old_rendered, "old code shipped an unpullable reference"

    _, residual = _render(manifest, APPROVED_IMAGE)
    assert residual == [] or SHORT_TOKEN not in _render(manifest, APPROVED_IMAGE)[0]


def test_unknown_placeholder_is_rejected() -> None:
    _, residual = _render(_deployment("SOME_OTHER_PLACEHOLDER"), APPROVED_IMAGE)
    assert "PLACEHOLDER" in residual


@pytest.mark.parametrize("token", [LONG_TOKEN, SHORT_TOKEN])
def test_sidecar_placeholder_is_not_replaced(token: str) -> None:
    document = yaml.safe_load(_deployment(APPROVED_IMAGE))
    document["spec"]["template"]["spec"]["containers"][1]["image"] = token
    rendered, residual = _render(yaml.safe_dump(document), APPROVED_IMAGE)
    assert residual
    containers = yaml.safe_load(rendered)["spec"]["template"]["spec"]["containers"]
    assert containers[1]["image"] == token


@pytest.mark.parametrize("image", [None, "", 123])
def test_invalid_source_image_is_rejected(image) -> None:
    document = yaml.safe_load(_deployment(APPROVED_IMAGE))
    document["spec"]["template"]["spec"]["containers"][0]["image"] = image
    _, residual = _render(yaml.safe_dump(document), APPROVED_IMAGE)
    assert residual == ["INVALID_IMAGE"]


@pytest.mark.parametrize(
    "text",
    [
        "kind: [",
        "kind: Service\n",
        _deployment(APPROVED_IMAGE) + "---\n" + _deployment(APPROVED_IMAGE),
    ],
)
def test_invalid_missing_or_ambiguous_target_is_rejected(text: str) -> None:
    _, residual = _render(text, APPROVED_IMAGE)
    assert residual


def test_duplicate_deployment_with_only_one_target_container_is_rejected() -> None:
    duplicate = yaml.safe_load(_deployment(APPROVED_IMAGE))
    duplicate["spec"]["template"]["spec"]["containers"] = [
        {"name": "other", "image": "example.invalid/other:unchanged"}
    ]
    text = _deployment(APPROVED_IMAGE) + "---\n" + yaml.safe_dump(duplicate)
    _, residual = _render(text, APPROVED_IMAGE)
    assert residual == ["GLOBALPIPELINES_CONTAINER_COUNT"]


@pytest.mark.parametrize("field", ["namespace", "container"])
def test_other_workload_targets_are_rejected(field: str) -> None:
    document = yaml.safe_load(_deployment(APPROVED_IMAGE))
    if field == "namespace":
        document["metadata"]["namespace"] = "other-namespace"
    else:
        document["spec"]["template"]["spec"]["containers"][0][
            "name"
        ] = "other-container"
    _, residual = _render(yaml.safe_dump(document), APPROVED_IMAGE)
    assert residual == ["GLOBALPIPELINES_CONTAINER_COUNT"]


def test_repo_manifest_renders_the_requested_image() -> None:
    text = MANIFEST.read_text(encoding="utf-8")
    rendered, residual = _render(text, APPROVED_IMAGE)
    assert residual == []
    documents = list(yaml.safe_load_all(rendered))
    original = list(yaml.safe_load_all(text))
    assert [document for document in documents if document["kind"] != "Deployment"] == [
        document for document in original if document["kind"] != "Deployment"
    ]
    deployment = next(
        document for document in documents if document["kind"] == "Deployment"
    )
    containers = deployment["spec"]["template"]["spec"]["containers"]
    assert (
        next(
            container
            for container in containers
            if container["name"] == "globalpipelines"
        )["image"]
        == APPROVED_IMAGE
    )
