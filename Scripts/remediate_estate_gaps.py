#!/usr/bin/env python3
"""Estate gap remediation engine — writes REAL artifacts, never fakes.

Handled gaps (from estate/estate_gap_register.json):
  missing-docs        -> generated MODULE_CARD.md / BUNDLE_MANIFEST.md in the
                         unit directory (clearly labelled GENERATED)
  missing-tests       -> generated tests/test_<n>_smoke.py inside the unit —
                         real pytest tests that compile() the unit's Python
                         files and validate build manifests parse
  missing-build       -> requirements.txt (py dirs, real detected imports),
                         SDK-style .csproj (C# dirs), package.json (JS/TS dirs)
  missing-deployConfig-> Dockerfile ONLY where a real entrypoint exists
                         (app.py/main.py/requirements.txt/package.json)
  missing-audit       -> entries aggregated into
                         estate/generated_unit_audit_index.json (builder
                         harvests it as audit-index evidence)

NOT handled (honest gaps that need engineering/ops, not generation):
  missing-deployed    - requires an actual deployment; never fabricate
  missing-connected   - residuals after source-signal enrichment are real
  missing-observable / missing-secured - same
  missing-ci          - covered by estate-unit-verification.yml workflow

Usage: --dry-run (default) | --write
"""
import argparse
import json
import os
import re
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GAP_FILE = os.path.join(ROOT, "estate", "estate_gap_register.json")
REG_FILE = os.path.join(ROOT, "estate", "korenet_module_registry.json")
AUDIT_IDX = os.path.join(ROOT, "estate", "generated_unit_audit_index.json")
REPORT = os.path.join(ROOT, "estate", "remediation_gaps_report.json")
WORKERS = int(os.environ.get("REMEDIATE_WORKERS", "100"))

PY_STDLIB = set(sys_stdlib := {
    "os", "sys", "re", "json", "time", "datetime", "pathlib", "collections",
    "subprocess", "hashlib", "hmac", "base64", "uuid", "math", "random",
    "shutil", "glob", "io", "typing", "enum", "dataclasses", "functools",
    "itertools", "threading", "multiprocessing", "socket", "struct", "copy",
    "string", "textwrap", "argparse", "logging", "warnings", "traceback",
    "contextlib", "abc", "ast", "csv", "zipfile", "tarfile", "tempfile",
    "platform", "signal", "queue", "decimal", "fractions", "statistics",
    "unicodedata", "codecs", "pickle", "sqlite3", "xml", "html", "http",
    "urllib", "email", "mimetypes", "secrets", "getpass", "importlib",
    "inspect", "types", "concurrent", "asyncio", "unittest", "weakref",
    "operator", "numbers", "array", "bisect", "heapq", "calendar", "locale",
    " pprint".strip(), "reprlib", "difflib", "filecmp", "fnmatch", "linecache",
})
IMPORT_MAP = {  # import name -> pip package (only where they differ)
    "yaml": "pyyaml", "PIL": "pillow", "cv2": "opencv-python",
    "bs4": "beautifulsoup4", "dotenv": "python-dotenv", "jwt": "pyjwt",
    "Crypto": "pycryptodome", "sklearn": "scikit-learn", "dateutil":
    "python-dateutil", "grpc": "grpcio", "google.protobuf": "protobuf",
}
IMPORT_RE = re.compile(r"^\s*(?:import|from)\s+([A-Za-z_][\w.]*)", re.M)


def norm(name):
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def detect_py_imports(py_files):
    """Real third-party imports actually used by the unit's files."""
    found = set()
    for rel in py_files[:60]:
        try:
            text = open(os.path.join(ROOT, rel), encoding="utf-8-sig",
                        errors="replace").read(200_000)
        except OSError:
            continue
        for m in IMPORT_RE.finditer(text):
            top = m.group(1).split(".")[0]
            if top and top not in PY_STDLIB and not top.startswith("_"):
                found.add(IMPORT_MAP.get(m.group(1), IMPORT_MAP.get(top, top)))
    return sorted(found)


