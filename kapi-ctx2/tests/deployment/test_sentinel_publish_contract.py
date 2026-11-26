import json
import os
import shutil
import subprocess
from pathlib import Path
from xml.etree import ElementTree

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]


@pytest.mark.parametrize("probes_enabled", (False, True))
@pytest.mark.parametrize("component", ("sentinel-persona", "sentinel-worker"))
def test_sentinel_chart_routes_to_runtime_port_and_preserves_opt_in_probes(
    probes_enabled, component
):
    chart = ROOT / "Infrastructure/helm/korenet-umbrella/charts" / component
    overrides = {}
    if probes_enabled:
        overrides = {
            name: {"httpGet": {"path": path, "port": "http"}, "timeoutSeconds": 3}
            for name, path in (
                ("startupProbe", "/health/live"),
                ("readinessProbe", "/health/ready"),
                ("livenessProbe", "/health/live"),
            )
        }
    if component == "sentinel-worker":
        overrides["healthProbesEnabled"] = probes_enabled
    result = subprocess.run(
        [
            "helm",
            "template",
            "sentinel-test",
            str(chart),
            "--namespace",
            "korenet",
            "-f",
            "-",
        ],
        input=yaml.safe_dump(overrides),
        capture_output=True,
        text=True,
        check=True,
        timeout=30,
    )
    resources = [item for item in yaml.safe_load_all(result.stdout) if item]
    deployment = next(item for item in resources if item["kind"] == "Deployment")
    service = next(item for item in resources if item["kind"] == "Service")
    container = deployment["spec"]["template"]["spec"]["containers"][0]
    assert (
        next(port for port in container["ports"] if port["name"] == "http")[
            "containerPort"
        ]
        == 8080
    )
    assert next(port for port in service["spec"]["ports"] if port["name"] == "http")[
        "targetPort"
    ] in ("http", 8080)
    for probe in ("startupProbe", "readinessProbe", "livenessProbe"):
        if probes_enabled:
            defaults = yaml.safe_load((chart / "values.yaml").read_text())[probe]
            assert container[probe] == {**defaults, **overrides[probe]}
        else:
            assert probe not in container


def test_railsync_metadata_generation_is_not_suppressed():
    consumer = ElementTree.parse(ROOT / "Fabric.Data/Fabric.Data.csproj")
    reference = consumer.find(
        ".//ProjectReference[@Include='../RailSync.Contracts/RailSync.Contracts.csproj']"
    )
    assert reference is not None
    assert (
        consumer.find(
            ".//ProjectReference[@Include='../RailSync.Module/RailSync.Module.csproj']"
        )
        is None
    )
    contracts = ElementTree.parse(ROOT / "RailSync.Contracts/RailSync.Contracts.csproj")
    assert contracts.getroot().attrib["Sdk"] == "Microsoft.NET.Sdk"
    assert contracts.findtext(".//OutputType", default="Library") == "Library"
    assert "AdditionalProperties" not in reference.attrib
    standalone = ElementTree.parse(ROOT / "RailSync.Module/RailSync.Module.csproj")
    assert standalone.getroot().attrib["Sdk"] == "Microsoft.NET.Sdk.Web"
    for setting in ("GenerateDependencyFile", "GenerateRuntimeConfigurationFiles"):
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
    target = ledger.find(".//Target[@Name='ExcludeReferencedRailSyncHostMetadata']")
    assert target is not None
    assert target.attrib["BeforeTargets"] == "_HandleFileConflictsForPublish"
    exclusion = target.find("ItemGroup/ResolvedFileToPublish")
    assert exclusion is not None
    assert exclusion.attrib["Remove"] == "@(ResolvedFileToPublish)"
    assert exclusion.attrib["Condition"] == (
        "'%(ResolvedFileToPublish.Filename)%(ResolvedFileToPublish.Extension)' == 'RailSync.Module.deps.json' Or "
        "'%(ResolvedFileToPublish.Filename)%(ResolvedFileToPublish.Extension)' == 'RailSync.Module.runtimeconfig.json'"
    )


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
    result = subprocess.run(
        [
            dotnet,
            "build",
            str(source / "Sentinel.Module/Sentinel.Module.csproj"),
            "-c",
            "Release",
            "--nologo",
            "-tl:off",
            "-v",
            "quiet",
            "-m:2",
            "-nr:false",
        ],
        capture_output=True,
        text=True,
        timeout=300,
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
    publish("Sentinel.LedgerFinality/Sentinel.LedgerFinality.csproj", ledger)
    publish("RailSync.Module/RailSync.Module.csproj", standalone)
    publish("Sentinel.LedgerFinality/Sentinel.LedgerFinality.csproj", ledger)
    for assembly in (
        "Sentinel.LedgerFinality.dll",
        "RailSync.Contracts.dll",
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
    assert any(name.startswith("RailSync.Contracts/") for name in manifest["libraries"])
    assert not (ledger / "RailSync.Module.deps.json").exists()
    assert not (ledger / "RailSync.Module.runtimeconfig.json").exists()
