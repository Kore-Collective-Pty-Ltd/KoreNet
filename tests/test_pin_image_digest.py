from __future__ import annotations

import importlib.util
from pathlib import Path

MODULE_PATH = (
    Path(__file__).parents[1] / "deploy" / "korenet-prod" / "scripts" / "pin_image_digest.py"
)
SPEC = importlib.util.spec_from_file_location("pin_image_digest", MODULE_PATH)
assert SPEC is not None and SPEC.loader is not None
pin_image_digest = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(pin_image_digest)

REPOSITORY = "korenetsacr.azurecr.io/payments"
TAG = "7.7.7"
DIGEST = "sha256:" + "a" * 64


def _deployment(image: str) -> dict[str, object]:
    return {
        "apiVersion": "apps/v1",
        "kind": "Deployment",
        "metadata": {"name": "payments"},
        "spec": {
            "template": {
                "spec": {
                    "initContainers": [{"name": "init", "image": image}],
                    "containers": [{"name": "app", "image": image}],
                }
            }
        },
    }


def test_pin_documents_rewrites_app_and_init_containers() -> None:
    documents, replacements = pin_image_digest.pin_documents(
        [_deployment(f"{REPOSITORY}:{TAG}")], REPOSITORY, TAG, DIGEST
    )

    containers = documents[0]["spec"]["template"]["spec"]
    assert replacements == 2
    assert containers["containers"][0]["image"] == f"{REPOSITORY}@{DIGEST}"
    assert containers["initContainers"][0]["image"] == f"{REPOSITORY}@{DIGEST}"


def test_pin_documents_rejects_render_without_expected_image() -> None:
    try:
        pin_image_digest.pin_documents(
            [_deployment("other.registry/image:1")], REPOSITORY, TAG, DIGEST
        )
    except ValueError as error:
        assert "did not contain expected image" in str(error)
    else:
        raise AssertionError("Expected fail-closed image mismatch")


def test_pin_documents_rejects_invalid_digest() -> None:
    try:
        pin_image_digest.pin_documents(
            [_deployment(f"{REPOSITORY}:{TAG}")], REPOSITORY, TAG, "sha256:abc"
        )
    except ValueError as error:
        assert "64 lowercase" in str(error)
    else:
        raise AssertionError("Expected invalid digest rejection")