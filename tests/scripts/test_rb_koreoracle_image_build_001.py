from __future__ import annotations

import importlib.util
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest
import yaml

REPO = Path(__file__).resolve().parents[2]
SCRIPTS = REPO / "Scripts"
SCRIPT = SCRIPTS / "rb_koreoracle_image_build_001.py"


def test_backend_build_uses_pinned_scoped_context() -> None:
    workflow = yaml.safe_load(
        (REPO / ".github/workflows/koreoracle-image-build.yml").read_text()
    )
    steps = {step.get("name"): step for step in workflow["jobs"]["build-only"]["steps"]}
    stage = steps["Stage KoreOracle backend context"]["run"]
    assert 'git archive "${SOURCE_SHA}"' in stage
    assert 'mktemp -d "${RUNNER_TEMP}/koreoracle-context.XXXXXX"' in stage
    for directory in (
        "KoreOracle.Module",
        "Common.Fabric",
        "Fabric.Data",
        "KoreNet.Common",
        "KoreChain.Validators",
        "RailSync.Contracts",
        "src/KoreNet.Messaging",
    ):
        assert directory in stage
    assert "-name bin -o -name obj" in stage
    build = steps["Build KoreOracle backend image"]["run"]
    assert '--file KoreOracle.Module/Dockerfile "${BACKEND_CONTEXT}"' in build
    assert "--file KoreOracle.Module/Dockerfile ." not in build
    dockerfile = (REPO / "KoreOracle.Module/Dockerfile").read_text()
    before_restore = dockerfile.split("RUN dotnet restore", 1)[0]
    assert '"RailSync.Contracts/RailSync.Contracts.csproj"' in before_restore
    for shared_file in (
        "Directory.Build.props",
        "Directory.Build.targets",
        "Directory.Packages.props",
        "global.json",
    ):
        assert shared_file in stage
        assert shared_file in before_restore


@pytest.mark.parametrize("missing_project", [False, True])
def test_backend_context_stages_pinned_files_and_cleans_after_failure(
    tmp_path: Path, missing_project: bool
) -> None:
    git = shutil.which("git")
    assert git, "Git is required for the build-context regression"
    if os.name == "nt":
        # git may resolve to <root>/mingw64/bin/git.exe or <root>/cmd/git.exe;
        # the bundled bash lives in <root>/bin or <root>/usr/bin.
        bash = next(
            (
                str(candidate)
                for parent in Path(git).resolve().parents
                for candidate in (
                    parent / "bin" / "bash.exe",
                    parent / "usr" / "bin" / "bash.exe",
                )
                if candidate.is_file()
            ),
            None,
        )
    else:
        bash = shutil.which("bash")
    assert bash and Path(bash).is_file(), "Bash is required for the workflow regression"
    checkout = tmp_path / "checkout"
    checkout.mkdir()
    runner_temp = tmp_path / "runner temp"
    runner_temp.mkdir()
    github_env = tmp_path / "github-env"
    env = {
        **os.environ,
        "GIT_CONFIG_NOSYSTEM": "1",
        "GIT_CONFIG_GLOBAL": os.devnull,
        "RUNNER_TEMP": runner_temp.as_posix(),
        "GITHUB_ENV": github_env.as_posix(),
    }

    def run_git(*args: str) -> str:
        return subprocess.run(
            [git, *args],
            cwd=checkout,
            env=env,
            check=True,
            capture_output=True,
            text=True,
        ).stdout.strip()

    run_git("init")
    files = [
        "KoreOracle.Module/Dockerfile",
        "Common.Fabric/source.cs",
        "Fabric.Data/source.cs",
        "KoreNet.Common/source.cs",
        "KoreChain.Validators/source.cs",
        "src/KoreNet.Messaging/source.cs",
        "RailSync.Contracts/source.cs",
        "Directory.Build.props",
        "Directory.Build.targets",
        "Directory.Packages.props",
        "global.json",
        ".dockerignore",
        "unrelated/artifact.dat",
    ]
    for directory in ("bin", "obj", "node_modules", "__pycache__"):
        files.append(f"KoreOracle.Module/{directory}/generated.dat")
    if not missing_project:
        files.append("RailSync.Contracts/RailSync.Contracts.csproj")
    for relative in files:
        target = checkout / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("pinned\n", encoding="utf-8")
    run_git("add", ".")
    run_git(
        "-c",
        "user.name=Test",
        "-c",
        "user.email=test@example.invalid",
        "-c",
        "commit.gpgsign=false",
        "commit",
        "-m",
        "fixture",
    )
    env["SOURCE_SHA"] = run_git("rev-parse", "HEAD")
    (checkout / "KoreOracle.Module/Dockerfile").write_text("dirty\n")
    (checkout / "KoreOracle.Module/untracked.dat").write_text("untracked\n")
    sentinel = runner_temp / "unrelated.dat"
    sentinel.write_text("keep\n")
    workflow = yaml.safe_load(
        (REPO / ".github/workflows/koreoracle-image-build.yml").read_text()
    )
    steps = {step.get("name"): step for step in workflow["jobs"]["build-only"]["steps"]}
    stage = subprocess.run(
        [bash, "-c", steps["Stage KoreOracle backend context"]["run"]],
        cwd=checkout,
        env=env,
        capture_output=True,
        text=True,
    )
    assert (stage.returncode != 0) == missing_project, stage.stderr
    context_value = github_env.read_text().strip().removeprefix("BACKEND_CONTEXT=")
    context = Path(context_value)
    assert context.is_dir()
    if not missing_project:
        assert (context / "KoreOracle.Module/Dockerfile").read_text() == "pinned\n"
        assert not (context / "KoreOracle.Module/untracked.dat").exists()
        assert not (context / "unrelated").exists()
        assert not (context / ".git").exists()
        for directory in ("bin", "obj", "node_modules", "__pycache__"):
            assert not (context / "KoreOracle.Module" / directory).exists()
    cleanup = steps["Clean KoreOracle backend context"]
    assert cleanup["if"] == "always()"
    subprocess.run(
        [bash, "-c", cleanup["run"]],
        cwd=checkout,
        env={**env, "BACKEND_CONTEXT": context_value},
        check=True,
        capture_output=True,
        text=True,
    )
    assert not context.exists()
    assert sentinel.read_text() == "keep\n"
    refused = subprocess.run(
        [bash, "-c", cleanup["run"]],
        cwd=checkout,
        env={**env, "BACKEND_CONTEXT": checkout.as_posix()},
        capture_output=True,
        text=True,
    )
    assert refused.returncode != 0
    assert checkout.is_dir()


