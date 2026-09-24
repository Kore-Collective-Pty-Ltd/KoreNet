#!/usr/bin/env python3
from __future__ import annotations

import os
import re
import sys
from collections.abc import Iterable
from typing import Any

import yaml

WORKLOAD_KINDS = {"CronJob", "DaemonSet", "Deployment", "Job", "Pod", "StatefulSet"}
DIGEST_PATTERN = re.compile(r"^sha256:[a-f0-9]{64}$")


def _pod_spec(document: dict[str, Any]) -> dict[str, Any] | None:
    kind = document.get("kind")
    spec = document.get("spec", {})
    if kind == "Pod":
        return spec
    if kind == "CronJob":
        return spec.get("jobTemplate", {}).get("spec", {}).get("template", {}).get("spec")
    if kind in {"DaemonSet", "Deployment", "Job", "StatefulSet"}:
        return spec.get("template", {}).get("spec")
    return None


def pin_documents(
    documents: Iterable[object],
    repository: str,
    tag: str,
    digest: str,
) -> tuple[list[object], int]:
    if not repository or any(character.isspace() for character in repository):
        raise ValueError("KORENET_IMAGE_REPOSITORY is invalid")
    if not tag or tag == "latest" or any(character.isspace() for character in tag):
        raise ValueError("KORENET_IMAGE_TAG must be immutable and non-empty")
    if not DIGEST_PATTERN.fullmatch(digest):
        raise ValueError("KORENET_IMAGE_DIGEST must be sha256 followed by 64 lowercase hexadecimal characters")

    expected = f"{repository}:{tag}"
    pinned = f"{repository}@{digest}"
    materialized = list(documents)
    replacements = 0
    for document in materialized:
        if not isinstance(document, dict) or document.get("kind") not in WORKLOAD_KINDS:
            continue
        pod_spec = _pod_spec(document)
        if not pod_spec:
            raise ValueError(f"Malformed {document.get('kind')} has no pod spec")
        containers = [*pod_spec.get("initContainers", []), *pod_spec.get("containers", [])]
        for container in containers:
            if container.get("image") == expected:
                container["image"] = pinned
                replacements += 1

    if replacements == 0:
        raise ValueError(f"Rendered manifests did not contain expected image {expected}")
    return materialized, replacements


def main() -> int:
    try:
        documents = list(yaml.safe_load_all(sys.stdin.read()))
        pinned, replacements = pin_documents(
            documents,
            os.environ.get("KORENET_IMAGE_REPOSITORY", ""),
            os.environ.get("KORENET_IMAGE_TAG", ""),
            os.environ.get("KORENET_IMAGE_DIGEST", ""),
        )
        sys.stdout.write(yaml.safe_dump_all(pinned, sort_keys=False))
        print(f"Pinned {replacements} container image reference(s)", file=sys.stderr)
        return 0
    except (ValueError, yaml.YAMLError) as error:
        print(f"IMAGE DIGEST POLICY VIOLATION: {error}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())