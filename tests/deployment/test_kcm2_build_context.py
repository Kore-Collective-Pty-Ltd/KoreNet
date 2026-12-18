import json
import os
import shutil
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
PROJECT = ROOT / "CardManagementPortal.Module/CardManagementPortal.Module.csproj"
DOCKERFILE = ROOT / "CardManagementPortal.Module/Dockerfile"
WORKFLOW = ROOT / ".github/workflows/kcm2-portal-build.yml"
BUILD_CONFIG = (
    "Directory.Build.props",
    "Directory.Build.targets",
    "Directory.Packages.props",
    "NuGet.config",
    "global.json",
    ".editorconfig",
)


def _project_closure():
    pending = [PROJECT]
    projects = set()
    while pending:
        project = pending.pop().resolve()
        project.relative_to(ROOT)
        if project in projects:
            continue
        assert project.is_file(), f"Missing project: {project.relative_to(ROOT)}"
        projects.add(project)
        for reference in ET.parse(project).iter("ProjectReference"):
            pending.append(
                project.parent / reference.attrib["Include"].replace("\\", "/")
            )
    return projects


def test_docker_copies_complete_project_closure_before_restore_and_build():
    dockerfile = DOCKERFILE.read_text(encoding="utf-8")
    before_restore = dockerfile.split("RUN dotnet restore", 1)[0]
    before_build = dockerfile.split("RUN dotnet build", 1)[0]
    project_copies = {
        source
        for line in before_restore.splitlines()
        if line.startswith("COPY [")
        for source in json.loads(line.removeprefix("COPY "))[:-1]
    }
    projects = _project_closure()
    assert set(BUILD_CONFIG) <= project_copies
    assert {
        project.relative_to(ROOT).as_posix() for project in projects
    } <= project_copies
    for project in projects:
        directory = project.parent.relative_to(ROOT).as_posix()
        assert f"COPY {directory}/ {directory}/" in before_build


def test_workflow_stages_every_referenced_project(tmp_path):
    workflow = yaml.safe_load(WORKFLOW.read_text(encoding="utf-8"))
    stages = [
        step["run"]
        for step in workflow["jobs"]["build"]["steps"]
        if step.get("name") == "Prepare minimal KCM2 build context"
    ]
    assert len(stages) == 1
    bash = (
        str(
            Path(os.environ.get("ProgramFiles", "C:/Program Files"))
            / "Git/bin/bash.exe"
        )
        if os.name == "nt"
        else shutil.which("bash")
    )
    assert (
        bash and Path(bash).is_file()
    ), "Bash is required to test the real staging step"
    subprocess.run(
        [bash, "-c", stages[0]],
        cwd=ROOT,
        check=True,
        env={
            **os.environ,
            "RUNNER_TEMP": tmp_path.as_posix(),
            "GITHUB_RUN_ID": "offline-test",
            "GITHUB_RUN_ATTEMPT": "1",
            "GITHUB_ENV": (tmp_path / "github-env").as_posix(),
        },
        capture_output=True,
        text=True,
        timeout=60,
    )
    context = tmp_path / "kcm2-acr-context-offline-test-1"
    triggers = workflow.get("on", workflow.get(True))
    for name in BUILD_CONFIG:
        assert name in triggers["push"]["paths"]
        assert (context / name).read_bytes() == (ROOT / name).read_bytes()
    for project in _project_closure():
        relative = project.relative_to(ROOT)
        triggers = workflow.get("on", workflow.get(True))
        assert relative.parent.as_posix() + "/**" in triggers["push"]["paths"]
        assert (context / relative).is_file(), f"Staging omitted {relative}"
        assert (context / relative).read_bytes() == project.read_bytes()
        assert list(
            (context / relative.parent).rglob("*.cs")
        ), f"Staging omitted source for {relative}"
    assert (context / "config/fleet/kcm-upstream-sources.v1.json").is_file()
