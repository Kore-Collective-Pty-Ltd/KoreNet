import os, re, sys

# Repo root is the parent directory of this script's Scripts/ folder, resolved
# dynamically so the audit works from any checkout location (was previously a
# stale hardcoded absolute path that walked nothing).
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

PATTERNS = [
    re.compile(r"raise NotImplementedError", re.I),
    re.compile(r"throw new NotImplementedException", re.I),
    re.compile(r"//\s*TODO:", re.I),
    re.compile(r"#\s*TODO:", re.I),
    re.compile(r"pass\s*#\s*(stub|placeholder|todo|mock)", re.I),
    re.compile(r"return\s+null;\s*//\s*(TODO|FIXME|stub)", re.I),
    re.compile(r"return\s+default;\s*//\s*(TODO|FIXME)", re.I),
]
SKIP_DIRS = {"node_modules",".git","__pycache__","bin","obj",".venv","_publish","artifacts","_fxbuild_ctx",".tmp","Migrations","Common.Fabric.Tests","KoreNet.API.Tests"}
SKIP_PATH = ["\\dist\\","\\bin\\","\\obj\\","__pycache__",".acr-context",".acr-minctx","AdminPortal\\dist","packages.lock","_pb2","\\welcome-packs\\","Complete_Investec"]
SKIP_EXT = {".json",".pdf",".png",".jpg",".zip",".lock",".pids",".log",".txt",".xml",".yaml",".yml",".md",".csv",".tar",".gz",".map",".woff",".woff2",".ttf",".eot",".ico",".svg"}
SKIP_NAME = ["test_","_test.","spec.","mock_","_mock.",".min.js",".min.css","_pb2_grpc.py","_pb2.py"]

hits = {}
for dirpath, dirs, files in os.walk(ROOT):
    dirs[:] = [d for d in dirs if d not in SKIP_DIRS and not d.startswith(".")]
    for fname in files:
        if any(x in fname.lower() for x in SKIP_NAME): continue
        ext = os.path.splitext(fname)[1].lower()
        if ext in SKIP_EXT or fname.endswith(".tar.gz"): continue
        fpath = os.path.join(dirpath, fname)
        rel = os.path.relpath(fpath, ROOT)
        if any(x in rel for x in SKIP_PATH): continue
        try:
            with open(fpath, encoding="utf-8", errors="ignore") as f:
                for i, line in enumerate(f, 1):
                    for p in PATTERNS:
                        if p.search(line):
                            hits.setdefault(rel, []).append((i, line.strip()[:110]))
                            break
        except: pass

print(f"PRODUCTION FILES: {len(hits)}")
for rel in sorted(hits):
    lines = hits[rel]
    print(f"\n  {rel}  ({len(lines)})")
    for ln, l in lines[:4]:
        print(f"    L{ln}: {l}")

# Non-zero exit when genuine production stubs are found so CI/callers can gate.
sys.exit(1 if hits else 0)
