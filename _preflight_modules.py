"""Pre-flight .NET modules for the defect class found in GlobalMesh.Module:
a service is injected but never registered, so Production DI fails lazily at
request time and the pod looks healthy while returning 500 to everything.

Reports, per module:
  - constructor-injected framework services with no matching Add* registration
  - fail-closed config guards that will throw unless an env/config key is supplied
"""
import pathlib
import re
import sys

# framework service -> the registration call that provides it.
# AddCommonFabric (Common.Fabric/DependencyInjection.cs) internally calls AddHttpClient,
# so a module that composes it already has IHttpClientFactory.
NEEDS = {
    "IHttpClientFactory": "AddHttpClient|AddCommonFabric",
    "IMemoryCache": "AddMemoryCache|AddCommonFabric",
    "IDistributedCache": "AddDistributedCache|AddStackExchangeRedisCache",
    "IHttpContextAccessor": "AddHttpContextAccessor|AddCommonFabric",
}

root = pathlib.Path(__file__).resolve().parent
modules = sys.argv[1:]

for m in modules:
    d = root / m
    if not d.is_dir():
        print(f"  {m:<32} (missing)")
        continue
    prog = d / "Program.cs"
    prog_text = prog.read_text(encoding="utf-8", errors="replace") if prog.exists() else ""

    injected = set()
    for cs in d.rglob("*.cs"):
        if cs.name == "Program.cs":
            continue
        t = cs.read_text(encoding="utf-8", errors="replace")
        for svc in NEEDS:
            # only count real constructor/field injection, not a using or comment
            if re.search(rf"\b{svc}\s+_?\w+\s*[;,)]", t):
                injected.add(svc)

    missing = [s for s in sorted(injected) if not re.search(NEEDS[s], prog_text)]

    guards = re.findall(r'throw new InvalidOperationException\(\s*"([^"]{0,90})', prog_text)
    cfg = sorted(set(re.findall(r'Configuration\["([^"]+)"\]', prog_text)))
    env = sorted(set(re.findall(r'GetEnvironmentVariable\("([^"]+)"\)', prog_text)))

    flag = "MISSING-DI" if missing else "ok"
    print(f"  {m:<32} {flag}")
    if missing:
        for s in missing:
            print(f"       needs {NEEDS[s].split('|')[0]}()  (for {s})")
    for g in guards:
        print(f"       guard: {g}")
    if cfg:
        print(f"       config keys: {', '.join(cfg[:8])}")
    if env:
        print(f"       env keys   : {', '.join(env[:8])}")
