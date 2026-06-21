#!/usr/bin/env python3
"""Move flat welcome-pack ZIPs into country subfolders under korenet_portal/packs/."""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from korenet_infrastructure.sovereign.pack_country_registry import (  # noqa: E402
    pack_zip_name,
    pack_zip_relpath,
    resolve_country_iso,
)

PACKS_DIR = REPO_ROOT / "korenet_portal" / "packs"
PACKS_META_DIR = REPO_ROOT / "korenet_portal" / "packs_meta"


def _find_pack_file(packs_dir: Path, slug: str) -> Optional[Path]:
    name = pack_zip_name(slug)
    flat = packs_dir / name
    if flat.is_file():
        return flat
    for path in packs_dir.glob(f"*/{name}"):
        if path.is_file():
            return path
    return None


def reorganize(*, dry_run: bool = False) -> int:
    moved = 0
    for meta_dir in sorted(PACKS_META_DIR.iterdir()):
        if not meta_dir.is_dir():
            continue
        slug = meta_dir.name
        cfg_path = meta_dir / "client_config.yaml"
        if not cfg_path.is_file():
            continue
        cfg = cfg_path.read_text(encoding="utf-8")
        iso = resolve_country_iso(slug=slug, cfg_text=cfg)
        src = _find_pack_file(PACKS_DIR, slug)
        if src is None:
            continue
        rel = pack_zip_relpath(slug, iso)
        dest = PACKS_DIR / rel
        if dest.resolve() == src.resolve():
            continue
        print(f"{'[dry-run] ' if dry_run else ''}{src.relative_to(PACKS_DIR)} -> {rel}")
        if not dry_run:
            dest.parent.mkdir(parents=True, exist_ok=True)
            if dest.exists():
                dest.unlink()
            shutil.move(str(src), str(dest))
        moved += 1
    print(f"{'Would move' if dry_run else 'Moved'} {moved} pack(s)")
    return moved


def main() -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Group flat welcome-pack ZIPs by country folder")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    reorganize(dry_run=args.dry_run)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
