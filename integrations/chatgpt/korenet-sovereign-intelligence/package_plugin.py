"""Build the portable client archive used by CI and local candidate delivery."""

import argparse
import json
import re
import struct
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
MAX_SIZE = 2 * 1024 * 1024
SCHEMA = "https://agent-plugins.org/schemas/1.0.0/"
BASE_SKILLS = {
    "azure-functions-engineering",
    "enterprise-management",
    "kql-writing",
    "kubernetes-azure-engineering",
    "logic-apps-engineering",
    "node-desk",
    "payroll-operations",
    "production-executor",
    "sentinel-operations",
    "sovereign-bridge",
}


def package(archive: Path):
    manifest = json.loads((ROOT / "plugin.json").read_text(encoding="utf-8"))
    mcp = json.loads((ROOT / "mcp.json").read_text(encoding="utf-8"))
    assert manifest["$schema"] == SCHEMA + "plugin.schema.json"
    assert manifest["name"] == ROOT.name
    assert re.fullmatch(r"\d+\.\d+\.\d+(?:-[\w.-]+)?", manifest["version"])
    interface = manifest["extensions"]["com.openai"]["interface"]
    assert 0 < len(interface["shortDescription"]) <= 30
    assert 1 <= len(interface["defaultPrompt"]) <= 3
    assert interface["capabilities"] == ["Read"]

    assert mcp["$schema"] == SCHEMA + "mcp.schema.json"
    server = mcp["mcpServers"]["korenet-sovereign"]
    assert set(server) == {"type", "url", "extensions"}
    assert server["type"] == "streamable-http"
    assert server["url"] == "https://mcp-sovereign-entra.korenet.cloud/mcp"
    auth = server["extensions"]["com.openai"]["auth"]
    assert auth["type"] == "oauth" and auth["client"]["mode"] == "provided"
    assert set(auth["client"]) == {"mode", "clientId", "tokenEndpointAuthMethod"}
    assert server["url"] + "/user_impersonation" in auth["baseScopes"]

    files = {ROOT / name for name in ("plugin.json", "mcp.json", "README.md")}
    for field in ("composerIcon", "logo"):
        icon = ROOT / interface[field]
        assert icon.resolve().parent == ROOT / "assets" and icon.suffix == ".png"
        png = icon.read_bytes()
        assert png[:8] == b"\x89PNG\r\n\x1a\n" and png[12:16] == b"IHDR"
        width, height = struct.unpack(">II", png[16:24])
        assert 48 <= width == height <= 4096
        files.add(icon)

    skills = sorted(ROOT.glob("skills/*/SKILL.md"))
    assert BASE_SKILLS | {"settlement-evidence"} <= {
        skill.parent.name for skill in skills
    }
    for skill in skills:
        text = skill.read_text(encoding="utf-8")
        assert re.match(
            rf"---\nname: {re.escape(skill.parent.name)}\ndescription: \S[^\n]*\n", text
        )
        files.add(skill)

    paths = sorted(files)
    for path in paths:
        assert path.is_file() and not path.is_symlink()
        assert (
            path.resolve().is_relative_to(ROOT) and path.stat().st_size <= 1024 * 1024
        )
    assert sum(path.stat().st_size for path in paths) < MAX_SIZE
    assert not archive.resolve().is_relative_to(ROOT)
    archive.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as bundle:
        for path in paths:
            entry = zipfile.ZipInfo(path.relative_to(ROOT).as_posix())
            bundle.writestr(
                entry,
                path.read_bytes(),
                compress_type=zipfile.ZIP_DEFLATED,
                compresslevel=9,
            )
    assert archive.stat().st_size < MAX_SIZE
    with zipfile.ZipFile(archive) as bundle:
        assert bundle.testzip() is None
        assert set(bundle.namelist()) == {
            path.relative_to(ROOT).as_posix() for path in paths
        }
        print(f"{len(paths)} plugin files, {archive.stat().st_size} bytes")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    package(parser.parse_args().archive)
