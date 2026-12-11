"""Build the complete portable archive using the canonical bounded packager."""

import argparse
import importlib.util
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def package(archive: Path):
    archive = archive.resolve()
    if archive.is_relative_to(ROOT):
        raise ValueError("Place the archive outside the plugin source directory")
    source = ROOT.parents[2] / "services/mcp-entra-edge/stage_plugin.py"
    spec = importlib.util.spec_from_file_location("_korenet_plugin_stage", source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    paths = module.package_files()
    module.build_zip(archive, paths)
    with zipfile.ZipFile(archive) as bundle:
        if bundle.testzip() is not None:
            raise ValueError("Invalid plugin archive")
        if set(bundle.namelist()) != {
            path.relative_to(ROOT).as_posix() for path in paths
        }:
            raise ValueError("Plugin archive does not match its selected resources")
    print(f"{len(paths)} plugin files, {archive.stat().st_size} bytes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    package(parser.parse_args().archive)
