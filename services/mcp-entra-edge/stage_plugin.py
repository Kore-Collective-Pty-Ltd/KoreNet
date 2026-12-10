"""Build a bounded, allowlisted plugin package for the edge and CI."""

import argparse
import hashlib
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SRC = ROOT / "integrations" / "chatgpt" / "korenet-sovereign-intelligence"
DEST = Path(__file__).resolve().parent / "plugin"
MAX_BYTES = 10 * 1024 * 1024


def package_files():
    paths = [SRC / name for name in ("plugin.json", "mcp.json", "README.md")]
    paths += [SRC / "assets" / name for name in ("icon.png", "logo.png")]
    # Keep the root-declared private App binding and all contained skill resources.
    # Old SKILL.md-only packaging silently dropped routing, schemas and templates.
    optional = (".app.json", ".mcp.json", ".codex-plugin/plugin.json")
    paths += [SRC / name for name in optional if (SRC / name).is_file()]
    allowed_suffixes = {".md", ".json", ".yaml", ".yml", ".py", ".txt"}
    paths += sorted(
        path
        for path in (SRC / "skills").rglob("*")
        if path.is_file()
        and path.suffix in allowed_suffixes
        and "__pycache__" not in path.parts
    )
    paths += sorted(
        path
        for path in (SRC / "connections").glob("*")
        if path.is_file() and path.suffix in {".md", ".json"}
    )
    if not any(p.parent.parent.name == "skills" for p in paths):
        raise ValueError("Missing skills")
    for path in paths:
        if not path.is_file() or path.is_symlink():
            raise ValueError(f"Invalid package input: {path.name}")
        if any(parent.is_symlink() for parent in path.parents if parent != ROOT):
            raise ValueError("Symlinked package input")
    if sum(p.stat().st_size for p in paths) > MAX_BYTES:
        raise ValueError("Plugin exceeds 10 MiB uncompressed budget")
    return paths


def build_zip(target, paths):
    target.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for path in paths:
            archive.write(path, path.relative_to(SRC).as_posix())
    if target.stat().st_size > MAX_BYTES:
        raise ValueError("Plugin exceeds 10 MiB archive budget")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--artifact-dir", type=Path)
    args = parser.parse_args()
    paths = package_files()
    if args.artifact_dir:
        target = args.artifact_dir / "korenet-sovereign-intelligence-v2.zip"
        build_zip(target, paths)
        digest = hashlib.sha256(target.read_bytes()).hexdigest()
        (target.parent / "SHA256SUMS").write_text(
            f"{digest}  {target.name}\n", encoding="utf-8"
        )
    else:
        shutil.rmtree(DEST, ignore_errors=True)
        for path in paths:
            target = DEST / path.relative_to(SRC)
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
        build_zip(DEST / "korenet-sovereign-intelligence.zip", paths)


if __name__ == "__main__":
    main()