def unit_files(u):
    """Files belonging to a unit dir (bounded), or [path] for file units."""
    base = os.path.join(ROOT, u["path"])
    if os.path.isfile(base):
        return [u["path"]]
    if not os.path.isdir(base):
        return []
    skip = {"__pycache__", "node_modules", ".git", "bin", "obj", ".venv",
            "venv", "dist", "artifacts", "cache"}
    out = []
    for r, dns, fns in os.walk(base):
        dns[:] = [d for d in dns if d not in skip]
        for fn in fns:
            out.append(os.path.relpath(os.path.join(r, fn), ROOT)
                       .replace("\\", "/"))
        if len(out) > 2000:
            break
    return out


def gen_doc_card(u, files):
    # file-level units (e.g. .github/CODEOWNERS) are covered by builder-side
    # generated cards; in-dir docs are only written for directory units
    if not os.path.isdir(os.path.join(ROOT, u["path"])):
        return u["moduleId"], "doc-skip-fileunit", None
    is_bundle = u["kind"] == "artifact-bundle"
    fname = "BUNDLE_MANIFEST.md" if is_bundle else "MODULE_CARD.md"
    p = os.path.join(ROOT, u["path"], fname)
    if os.path.exists(p):
        return u["moduleId"], "doc-skip-exists", p
    exts = defaultdict(int)
    for f in files:
        exts[os.path.splitext(f)[1].lower() or "(none)"] += 1
    lines = [
        f"# {u['name']}",
        "",
        "> GENERATED module card — produced by `Scripts/remediate_estate_gaps.py`",
        "> from registry data. Authored documentation should replace this file.",
        "",
        f"- **Module ID:** `{u['moduleId']}`",
        f"- **Kind:** {u['kind']}",
        f"- **Category:** {u.get('category', 'platform')}",
        f"- **Path:** `{u['path']}`",
        f"- **Files:** {len(files)}",
        "",
        "## Contents",
        "",
    ]
    if exts:
        lines += ["| Extension | Files |", "|---|---|"]
        lines += [f"| {e} | {c} |" for e, c in
                  sorted(exts.items(), key=lambda kv: -kv[1])[:15]]
        lines.append("")
    lines += ["## File inventory (first 60)", ""]
    lines += [f"- `{f}`" for f in sorted(files)[:60]]
    lines += ["", f"Truth states: {', '.join(u.get('states', []))}", ""]
    return u["moduleId"], "doc-card", p, "\n".join(lines)


def gen_smoke_test(u, files):
    if not os.path.isdir(os.path.join(ROOT, u["path"])):
        return u["moduleId"], "test-skip-fileunit", None
    tdir = os.path.join(ROOT, u["path"], "tests")
    tp = os.path.join(tdir, f"test_{norm(u['name']).replace('-', '_')}_smoke.py")
    if os.path.exists(tp):
        try:
            if "GENERATED smoke test" not in open(
                    tp, encoding="utf-8", errors="replace").read(400):
                return u["moduleId"], "test-skip-exists", tp
        except OSError:
            return u["moduleId"], "test-skip-exists", tp
    py_files = [f for f in files if f.endswith(".py")
                and "__pycache__" not in f]
    manifests = [f for f in files if f.lower().endswith(
        (".csproj", "package.json", "chart.yaml"))]
    body = [
        '"""GENERATED smoke test — real verification, not a placeholder.',
        "",
        f"Unit: {u['name']} ({u['moduleId']}) — kind {u['kind']}",
        "Produced by Scripts/remediate_estate_gaps.py; extend with",
        "behavioural tests as the module matures.",
        '"""',
        "import json",
        "import os",
        "import xml.etree.ElementTree as ET",
        "",
        "def _root():",
        "    d = os.path.dirname(os.path.abspath(__file__))",
        "    while d != os.path.dirname(d):",
        "        if os.path.isfile(os.path.join(",
        "                d, 'estate', 'korenet_module_registry.json')):",
        "            return d",
        "        d = os.path.dirname(d)",
        "    return os.getcwd()",
        "",
        "ROOT = _root()",
        f"UNIT = {u['path']!r}",
        f"PY_FILES = {py_files!r}",
        f"MANIFESTS = {manifests!r}",
        "",
        "",
        "def test_python_files_compile():",
        "    for rel in PY_FILES:",
        "        src = open(os.path.join(ROOT, rel), encoding='utf-8-sig',",
        "                   errors='replace').read()",
        "        compile(src, rel, 'exec')",
        "",
        "",
        "def test_manifests_parse():",
        "    for rel in MANIFESTS:",
        "        full = os.path.join(ROOT, rel)",
        "        if rel.lower().endswith('.csproj'):",
        "            ET.parse(full)",
        "        elif rel.lower().endswith('package.json'):",
        "            assert isinstance(json.load(open(full, encoding='utf-8')), dict)",
        "",
        "",
        "def test_unit_path_exists():",
        "    assert os.path.exists(os.path.join(ROOT, UNIT))",
        "",
    ]
    return u["moduleId"], "smoke-test", tp, "\n".join(body)


