"""Package completeness and containment tests; no network or deployed service."""

import importlib.util
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

spec = importlib.util.spec_from_file_location(
    "stage_plugin", Path(__file__).with_name("stage_plugin.py")
)
stage = importlib.util.module_from_spec(spec)
spec.loader.exec_module(stage)


class PackageTests(unittest.TestCase):
    def fixture(self, root):
        for name in (
            "plugin.json",
            "mcp.json",
            "README.md",
            "assets/icon.png",
            "assets/logo.png",
            ".app.json",
            "skills/example/SKILL.md",
            "skills/example/references/routes.json",
            "skills/example/agents/openai.yaml",
            "skills/example/scripts/check.py",
            "connections/ACTIVATION.md",
            ".env",
        ):
            path = root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("example")

    def test_nested_resources_and_app_binding_survive_archive(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "plugin"
            self.fixture(root)
            with patch.object(stage, "SRC", root):
                paths = stage.package_files()
                archive = Path(directory) / "package.zip"
                stage.build_zip(archive, paths)
            with zipfile.ZipFile(archive) as bundle:
                names = bundle.namelist()
                for expected in (
                    ".app.json",
                    "skills/example/references/routes.json",
                    "skills/example/agents/openai.yaml",
                    "skills/example/scripts/check.py",
                    "connections/ACTIVATION.md",
                ):
                    self.assertIn(expected, names)
                self.assertNotIn(".env", names)

    def test_symlinked_resource_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "plugin"
            self.fixture(root)
            (root / "skills/example/references/link.json").symlink_to(root / "mcp.json")
            with patch.object(stage, "SRC", root), self.assertRaises(ValueError):
                stage.package_files()

    def test_size_limit_applies_to_nested_resources(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "plugin"
            self.fixture(root)
            with patch.object(stage, "SRC", root), patch.object(stage, "MAX_BYTES", 1):
                with self.assertRaises(ValueError):
                    stage.package_files()


if __name__ == "__main__":
    unittest.main()
