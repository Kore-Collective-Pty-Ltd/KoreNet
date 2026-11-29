import importlib.util
import json
import sys
import tarfile
from pathlib import Path

import pytest

MODULE_PATH = (
    Path(__file__).parents[2] / "Scripts" / "rb_sa_bank_edge_images_build_001.py"
)
SPEC = importlib.util.spec_from_file_location("sa_bank_edge_images_build", MODULE_PATH)
RUNBOOK = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
sys.modules[SPEC.name] = RUNBOOK
SPEC.loader.exec_module(RUNBOOK)


def test_accepts_only_release_commit_build_version():
    assert RUNBOOK.validate_parameters(
        {"buildVersion": "7.7.8-abcdef123456", "execute": False}
    ) == ("7.7.8-abcdef123456", False)


def test_builder_targets_live_governed_registry_resource_group():
    assert RUNBOOK.REGISTRY_NAME == "korenetsacr"
    assert RUNBOOK.REGISTRY_RESOURCE_GROUP == "KoreNet"
    assert "/resourceGroups/KoreNet/" in RUNBOOK._registry_url(
        "5ebb02ce-71f3-409b-91d3-e33bd7352b03",
        "listBuildSourceUploadUrl",
    )


@pytest.mark.parametrize(
    "value",
    ["latest", "7.7.8-main", "7.7.8-ABCDEF123456", "7.7.7-abcdef123456"],
)
def test_rejects_mutable_or_wrong_release_build_version(value):
    with pytest.raises(RUNBOOK.ValidationError, match="buildVersion"):
        RUNBOOK.validate_parameters({"buildVersion": value})


def test_build_request_is_push_enabled_and_contains_no_credentials(tmp_path):
    spec = RUNBOOK.BuildSpec("gateway", "korenet-edge-gateway", "Dockerfile", tmp_path)

    request = RUNBOOK.build_request(spec, "7.7.8-abcdef123456", "source/relative.tgz")

    assert request == {
        "type": "DockerBuildRequest",
        "imageNames": ["korenet-edge-gateway:7.7.8-abcdef123456"],
        "isPushEnabled": True,
        "noCache": False,
        "dockerFilePath": "Dockerfile",
        "sourceLocation": "source/relative.tgz",
        "timeout": 3600,
        "platform": {"os": "Linux", "architecture": "amd64"},
    }
    assert "credential" not in json.dumps(request).lower()


def test_prepare_contexts_excludes_build_outputs_and_unrelated_files(tmp_path):
    repo = tmp_path / "repo"
    edge = repo / "EdgeNode.Service"
    bank = repo / "Tools/mcp-bank-server"
    gateway = repo / "Infrastructure/edge-nodes/gateway"
    (edge / "bin").mkdir(parents=True)
    (edge / "Services").mkdir()
    (edge / "Dockerfile").write_text("FROM scratch", encoding="utf-8")
    (edge / "EdgeNode.Service.csproj").write_text("<Project />", encoding="utf-8")
    (edge / "Services/service.cs").write_text("source", encoding="utf-8")
    (edge / "bin/output.dll").write_bytes(b"compiled")
    # EdgeNode.Service's project closure (see _copy_edge_context) must exist
    for closure_project in (
        "Common.Fabric",
        "KoreNet.Common",
        "Fabric.Data",
        "RailSync.Contracts",
        "KoreNet.Sentinel.Contracts",
    ):
        proj = repo / closure_project
        proj.mkdir()
        (proj / f"{closure_project}.csproj").write_text("<Project />", encoding="utf-8")
    (bank / "src").mkdir(parents=True)
    (bank / "node_modules").mkdir()
    for name in ("Dockerfile", "package.json", "package-lock.json", "tsconfig.json"):
        (bank / name).write_text("{}", encoding="utf-8")
    (bank / "src/index.ts").write_text("source", encoding="utf-8")
    (bank / "node_modules/dependency.js").write_text("compiled", encoding="utf-8")
    gateway.mkdir(parents=True)
    (gateway / "Dockerfile").write_text("FROM scratch", encoding="utf-8")
    unrelated = repo / "secret.env"
    unrelated.write_text("must-not-enter-context", encoding="utf-8")

    specs = RUNBOOK.prepare_build_contexts(repo, tmp_path / "contexts")

    assert [spec.name for spec in specs] == ["edge", "bank", "gateway"]
    assert not (specs[0].context / "EdgeNode.Service/bin").exists()
    assert not (specs[1].context / "node_modules").exists()
    assert all(not (spec.context / unrelated.name).exists() for spec in specs)


def test_archive_is_deterministic_and_contains_only_context(tmp_path):
    context = tmp_path / "context"
    nested = context / "nested"
    nested.mkdir(parents=True)
    (context / "Dockerfile").write_text("FROM scratch\n", encoding="utf-8")
    (nested / "source.txt").write_text("source\n", encoding="utf-8")
    first = tmp_path / "first.tar.gz"
    second = tmp_path / "second.tar.gz"

    first_hash = RUNBOOK.create_deterministic_archive(context, first)
    second_hash = RUNBOOK.create_deterministic_archive(context, second)

    assert first_hash == second_hash
    with tarfile.open(first, "r:gz") as bundle:
        assert bundle.getnames() == ["Dockerfile", "nested", "nested/source.txt"]


def test_upload_rejects_non_azure_or_traversal_source_locations(monkeypatch, tmp_path):
    archive = tmp_path / "source.tar.gz"
    archive.write_bytes(b"archive")

    monkeypatch.setattr(
        RUNBOOK,
        "_request_json",
        lambda *_args, **_kwargs: (
            200,
            {},
            {
                "uploadUrl": "https://attacker.example/upload?sas=secret",
                "relativePath": "../source.tar.gz",
            },
        ),
    )

    with pytest.raises(RuntimeError, match="upload URL"):
        RUNBOOK.upload_source("token", "5ebb02ce-71f3-409b-91d3-e33bd7352b03", archive)
