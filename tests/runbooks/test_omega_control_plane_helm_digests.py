from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
CHARTS = ROOT / "Infrastructure" / "helm" / "korenet-umbrella" / "charts"


def render(chart: str, *values: str) -> str:
    command = ["helm", "template", "omega-test", str(CHARTS / chart)]
    for value in values:
        command.extend(["--set", value])
    result = subprocess.run(command, capture_output=True, text=True, check=False)
    if result.returncode != 0 and "not recognized" in result.stderr.lower():
        pytest.skip("helm is unavailable")
    assert result.returncode == 0, result.stderr
    return result.stdout


@pytest.mark.parametrize("chart", ["koreorchestrator", "koreaudit"])
def test_tag_remains_the_default(chart: str):
    output = render(
        chart,
        "image.repository=registry.example/omega",
        "image.tag=release-tag",
        "image.digest=",
    )
    assert 'image: "registry.example/omega:release-tag"' in output


@pytest.mark.parametrize("chart", ["koreorchestrator", "koreaudit"])
def test_digest_overrides_mutable_tag(chart: str):
    digest = "sha256:" + "a" * 64
    output = render(
        chart,
        "image.repository=registry.example/omega",
        "image.tag=ignored-tag",
        f"image.digest={digest}",
    )
    assert f'image: "registry.example/omega@{digest}"' in output
    assert "ignored-tag" not in output