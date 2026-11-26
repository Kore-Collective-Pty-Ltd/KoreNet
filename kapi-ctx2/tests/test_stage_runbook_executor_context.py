import importlib.util
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = (
    Path(__file__).parents[1]
    / "Scripts"
    / "deploy"
    / "stage_runbook_executor_context.py"
)
SPEC = importlib.util.spec_from_file_location("stage_runbook_executor_context", SCRIPT)
assert SPEC and SPEC.loader
stager = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(stager)


def write(path: Path, content: str = "content") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def test_stages_files_directories_and_globs(tmp_path):
    repo = tmp_path / "repo"
    stage = tmp_path / "stage"
    write(repo / "package.json")
    write(repo / "package-lock.json")
    write(repo / "src" / "index.ts")
    write(
        repo / "Dockerfile",
        "\n".join(
            [
                "FROM node:20 AS builder",
                "COPY package*.json ./",
                "COPY src/ ./src/",
                "COPY --from=builder /app/dist ./dist",
            ]
        ),
    )

    stager.stage_context(repo, stage, Path("Dockerfile"))

    assert (stage / "Dockerfile").is_file()
    assert (stage / "package.json").is_file()
    assert (stage / "package-lock.json").is_file()
    assert (stage / "src" / "index.ts").is_file()


def test_normalizes_staged_globalpipelines_image_without_changing_source(tmp_path):
    repo = tmp_path / "repo"
    stage = tmp_path / "stage"
    manifest = repo / stager.GLOBALPIPELINES_MANIFEST
    source = (
        b"containers:\r\n"
        b"  - name: globalpipelines\r\n"
        b"    image: korenetsacr.azurecr.io/korenet/globalpipelines@sha256:"
        + b"a" * 64
        + b"\r\n"
    )
    manifest.parent.mkdir(parents=True, exist_ok=True)
    manifest.write_bytes(source)
    write(
        repo / "Dockerfile",
        f"COPY {stager.GLOBALPIPELINES_MANIFEST.as_posix()} /app/deployment.yaml",
    )

    stager.stage_context(repo, stage, Path("Dockerfile"))

    staged = (stage / stager.GLOBALPIPELINES_MANIFEST).read_bytes()
    assert staged.count(stager.GLOBALPIPELINES_IMAGE_PLACEHOLDER.encode()) == 1
    assert b"@sha256:" not in staged
    assert staged.endswith(b"\r\n")
    assert staged.count(b"\r\n") == source.count(b"\r\n")
    assert manifest.read_bytes() == source


def test_normalizes_globalpipelines_manifest_awaiting_an_approved_digest(tmp_path):
    repo = tmp_path / "repo"
    stage = tmp_path / "stage"
    manifest = repo / stager.GLOBALPIPELINES_MANIFEST
    write(
        manifest,
        "    image: korenetsacr.azurecr.io/korenet/globalpipelines@sha256:"
        f"{stager.GLOBALPIPELINES_UNRESOLVED_DIGEST}\n",
    )
    write(
        repo / "Dockerfile",
        f"COPY {stager.GLOBALPIPELINES_MANIFEST.as_posix()} /app/deployment.yaml",
    )

    stager.stage_context(repo, stage, Path("Dockerfile"))

    staged = (stage / stager.GLOBALPIPELINES_MANIFEST).read_text(encoding="utf-8")
    assert staged.count(stager.GLOBALPIPELINES_IMAGE_PLACEHOLDER) == 1
    assert stager.GLOBALPIPELINES_UNRESOLVED_DIGEST not in staged


def test_rejects_globalpipelines_manifest_without_immutable_digest(tmp_path):
    repo = tmp_path / "repo"
    manifest = repo / stager.GLOBALPIPELINES_MANIFEST
    write(
        manifest, "    image: korenetsacr.azurecr.io/korenet/globalpipelines:latest\n"
    )
    write(
        repo / "Dockerfile",
        f"COPY {stager.GLOBALPIPELINES_MANIFEST.as_posix()} /app/deployment.yaml",
    )

    with pytest.raises(stager.StagingError, match="exactly one immutable image digest"):
        stager.stage_context(repo, tmp_path / "stage", Path("Dockerfile"))


def test_fails_when_copy_source_is_missing(tmp_path):
    repo = tmp_path / "repo"
    write(repo / "Dockerfile", "COPY missing.txt /app/missing.txt")

    with pytest.raises(stager.StagingError, match="matched nothing"):
        stager.stage_context(repo, tmp_path / "stage", Path("Dockerfile"))


def test_rejects_copy_source_path_traversal(tmp_path):
    repo = tmp_path / "repo"
    write(repo / "Dockerfile", "COPY ../secret.txt /app/secret.txt")

    with pytest.raises(stager.StagingError, match="inside the repository"):
        stager.stage_context(repo, tmp_path / "stage", Path("Dockerfile"))


@pytest.mark.parametrize("instruction", [
    "COPY present.txt missing.txt /app/",
    'COPY ["present.txt", "missing.txt", "/app/"]',
])
def test_validator_rejects_missing_secondary_copy_source(tmp_path, instruction):
    write(tmp_path / "present.txt")
    write(tmp_path / "Dockerfile", instruction)
    result = subprocess.run(
        [sys.executable, str(SCRIPT.with_name("validate_acr_build_context.py")),
         str(tmp_path), "Dockerfile"], capture_output=True, text=True, check=False,
    )
    assert result.returncode == 1
    assert "missing: missing.txt" in result.stdout


def test_validator_accepts_all_inputs_and_ignores_stage_copies(tmp_path):
    write(tmp_path / "first.txt")
    write(tmp_path / "second.txt")
    write(tmp_path / "Dockerfile", 'COPY ["first.txt", "second.txt", "/app/"]\nCOPY --from=builder /out /app/out\n')
    result = subprocess.run(
        [sys.executable, str(SCRIPT.with_name("validate_acr_build_context.py")),
         str(tmp_path), "Dockerfile"], capture_output=True, text=True, check=False,
    )
    assert result.returncode == 0
    assert "missing_copy_sources=0" in result.stdout



@pytest.mark.parametrize("source", ["../outside.txt", "/outside.txt"])
def test_validator_rejects_sources_outside_context(tmp_path, source):
    write(tmp_path / "Dockerfile", f"COPY {source} /app/")
    result = subprocess.run(
        [sys.executable, str(SCRIPT.with_name("validate_acr_build_context.py")),
         str(tmp_path), "Dockerfile"], capture_output=True, text=True, check=False,
    )
    assert result.returncode == 1
    assert "invalid build context:" in result.stdout


def test_validator_rejects_malformed_json_copy(tmp_path):
    write(tmp_path / "Dockerfile", 'COPY ["first.txt", broken]')
    result = subprocess.run(
        [sys.executable, str(SCRIPT.with_name("validate_acr_build_context.py")),
         str(tmp_path), "Dockerfile"], capture_output=True, text=True, check=False,
    )
    assert result.returncode == 1
    assert "invalid build context:" in result.stdout
