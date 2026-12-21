"""Make stub-factory Dockerfiles fail-closed.

Two defects are fixed, both of which let a build "succeed" while publishing an EMPTY image:
  1. `dotnet restore|build|publish ... || true` — the trailing `|| true` swallows a real
     failure. The fallback chain (`restore A || restore B`) is preserved; only the final
     `|| true` escape hatch is removed.
  2. No verification that the ENTRYPOINT assembly actually exists in the publish output,
     so a hollow /app/publish still produces a runnable-looking image.

Run:  python _fix_stub_dockerfiles.py [--apply]
Without --apply it reports what would change and exits non-zero if anything would change.
"""
import argparse
import pathlib
import re
import subprocess
import sys

TRAILING_OR_TRUE = re.compile(r"^(?P<body>\s*RUN\s+.*?dotnet\s+(?:restore|build|publish)\b.*?)\s*\|\|\s*true\s*$")
ENTRYPOINT_DLL = re.compile(r'^\s*ENTRYPOINT\s*\[\s*"dotnet"\s*,\s*"(?P<dll>[^"]+\.dll)"\s*\]')
GUARD_MARKER = "# fail-closed: refuse to ship an image whose entrypoint assembly was never built"


def find_dockerfiles(root: pathlib.Path):
    out = subprocess.run(
        ["git", "grep", "-l", "-E", r"dotnet (restore|build|publish).*\|\| true", "--", "*Dockerfile*"],
        cwd=root, capture_output=True, text=True,
    )
    return [root / line.strip() for line in out.stdout.splitlines() if line.strip()]


def transform(text: str):
    lines = text.splitlines()
    changes = []

    dll = None
    for line in lines:
        m = ENTRYPOINT_DLL.match(line)
        if m:
            dll = m.group("dll")
            break

    new_lines = []
    last_publish_idx = -1
    for line in lines:
        m = TRAILING_OR_TRUE.match(line)
        if m:
            new_lines.append(m.group("body").rstrip())
            changes.append("unmasked: " + line.strip()[:90])
        else:
            new_lines.append(line)
        if re.search(r"dotnet\s+publish\b", new_lines[-1]):
            last_publish_idx = len(new_lines) - 1

    if dll and GUARD_MARKER not in text and last_publish_idx >= 0:
        guard = [
            "",
            GUARD_MARKER,
            f'RUN test -f "/app/publish/{dll}" || (echo "BUILD FAILED: /app/publish/{dll} '
            f'missing - refusing to publish a hollow image" >&2; exit 1)',
        ]
        new_lines[last_publish_idx + 1:last_publish_idx + 1] = guard
        changes.append(f"guard added for {dll}")

    return "\n".join(new_lines) + "\n", changes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--apply", action="store_true")
    args = ap.parse_args()

    root = pathlib.Path(__file__).resolve().parent
    files = find_dockerfiles(root)
    print(f"scanning {len(files)} Dockerfile(s) with masked build steps\n")

    changed = 0
    for f in files:
        original = f.read_text(encoding="utf-8")
        updated, changes = transform(original)
        if updated == original:
            continue
        changed += 1
        rel = f.relative_to(root).as_posix()
        print(f"--- {rel}")
        for c in changes:
            print(f"      {c}")
        if args.apply:
            f.write_text(updated, encoding="utf-8", newline="\n")

    print(f"\n{'APPLIED' if args.apply else 'WOULD CHANGE'}: {changed} file(s)")
    return 0 if (args.apply or changed == 0) else 1


if __name__ == "__main__":
    sys.exit(main())
