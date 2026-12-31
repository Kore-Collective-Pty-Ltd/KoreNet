import os, re, shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CTX = os.path.join(ROOT, ".wave26-ctx")

roots = [
    "KoreNet.API/KoreNet.API.csproj",
    "PayLocksX.Module/PayLocksX.Module.csproj",
    "OnOffRamp.Module/OnOffRamp.Module.csproj",
    "Stablecoin.Module/Stablecoin.Module.csproj",
    "KoreTunnel.Module/KoreTunnel.Module.csproj",
    "GlobalMesh.Module/GlobalMesh.Module.csproj",
    "Treasury.Module/Treasury.Module.csproj",
    "Common.Fabric/Common.Fabric.csproj",
    "Fabric.Data/Fabric.Data.csproj",
    "OmniView/OmniView.Service/OmniView.Service.csproj",
]

seen = set()
stack = [os.path.join(ROOT, r) for r in roots]
pat = re.compile(r'ProjectReference\s+Include="([^"]+\.csproj)"', re.I)
while stack:
    p = os.path.normpath(stack.pop())
    if p in seen or not os.path.exists(p):
        continue
    seen.add(p)
    try:
        txt = open(p, encoding='utf-8', errors='replace').read()
    except OSError:
        continue
    for m in pat.finditer(txt):
        inc = m.group(1).replace('\\', '/')
        cand = os.path.normpath(os.path.join(os.path.dirname(p), inc))
        if not os.path.exists(cand):
            cand2 = os.path.normpath(os.path.join(ROOT, inc))
            if os.path.exists(cand2):
                cand = cand2
        if os.path.exists(cand):
            stack.append(cand)
        else:
            print("UNRESOLVED", inc, "from", p)

dirs = sorted(set(os.path.dirname(p) for p in seen))
dirs = [os.path.relpath(d, ROOT) for d in dirs]
extra = ["assets", "config", "OmniView/python_helpers", "OmniView/helm", "src"]

count = 0
for d in dirs + extra:
    s = os.path.join(ROOT, d)
    if not os.path.exists(s):
        print("skip missing", d)
        continue
    t = os.path.join(CTX, d)
    os.makedirs(os.path.dirname(t), exist_ok=True)
    if os.path.exists(t):
        shutil.rmtree(t)
    shutil.copytree(s, t, symlinks=True)
    count += 1

for f in ["Directory.Build.props", "Directory.Build.targets",
          "Directory.Packages.props", "NuGet.config", "global.json",
          ".dockerignore",
          "KoreNet.API/Dockerfile", "PayLocksX.Module/Dockerfile",
          "OnOffRamp.Module/Dockerfile", "Stablecoin.Module/Dockerfile",
          "KoreTunnel.Module/Dockerfile", "GlobalMesh.Module/Dockerfile",
          "Treasury.Module/Dockerfile", "Common.Fabric/Dockerfile",
          "Fabric.Data/Dockerfile", "OmniView/Dockerfile.service",
          "OmniView/Dockerfile.job"]:
    s = os.path.join(ROOT, f)
    if os.path.exists(s):
        t = os.path.join(CTX, f)
        os.makedirs(os.path.dirname(t), exist_ok=True)
        shutil.copy2(s, t)

print("copied", count, "dirs ->", CTX)
