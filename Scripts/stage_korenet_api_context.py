"""Stage a minimal az acr build context for KoreNet.API.

The repo root is far too large to upload (az acr build on Windows does not
honor .dockerignore directory exclusions), so this walks the project-reference
closure of KoreNet.API.csproj and copies only those project directories, plus
the root build files the Dockerfile expects.
"""
import os
import re
import shutil
import sys

root = os.path.normpath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
ctx = os.path.join(root, "_kapi-ctx")


def refs_of(csproj):
    try:
        txt = open(csproj, encoding="utf-8", errors="replace").read()
    except FileNotFoundError:
        return []
    return re.findall(r'ProjectReference\s+Include="([^"]+)"', txt)


def main():
    if os.path.exists(ctx):
        shutil.rmtree(ctx)
    os.makedirs(ctx)

    seen = set()

    def walk(proj_path):
        proj_path = os.path.normpath(proj_path)
        if proj_path in seen or not os.path.exists(proj_path):
            return
        seen.add(proj_path)
        for r in refs_of(proj_path):
            rel = r.replace("\\", os.sep).replace("/", os.sep)
            walk(os.path.normpath(os.path.join(os.path.dirname(proj_path), rel)))

    walk(os.path.join(root, "KoreNet.API", "KoreNet.API.csproj"))
    dirs = sorted({os.path.relpath(os.path.dirname(p), root) for p in seen})
    print(f"{len(dirs)} project dirs")

    def copy_tree(rel):
        src = os.path.join(root, rel)
        dst = os.path.join(ctx, rel)
        os.makedirs(dst, exist_ok=True)
        for dirpath, dirnames, filenames in os.walk(src):
            dirnames[:] = [
                x for x in dirnames
                if x not in ("bin", "obj", "node_modules", ".git", ".vs", "out",
                             "publish", "TestResults", ".pytest_cache", "__pycache__")
            ]
            relp = os.path.relpath(dirpath, src)
            target = os.path.join(dst, relp) if relp != "." else dst
            os.makedirs(target, exist_ok=True)
            for f in filenames:
                shutil.copy2(os.path.join(dirpath, f), os.path.join(target, f))

    for d in dirs:
        copy_tree(d)

    for f in ["Directory.Build.props", "Directory.Build.targets", ".dockerignore"]:
        p = os.path.join(root, f)
        if os.path.exists(p):
            shutil.copy2(p, os.path.join(ctx, f))

    # The Dockerfile does `COPY --from=build /src/config /app/config` — the full
    # config tree must be staged or the image starts with missing module config
    # (e.g. sentinel/sentinel.core.yaml absent -> crashloop on deployments that
    # do not mount the configmaps). This also covers linked content such as
    # config/krpt/canonical-trigger-catalog.json.
    if os.path.isdir(os.path.join(root, "config")):
        copy_tree("config")

    os.makedirs(os.path.join(ctx, "assets", "branding"), exist_ok=True)
    src_png = os.path.join(root, "assets", "branding", "korenation_branding_full_transparent.png")
    if os.path.exists(src_png):
        shutil.copy2(src_png, os.path.join(ctx, "assets", "branding",
                                           "korenation_branding_full_transparent.png"))
    else:
        print("WARN branding png missing", file=sys.stderr)

    tm_src = os.path.join(root, "MSTeamsNotification.Module", "TeamsAgentManifests")
    tm_dst = os.path.join(ctx, "MSTeamsNotification.Module", "TeamsAgentManifests")
    if os.path.exists(tm_src) and not os.path.exists(tm_dst):
        shutil.copytree(tm_src, tm_dst)
    print("done")


if __name__ == "__main__":
    main()