def load_runbook():
    sys.path.insert(0, str(SCRIPTS))
    try:
        spec = importlib.util.spec_from_file_location("koreoracle_image_build", SCRIPT)
        assert spec and spec.loader
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        return module
    finally:
        sys.path.remove(str(SCRIPTS))


def test_dry_run_requires_exact_build_only_intent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    runbook = load_runbook()
    monkeypatch.setenv(
        "KORENET_RUNBOOK_PARAMETERS",
        '{"sourceSha":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",'
        '"executionIntentObject":{"runbookId":"RB-KOREORACLE-IMAGE-BUILD-001",'
        '"requestedAction":"BUILD_KOREORACLE_BACKEND_AND_MCP_IMAGES",'
        '"movesMoney":false,"deploymentPerformed":false},"execute":false}',
    )

    parameters = runbook.load_parameters()

    assert parameters["execute"] is False
    assert parameters["sourceSha"] == "a" * 40


def test_wrong_intent_is_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    runbook = load_runbook()
    monkeypatch.setenv(
        "KORENET_RUNBOOK_PARAMETERS",
        '{"sourceSha":"aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa",'
        '"executionIntentObject":{"runbookId":"RB-KOREORACLE-REPAIR-001",'
        '"requestedAction":"BUILD_KOREORACLE_BACKEND_AND_MCP_IMAGES",'
        '"movesMoney":false,"deploymentPerformed":false},"execute":false}',
    )

    with pytest.raises(runbook.build.RunbookError, match="build-only contract"):
        runbook.load_parameters()


def test_receipt_accepts_only_exact_immutable_repositories() -> None:
    runbook = load_runbook()
    correlation_id = "11111111-1111-4111-8111-111111111111"
    source_sha = "a" * 40
    receipt = {
        "eventType": "koreoracle.images.built",
        "runbookId": "RB-KOREORACLE-IMAGE-BUILD-001",
        "correlationId": correlation_id,
        "causationId": correlation_id,
        "timestampUtc": datetime.now(timezone.utc).isoformat(),
        "sourceSha": source_sha,
        "movesMoney": False,
        "deploymentPerformed": False,
        "images": {
            "backend": f"korenetsacr.azurecr.io/koreoracle@sha256:{'b' * 64}",
            "mcp": f"korenetsacr.azurecr.io/mcp/koreoracle@sha256:{'c' * 64}",
        },
    }

    assert (
        runbook.validate_receipt(receipt, source_sha, correlation_id)
        == receipt["images"]
    )

    receipt["images"][
        "backend"
    ] = f"korenetsacr.azurecr.io/korenet-api@sha256:{'b' * 64}"
    with pytest.raises(runbook.build.RunbookError, match="invalid KoreOracle image"):
        runbook.validate_receipt(receipt, source_sha, correlation_id)
