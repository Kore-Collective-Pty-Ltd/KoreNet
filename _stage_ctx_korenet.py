"""Stage a minimal ACR build context: one project plus its ProjectReference closure.

`az acr build` from the repo root dies silently while tar-packing ~100k files and
never queues a run, so the context has to be cut down to what the Dockerfile
actually needs.
"""

import pathlib
import re
import shutil
import sys
import xml.etree.ElementTree as ET

ROOT = pathlib.Path(r"C:\Code\KoreNetFinal\KoreNet")


def refs(csproj: pathlib.Path):
    try:
        tree = ET.parse(csproj)
    except Exception:
        return []
    out = []
    for node in tree.iter():
        if node.tag.split("}")[-1] != "ProjectReference":
            continue
        inc = node.get("Include")
        if not inc:
            continue
        out.append((csproj.parent / inc.replace("\\", "/")).resolve())
    return out


def closure(start: pathlib.Path):
    seen, stack = set(), [start.resolve()]
    while stack:
        cur = stack.pop()
        if cur in seen or not cur.exists():
            continue
        seen.add(cur)
        stack.extend(refs(cur))
    return seen


def dockerfile_projects(dockerfile: pathlib.Path):
    """Projects the Dockerfile COPYs explicitly.

    These are not always in the ProjectReference closure - a Dockerfile may copy a
    csproj the project does not actually reference, and the COPY still has to
    resolve or the build dies at that step.
    """
    if not dockerfile.exists():
        return []
    out = []
    for line in dockerfile.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.strip().upper().startswith("COPY"):
            continue
        for m in re.finditer(r'["\']([^"\']+\.csproj)["\']', line):
            out.append((ROOT / m.group(1)).resolve())
    return out


def dockerfile_dirs(dockerfile: pathlib.Path):
    """Plain directory COPYs, e.g. `COPY protos/ protos/`.

    Not every dependency is a project. A Dockerfile that copies a shared folder
    still fails at that COPY if the folder is absent from the staged context.
    """
    if not dockerfile.exists():
        return []
    out = []
    for line in dockerfile.read_text(encoding="utf-8", errors="replace").splitlines():
        s = line.strip()
        if not s.upper().startswith("COPY") or ".csproj" in s:
            continue
        parts = s.split()[1:]
        for token in parts[:-1]:
            token = token.strip('"\'')
            if token in (".", "..") or token.startswith("--"):
                continue
            cand = (ROOT / token.rstrip("/")).resolve()
            if cand.is_dir():
                out.append(cand)
    return out


def protobuf_files(csproj: pathlib.Path):
    """`<Protobuf Include="..."/>` items that live outside the project directory.

    Grpc.Tools resolves these at build time, so a proto shared from a sibling
    project (e.g. `../Fabric.Data/Protos/korefabric.proto`) breaks the compile
    with "Could not make proto path relative" unless it is staged too.
    """
    try:
        tree = ET.parse(csproj)
    except Exception:
        return []
    out = []
    for node in tree.iter():
        if node.tag.split("}")[-1] != "Protobuf":
            continue
        inc = node.get("Include")
        if not inc or "*" in inc:
            continue
        cand = (csproj.parent / inc.replace("\\", "/")).resolve()
        if cand.exists() and cand.is_file():
            out.append(cand)
    return out


def main(csproj_rel: str, dest: str, dockerfile_rel: str = "") -> int:
    start = ROOT / csproj_rel
    if not start.exists():
        print(f"  not found: {start}")
        return 1

    projects = closure(start)
    extra_dirs = []
    if dockerfile_rel:
        for extra in dockerfile_projects(ROOT / dockerfile_rel):
            projects |= closure(extra)
        extra_dirs = dockerfile_dirs(ROOT / dockerfile_rel)
    out = pathlib.Path(dest)
    if out.exists():
        shutil.rmtree(out, ignore_errors=True)
    out.mkdir(parents=True)

    copied = files = 0
    for proj in sorted(projects):
        src_dir = proj.parent
        rel = src_dir.relative_to(ROOT)
        dst = out / rel
        shutil.copytree(
            src_dir, dst, dirs_exist_ok=True,
            ignore=shutil.ignore_patterns("bin", "obj", "node_modules", ".git",
                                          "TestResults", "*.user"),
        )
        copied += 1
        files += sum(1 for _ in dst.rglob("*") if _.is_file())

    # solution-level build props the projects import
    for extra in ("Directory.Build.props", "Directory.Build.targets",
                  "Directory.Packages.props", "nuget.config", "NuGet.config",
                  "global.json"):
        p = ROOT / extra
        if p.exists():
            shutil.copy2(p, out / extra)

    for d in extra_dirs:
        rel = d.relative_to(ROOT)
        shutil.copytree(
            d, out / rel, dirs_exist_ok=True,
            ignore=shutil.ignore_patterns("bin", "obj", "node_modules", ".git"),
        )
        files += sum(1 for _ in (out / rel).rglob("*") if _.is_file())
        print(f"  extra dir       : {rel}")

    staged_dirs = {p.parent for p in projects}
    for proj in sorted(projects):
        for proto in protobuf_files(proj):
            if any(proto.is_relative_to(d) for d in staged_dirs):
                continue
            rel = proto.relative_to(ROOT)
            dst = out / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(proto, dst)
            files += 1
            print(f"  extra proto     : {rel}")

    print(f"  projects staged : {copied}")
    print(f"  files staged    : {files}")
    print(f"  context         : {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(*sys.argv[1:4]))