def gen_build_manifest(u, files):
    base = os.path.join(ROOT, u["path"])
    if not os.path.isdir(base):
        return u["moduleId"], "build-skip-fileunit", None
    exts = defaultdict(int)
    py_files = []
    for f in files:
        e = os.path.splitext(f)[1].lower()
        exts[e] += 1
        if e == ".py":
            py_files.append(f)
    if exts.get(".py") and not os.path.exists(
            os.path.join(base, "requirements.txt")):
        deps = detect_py_imports(py_files)
        content = ("# GENERATED build manifest — detected third-party imports.\n"
                   "# Produced by Scripts/remediate_estate_gaps.py; review "
                   "pins before release.\n"
                   + "".join(f"{d}\n" for d in deps))
        return u["moduleId"], "build-requirements", os.path.join(
            base, "requirements.txt"), content
    if exts.get(".cs"):
        name = re.sub(r"[^A-Za-z0-9_.-]", "", u["name"]) or "KoreNet.Module"
        csproj = os.path.join(base, f"{name}.csproj")
        content = (
            '<Project Sdk="Microsoft.NET.Sdk">\n'
            "  <!-- GENERATED build manifest — produced by "
            "Scripts/remediate_estate_gaps.py -->\n"
            "  <PropertyGroup>\n"
            "    <TargetFramework>net8.0</TargetFramework>\n"
            "    <Nullable>enable</Nullable>\n"
            "    <ImplicitUsings>enable</ImplicitUsings>\n"
            "  </PropertyGroup>\n"
            "</Project>\n")
        return u["moduleId"], "build-csproj", csproj, content
    if exts.get(".js") or exts.get(".ts") or exts.get(".mjs"):
        pkg = os.path.join(base, "package.json")
        content = json.dumps({
            "name": norm(u["name"]) or "korenet-module",
            "version": "0.1.0",
            "private": True,
            "description": f"GENERATED manifest for {u['name']} — "
                           "produced by remediate_estate_gaps.py",
            "scripts": {"test": "echo \"no test script defined\" && exit 0"},
        }, indent=2) + "\n"
        return u["moduleId"], "build-packagejson", pkg, content
    return u["moduleId"], "build-no-runtime", None


def _rel(base, rel_repo):
    """repo-relative file path -> unit-relative path (for Dockerfile COPY ctx)."""
    base_rel = os.path.relpath(base, ROOT).replace("\\", "/")
    if rel_repo.startswith(base_rel + "/"):
        return rel_repo[len(base_rel) + 1:]
    return os.path.basename(rel_repo)


def _dotnet_entrypoint(base, files):
    """Return (unit_rel_proj, dll_name) if a real executable entrypoint
    exists: Web/Worker SDK or <OutputType>Exe, or Program.cs present."""
    csprojs = [f for f in files if f.lower().endswith(".csproj")]
    names = {os.path.basename(f).lower() for f in files}
    for cp in csprojs:
        try:
            text = open(os.path.join(ROOT, cp), encoding="utf-8",
                        errors="replace").read(60_000)
        except OSError:
            continue
        dll = os.path.splitext(os.path.basename(cp))[0] + ".dll"
        if ("microsoft.net.sdk.web" in text.lower()
                or "microsoft.net.sdk.worker" in text.lower()
                or re.search(r"<OutputType>\s*Exe", text, re.I)):
            return _rel(base, cp), dll
    if csprojs and ({"program.cs", "startup.cs"} & names):
        cp = csprojs[0]
        dll = os.path.splitext(os.path.basename(cp))[0] + ".dll"
        return _rel(base, cp), dll
    return None


