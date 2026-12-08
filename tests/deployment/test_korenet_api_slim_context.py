import importlib.util
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC = importlib.util.spec_from_file_location(
    "stage_acr_context", ROOT / "deploy/korenet-api/stage_acr_context.py"
)
stage = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(stage)


def test_closure_contains_every_transitive_project_reference():
    closure = set(stage.project_closure())
    assert stage.ENTRY_PROJECT.resolve() in closure
    for project in closure:
        for element in ET.parse(project).iter():
            if element.tag.rsplit("}", 1)[-1] == "ProjectReference":
                ref = (project.parent / element.attrib["Include"].replace("\\", "/")).resolve()
                assert ref in closure, f"{project.name} -> {ref} missing from closure"


def test_staged_context_is_complete_and_slim(tmp_path):
    out = tmp_path / "ctx"
    summary = stage.stage(out)
    assert (out / stage.DOCKERFILE).is_file()
    for name in stage.BUILD_CONFIG:
        if (ROOT / name).is_file():
            assert (out / name).read_bytes() == (ROOT / name).read_bytes()
    for project in stage.project_closure():
        relative = project.relative_to(ROOT)
        assert (out / relative).read_bytes() == project.read_bytes()
    for directory in stage.RUNTIME_CONFIG_DIRS:
        assert (out / directory).is_dir()
    assert (out / "config/krpt/canonical-trigger-catalog.json").is_file()
    assert (out / "MSTeamsNotification.Module/fleet-registry.json").is_file()
    assert not list(out.rglob("bin")) and not list(out.rglob("obj"))
    assert summary["bytes"] < 300 * 1024 * 1024


def test_refuses_to_stage_over_repository_root():
    import pytest

    with pytest.raises(ValueError):
        stage.stage(ROOT)
