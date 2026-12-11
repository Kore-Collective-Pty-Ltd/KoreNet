#!/usr/bin/env python3
"""Stage a slim docker build context for the korenet-api image.

The repository root is several GB, so `az acr build .` uploads far more than
the image needs. This copies only the KoreNet.API project-reference closure,
any files those projects include from outside their own directory, the root
build configuration and the config folders the Dockerfile copies into the
runtime image.

Usage:
    python deploy/korenet-api/stage_acr_context.py [--out DIR]
    az acr build -r korenetsacr -t korenet-api:<tag> -f Dockerfile.korenet-api DIR
"""
from __future__ import annotations

import argparse
import glob
import shutil
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ENTRY_PROJECT = ROOT / "KoreNet.API/KoreNet.API.csproj"
DOCKERFILE = "Dockerfile.korenet-api"
DEFAULT_OUT = ROOT / "deploy/korenet-api/.acr-context"
BUILD_CONFIG = (
    "Directory.Build.props",
    "Directory.Build.targets",
    "Directory.Packages.props",
    "NuGet.config",
    "global.json",
    ".editorconfig",
)
RUNTIME_CONFIG_DIRS = ("config/sentinel", "config/krpt", "config/vaults")
ITEM_ATTRIBUTES = ("Include", "Update")
SKIP_DIRS = {"bin", "obj", "node_modules", ".vs", "TestResults"}
# Mirrors the repository .dockerignore so the slim context matches what a root build would send.
SKIP_SUFFIXES = (".pdf", ".png", ".jpg", ".zip", ".htm")


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _norm(path: str) -> str:
    return path.replace("\\", "/").strip()


def project_closure(entry: Path = ENTRY_PROJECT) -> list[Path]:
    pending = [entry.resolve()]
    seen: set[Path] = set()
    while pending:
        project = pending.pop()
        if project in seen:
            continue
        if not project.is_file():
            raise FileNotFoundError(f"Missing referenced project: {project}")
        project.relative_to(ROOT)
        seen.add(project)
        for element in ET.parse(project).iter():
            if _local(element.tag) == "ProjectReference" and "Include" in element.attrib:
                pending.append((project.parent / _norm(element.attrib["Include"])).resolve())
    return sorted(seen)


def external_items(project: Path) -> set[Path]:
    """Files a project pulls in from outside its own directory (Content, Protobuf, Compile...)."""
    found: set[Path] = set()
    for element in ET.parse(project).iter():
        if _local(element.tag) in ("ProjectReference", "PackageReference", "Import"):
            continue
        for attribute in ITEM_ATTRIBUTES:
            for raw in element.attrib.get(attribute, "").split(";"):
                value = _norm(raw)
                if not value or "$(" in value or "@(" in value or not value.startswith(".."):
                    continue
                pattern = (project.parent / value).as_posix()
                for match in glob.glob(pattern, recursive=True):
                    path = Path(match).resolve()
                    if path.is_file() and ROOT in path.parents and project.parent not in path.parents:
                        found.add(path)
    return found


def _ignore(directory: str, names: list[str]) -> set[str]:
    return {n for n in names if n in SKIP_DIRS or n.lower().endswith(SKIP_SUFFIXES)}


def stage(out: Path) -> dict[str, int]:
    out = out.resolve()
    if out == ROOT or out in ROOT.parents:
        raise ValueError(f"Refusing to stage into {out}")
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)

    projects = project_closure()
    for project in projects:
        rel = project.parent.relative_to(ROOT)
        shutil.copytree(project.parent, out / rel, ignore=_ignore, dirs_exist_ok=True)

    extras: set[Path] = set()
    for project in projects:
        extras |= external_items(project)
    for name in BUILD_CONFIG:
        if (ROOT / name).is_file():
            extras.add(ROOT / name)
    for path in extras:
        target = out / path.relative_to(ROOT)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(path, target)

    for directory in RUNTIME_CONFIG_DIRS:
        source = ROOT / directory
        if not source.is_dir():
            raise FileNotFoundError(f"Runtime config directory missing: {directory}")
        shutil.copytree(source, out / directory, dirs_exist_ok=True)

    shutil.copy2(ROOT / DOCKERFILE, out / DOCKERFILE)
    size = sum(p.stat().st_size for p in out.rglob("*") if p.is_file())
    return {"projects": len(projects), "extra_files": len(extras), "bytes": size}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--out", type=Path, default=DEFAULT_OUT)
    args = parser.parse_args(argv)
    summary = stage(args.out)
    print(f"staged {summary['projects']} projects, {summary['extra_files']} extra files, "
          f"{summary['bytes'] / 1_048_576:.1f} MiB -> {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
