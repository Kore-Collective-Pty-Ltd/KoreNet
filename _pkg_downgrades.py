"""Report PackageReference version downgrades between a project and the projects it references.

NU1605 fails an ACR restore even when a local incremental build succeeds, because the
local build reuses an already-restored obj/ graph. This walks ProjectReference edges
transitively and reports every package where a referenced project requires a HIGHER
version than the root project pins.

Usage: python _pkg_downgrades.py <root.csproj>
"""

import re
import sys
from pathlib import Path

PKG_RE = re.compile(
    r'PackageReference\s+Include="([^"]+)"\s+Version="([^"]+)"'
)
PROJ_RE = re.compile(r'ProjectReference\s+Include="([^"]+)"')


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig", errors="replace")


def packages(path: Path) -> dict[str, str]:
    return {m.group(1): m.group(2) for m in PKG_RE.finditer(_read(path))}


def project_refs(path: Path) -> list[Path]:
    out = []
    for m in PROJ_RE.finditer(_read(path)):
        rel = m.group(1).replace("\\", "/")
        cand = (path.parent / rel).resolve()
        if cand.exists():
            out.append(cand)
    return out


def version_key(v: str) -> list[int]:
    parts = re.split(r"[.\-+]", v)
    key = []
    for p in parts[:4]:
        key.append(int(p) if p.isdigit() else 0)
    while len(key) < 4:
        key.append(0)
    return key


def walk(root: Path) -> dict[Path, dict[str, str]]:
    seen: dict[Path, dict[str, str]] = {}
    stack = [root]
    while stack:
        cur = stack.pop()
        if cur in seen:
            continue
        seen[cur] = packages(cur)
        stack.extend(project_refs(cur))
    return seen


def apply_fix(root: Path, fixes: dict[str, tuple[str, str, str]]) -> None:
    """Raise only the offending Version attributes, leaving the rest of the file byte-identical.

    The BOM and line endings must be preserved exactly: writing with "utf-8-sig"
    unconditionally would ADD a BOM to files that never had one, turning a two-line
    edit into a whole-file diff.
    """
    raw = root.read_bytes()
    had_bom = raw.startswith(b"\xef\xbb\xbf")
    text = raw.decode("utf-8-sig" if had_bom else "utf-8")
    original = text

    for name, (cur, ver, _src) in fixes.items():
        pattern = re.compile(
            r'(PackageReference\s+Include="%s"\s+Version=")%s(")'
            % (re.escape(name), re.escape(cur))
        )
        text, n = pattern.subn(r"\g<1>%s\g<2>" % ver, text)
        if n != 1:
            print(f"  SKIP {name}: matched {n} times, not rewriting")

    if text == original:
        return
    out = text.encode("utf-8")
    if had_bom:
        out = b"\xef\xbb\xbf" + out
    root.write_bytes(out)


def main() -> int:
    if len(sys.argv) < 2:
        print("usage: python _pkg_downgrades.py <root.csproj> [--fix]", file=sys.stderr)
        return 2

    root = Path(sys.argv[1]).resolve()
    fix = "--fix" in sys.argv[2:]
    if not root.exists():
        print(f"not found: {root}", file=sys.stderr)
        return 2

    graph = walk(root)
    root_pkgs = graph[root]

    findings = []
    for proj, pkgs in graph.items():
        if proj == root:
            continue
        for name, ver in pkgs.items():
            cur = root_pkgs.get(name)
            if not cur:
                continue
            # A floating version (e.g. "8.*") resolves to the newest matching
            # release, so it can never be the lower side of a downgrade.
            if "*" in cur:
                continue
            if version_key(ver) > version_key(cur):
                findings.append((name, cur, ver, proj.parent.name))

    # Keep the highest required version per package.
    best: dict[str, tuple[str, str, str]] = {}
    for name, cur, ver, src in findings:
        prev = best.get(name)
        if prev is None or version_key(ver) > version_key(prev[1]):
            best[name] = (cur, ver, src)

    if not best:
        print("no downgrades")
        return 0

    for name in sorted(best):
        cur, ver, src = best[name]
        print(f"DOWNGRADE {name} {cur} -> {ver} (required by {src})")

    if fix:
        apply_fix(root, best)
        print(f"fixed {len(best)} reference(s) in {root.name}")
        return 0
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
