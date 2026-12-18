from __future__ import annotations

import hashlib
import json
import shutil
import subprocess
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
PWSH = shutil.which("pwsh")
pytestmark = pytest.mark.skipif(PWSH is None, reason="PowerShell 7 is required")


@pytest.fixture(scope="module")
def context(tmp_path_factory):
    target = tmp_path_factory.mktemp("teams-packaging") / "context"
    subprocess.run(
        [
            PWSH,
            "-NoProfile",
            "-File",
            str(ROOT / "Scripts" / "deploy" / "stage-teams-review-context.ps1"),
            "-StageRoot",
            str(target),
        ],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
        timeout=180,
    )
    return target


def test_staged_projects_and_protobuf_inputs_are_complete(context):
    for project in context.rglob("*.csproj"):
        tree = ET.parse(project)
        for reference in tree.findall(".//ProjectReference"):
            relative = reference.attrib["Include"].replace("\\", "/")
            assert (project.parent / relative).is_file(), relative
        for protobuf in tree.findall(".//Protobuf"):
            relative = protobuf.attrib["Include"].replace("\\", "/")
            assert (project.parent / relative).is_file(), relative
    assert (context / "Common.Fabric/ALIE/alie-spec/pep/opa/data.static.json").is_file()


def test_runtime_configuration_preserves_bot_identity_and_externalizes_telemetry(
    context,
):
    module = "MSTeamsNotification.Module"
    original = json.loads(
        (ROOT / module / "appsettings.json").read_text(encoding="utf-8-sig")
    )
    staged = json.loads((context / module / "appsettings.json").read_text())
    assert len(staged["BotAgents"]) == len(original["BotAgents"])
    assert [(bot["Name"], bot["AppId"]) for bot in staged["BotAgents"]] == [
        (bot["Name"], bot["AppId"]) for bot in original["BotAgents"]
    ]
    assert staged["ApplicationInsights"]["ConnectionString"] is None
    assert staged["ApplicationInsights"]["ApiKey"] is None
    assert (context / "Teams.Integration.Module/appsettings.json").is_file()


def test_manifest_attests_output_and_declares_external_configuration(context):
    manifest = json.loads((context / "source-manifest.json").read_text())
    assert manifest["productionEligible"] is False
    for record in manifest["files"]:
        assert (
            hashlib.sha256((context / record["path"]).read_bytes()).hexdigest()
            == record["sha256"]
        )
        assert len(record["sourceSha256"]) == 64
    bot = next(
        record
        for record in manifest["files"]
        if record["path"] == "MSTeamsNotification.Module/appsettings.json"
    )
    assert bot["requiredExternalConfiguration"] == [
        "ApplicationInsights:ConnectionString",
        "ApplicationInsights:ApiKey",
    ]


@pytest.mark.parametrize(
    "module", ["MSTeamsNotification.Module", "Teams.Integration.Module"]
)
def test_runtime_dockerfile_restores_contracts_before_non_root_publish(module):
    dockerfile = (ROOT / module / "Dockerfile").read_text()
    assert (
        'COPY ["RailSync.Contracts/RailSync.Contracts.csproj", "RailSync.Contracts/"]'
        in dockerfile
    )
    assert dockerfile.index("RailSync.Contracts.csproj") < dockerfile.index(
        "RUN dotnet restore"
    )
    assert "USER $APP_UID" in dockerfile.split("FROM base AS final", 1)[1]