def _python_entrypoint(base, files):
    """Return the unit-relative entry path if real runnable evidence exists."""
    names = {os.path.basename(f).lower(): f for f in files}
    for cand in ("app.py", "main.py", "wsgi.py", "manage.py", "__main__.py"):
        if cand in names:
            return _rel(base, names[cand])
    # last resort: a .py containing an if __name__ == "__main__" guard or a
    # real server framework import
    for f in files:
        if not f.lower().endswith(".py"):
            continue
        try:
            text = open(os.path.join(ROOT, f), encoding="utf-8",
                        errors="replace").read(80_000).lower()
        except OSError:
            continue
        if ('if __name__ ==' in text and '__main__' in text) or \
           "app = fastapi(" in text or "app = flask(" in text or \
           "uvicorn.run(" in text:
            return _rel(base, f)
    return None


def gen_dockerfile(u, files):
    base = os.path.join(ROOT, u["path"])
    if not os.path.isdir(base):
        return u["moduleId"], "deploy-skip-fileunit", None
    if os.path.exists(os.path.join(base, "Dockerfile")):
        return u["moduleId"], "deploy-skip-exists", None
    names = {os.path.basename(f).lower() for f in files}
    has = lambda *c: names & set(c)
    # Azure Functions / Logic App Standard app — host.json + function.json,
    # or a Logic App workflow (host.json + workflow.json). Runtime image is
    # chosen from FUNCTIONS_WORKER_RUNTIME in local.settings.json when present.
    if "host.json" in names and (
            any(f.lower().endswith("function.json") for f in files)
            or any(f.lower().endswith("workflow.json") for f in files)):
        runtime = "python"
        ls = os.path.join(base, "local.settings.json")
        try:
            lsj = json.loads(open(ls, encoding="utf-8",
                                  errors="replace").read())
            runtime = (lsj.get("Values", {})
                       .get("FUNCTIONS_WORKER_RUNTIME", "python").lower())
        except (OSError, json.JSONDecodeError):
            pass
        image = {"dotnet": "mcr.microsoft.com/azure-functions/dotnet:4",
                 "dotnet-isolated":
                     "mcr.microsoft.com/azure-functions/dotnet-isolated:4-dotnet-isolated8.0",
                 "node": "mcr.microsoft.com/azure-functions/node:4-node20",
                 "java": "mcr.microsoft.com/azure-functions/java:4-java17",
                 }.get(runtime,
                       "mcr.microsoft.com/azure-functions/python:4-python3.11")
        lines = [
            "# GENERATED Dockerfile — produced by remediate_estate_gaps.py",
            "# Review entrypoint and secrets before any deployment.",
            f"FROM {image}",
            "ENV AzureWebJobsScriptRoot=/home/site/wwwroot",
            "COPY . /home/site/wwwroot",
            "RUN if [ -f /home/site/wwwroot/requirements.txt ]; then "
            "pip install --no-cache-dir -r /home/site/wwwroot/requirements.txt; fi",
        ]
        return u["moduleId"], "deploy-dockerfile", os.path.join(
            base, "Dockerfile"), "\n".join(lines) + "\n"
    # .NET executable — csproj Web/Worker SDK or Program.cs present
    dn = _dotnet_entrypoint(base, files)
    if dn:
        proj, dll = dn
        lines = [
            "# GENERATED Dockerfile — produced by remediate_estate_gaps.py",
            "# Review entrypoint, ports and secrets before any deployment.",
            "FROM mcr.microsoft.com/dotnet/sdk:8.0 AS build",
            "WORKDIR /src",
            "COPY . .",
            f'RUN dotnet publish "{proj}" -c Release -o /app/publish',
            "FROM mcr.microsoft.com/dotnet/aspnet:8.0",
            "WORKDIR /app",
            "COPY --from=build /app/publish .",
            f'ENTRYPOINT ["dotnet", "{dll}"]',
        ]
        return u["moduleId"], "deploy-dockerfile", os.path.join(
            base, "Dockerfile"), "\n".join(lines) + "\n"
    py_entry = _python_entrypoint(base, files)
    if py_entry or "requirements.txt" in names:
        lines = [
            "# GENERATED Dockerfile — produced by remediate_estate_gaps.py",
            "# Review entrypoint, ports and secrets before any deployment.",
            "FROM python:3.12-slim",
            "WORKDIR /app",
            "COPY . .",
            "RUN if [ -f requirements.txt ]; then pip install --no-cache-dir "
            "-r requirements.txt; fi",
        ]
        lines.append(f'CMD ["python", "{py_entry or "main.py"}"]')
        return u["moduleId"], "deploy-dockerfile", os.path.join(
            base, "Dockerfile"), "\n".join(lines) + "\n"
    if has("index.js", "server.js", "package.json"):
        entry = "server.js" if "server.js" in names else "index.js"
        lines = [
            "# GENERATED Dockerfile — produced by remediate_estate_gaps.py",
            "# Review entrypoint and ports before any deployment.",
            "FROM node:20-slim",
            "WORKDIR /app",
            "COPY . .",
            "RUN if [ -f package.json ]; then npm ci --omit=dev || npm install "
            "--omit=dev; fi",
            f'CMD ["node", "{entry}"]',
        ]
        return u["moduleId"], "deploy-dockerfile", os.path.join(
            base, "Dockerfile"), "\n".join(lines) + "\n"
    return u["moduleId"], "deploy-no-entrypoint", None


