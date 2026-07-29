import importlib.util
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
