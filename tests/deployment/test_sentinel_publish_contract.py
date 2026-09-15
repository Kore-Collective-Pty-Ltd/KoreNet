import json
import os
import shutil
import subprocess
from pathlib import Path
from xml.etree import ElementTree

import pytest

ROOT = Path(__file__).resolve().parents[2]


def test_railsync_metadata_settings_are_reference_scoped():
    consumer = ElementTree.parse(ROOT / "Fabric.Data/Fabric.Data.csproj")
    reference = consumer.find(
        ".//ProjectReference[@Include='../RailSync.Module/RailSync.Module.csproj']"
    )
    assert reference is not None
    settings = dict(
        entry.split("=", 1)
        for entry in reference.attrib["AdditionalProperties"].split(";")
    )
    assert settings == {
        "GenerateDependencyFile": "false",
        "GenerateRuntimeConfigurationFiles": "false",
    }
    standalone = ElementTree.parse(ROOT / "RailSync.Module/RailSync.Module.csproj")
    for setting in settings:
        assert standalone.find(f".//PropertyGroup/{setting}") is None
        assert consumer.find(f".//PropertyGroup/{setting}") is None
    assert reference.find("Private") is None


@pytest.mark.parametrize(
    "package", ("Microsoft.AspNetCore.OpenApi", "Swashbuckle.AspNetCore")
)
def test_persona_versions_match_validator_dependency(package):
    persona = ElementTree.parse(
        ROOT / "Sentinel.Persona.Module/Sentinel.Persona.Module.csproj"
    )
    validator = ElementTree.parse(
        ROOT / "KoreChain.Validators/KoreChain.Validators.csproj"
    )
    query = f".//PackageReference[@Include='{package}']"
    actual = persona.find(query)
    required = validator.find(query)
    assert actual is not None and required is not None
    assert actual.attrib["Version"] == required.attrib["Version"]


def test_ledger_keeps_publish_collision_detection_enabled():
    ledger = ElementTree.parse(
        ROOT / "Sentinel.LedgerFinality/Sentinel.LedgerFinality.csproj"
    )
    assert ledger.find(".//ErrorOnDuplicatePublishOutputFiles") is None


@pytest.mark.skipif(
    not os.environ.get("SENTINEL_PUBLISH_SOURCE"),
    reason="Set SENTINEL_PUBLISH_SOURCE to an isolated candidate source tree",
)
def test_linux_publish_and_standalone_metadata(tmp_path):
    source = Path(os.environ["SENTINEL_PUBLISH_SOURCE"]).resolve()
    assert not (source / ".git").exists(), "Use a source archive, not a Git checkout"
    dotnet = os.environ.get("DOTNET_EXE") or shutil.which("dotnet")
    assert dotnet, "The .NET SDK is required for publish verification"

    def publish(project, destination):
        result = subprocess.run(
            [
                dotnet,
                "publish",
                str(source / project),
                "-c",
                "Release",
                "-r",
                "linux-x64",
                "--self-contained",
                "false",
                "--nologo",
                "-tl:off",
                "-v",
                "quiet",
                "-m:2",
                "-nr:false",
                "-p:UseAppHost=false",
                "-p:ErrorOnDuplicatePublishOutputFiles=true",
                "-o",
                str(destination),
            ],
            capture_output=True,
            text=True,
            timeout=300,
            check=False,
        )
        assert result.returncode == 0, result.stdout + result.stderr

    ledger = tmp_path / "ledger"
    standalone = tmp_path / "standalone"
    publish("Sentinel.LedgerFinality/Sentinel.LedgerFinality.csproj", ledger)
    publish("RailSync.Module/RailSync.Module.csproj", standalone)
    publish("Sentinel.LedgerFinality/Sentinel.LedgerFinality.csproj", ledger)
    for assembly in (
        "Sentinel.LedgerFinality.dll",
        "RailSync.Module.dll",
        "libQuestPdfSkia.so",
    ):
        assert (ledger / assembly).is_file()
    for directory, name in (
        (ledger, "Sentinel.LedgerFinality"),
        (standalone, "RailSync.Module"),
    ):
        manifest = json.loads(
            (directory / f"{name}.deps.json").read_text(encoding="utf-8")
        )
        assert manifest["runtimeTarget"]["name"].endswith("/linux-x64")
        assert (directory / f"{name}.runtimeconfig.json").is_file()
    manifest = json.loads(
        (ledger / "Sentinel.LedgerFinality.deps.json").read_text(encoding="utf-8")
    )
    assert any(name.startswith("RailSync.Module/") for name in manifest["libraries"])