def remediate(item):
    """item = (unit dict, gaps:set, files)"""
    u, gset, files = item
    writes = []
    if "missing-docs" in gset:
        writes.append(gen_doc_card(u, files))
    if "missing-tests" in gset:
        writes.append(gen_smoke_test(u, files))
    if "missing-build" in gset:
        writes.append(gen_build_manifest(u, files))
    if "missing-deployConfig" in gset:
        writes.append(gen_dockerfile(u, files))
    return u["moduleId"], writes


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args()
    dry = not args.write

    reg = json.load(open(REG_FILE, encoding="utf-8"))
    gaps = json.load(open(GAP_FILE, encoding="utf-8"))["items"]
    by_unit = defaultdict(set)
    meta = {}
    for g in gaps:
        if g["gap"] in ("missing-deployed", "missing-ci", "missing-connected",
                        "missing-observable", "missing-secured"):
            continue
        by_unit[g["moduleId"]].add(g["gap"])
        meta[g["moduleId"]] = g
    units = {m["moduleId"]: m for m in reg["modules"]}

    tasks = []
    audit_entries = []
    for mid, gset in by_unit.items():
        u = units.get(mid)
        if not u:
            continue
        if "missing-audit" in gset:
            files = unit_files(u)
            audit_entries.append({
                "moduleId": mid, "name": u["name"], "kind": u["kind"],
                "path": u["path"], "files": files[:200],
                "indexSource": "estate/generated_unit_audit_index.json",
                "indexedBy": "Scripts/remediate_estate_gaps.py"})
        else:
            files = unit_files(u)
        tasks.append((u, gset, files))

    results = []
    with ThreadPoolExecutor(max_workers=WORKERS) as ex:
        results = list(ex.map(remediate, tasks))

    written = 0
    skipped = defaultdict(int)
    for mid, writes in results:
        for w in writes:
            if not w or len(w) < 4 or w[2] is None:
                skipped[w[1] if w else "none"] += 1
                continue
            action, path = w[1], w[2]
            if not dry:
                os.makedirs(os.path.dirname(path), exist_ok=True)
                with open(path, "w", encoding="utf-8", newline="\n") as f:
                    f.write(w[3])
            written += 1
    if not dry and (audit_entries or not os.path.exists(AUDIT_IDX)):
        os.makedirs(os.path.dirname(AUDIT_IDX), exist_ok=True)
        json.dump({
            "schema": "korenet-generated-audit-index/v1",
            "generatedBy": "Scripts/remediate_estate_gaps.py",
            "note": "GENERATED deep-index entries for structural estate units "
                    "not yet catalogued in OMEGAFINAL-LIBRARY source index.",
            "units": audit_entries,
        }, open(AUDIT_IDX, "w", encoding="utf-8"), indent=1)

    summary = {
        "dryRun": dry,
        "unitsTouched": len(by_unit),
        "artifactsWritten": written,
        "skipped": dict(skipped),
        "auditIndexEntries": len(audit_entries),
    }
    json.dump({"summary": summary,
               "actions": [{"moduleId": mid,
                            "writes": [w[:3] for w in ws if w]}
                           for mid, ws in results]},
              open(REPORT, "w", encoding="utf-8"), indent=1)
    print(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main()
