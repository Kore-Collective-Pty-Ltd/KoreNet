"""HardKore diagnostic audit of Teams/M365 Copilot agent manifests.

Read-only: checks every TeamsAgentManifests/<agent> dir against the
Graph/M365 health criteria. Never prints secrets.
"""
import json
import os
import re
import sys

ROOT = r"C:\Code\KoreNetFinal\KoreNet"
MANIFEST_ROOT = os.path.join(ROOT, "MSTeamsNotification.Module", "TeamsAgentManifests")
REGISTRY_YAML = os.path.join(ROOT, "infra", "agent-registry", "agents.yaml")

REQUIRED_FILES = [
    "manifest.json",
    "declarative-agent-manifest.json",
    "korenet-tools-plugin.json",
    "korenet-tools-openapi.json",
    "color.png",
    "outline.png",
    "README.md",
]

# Allowed top-level keys for Teams app manifest schema v1.19
TEAMS_MANIFEST_ALLOWED = {
    "$schema", "manifestVersion", "version", "id", "developer", "name",
    "description", "icons", "accentColor", "bots", "composeExtensions",
    "configurableTabs", "staticTabs", "permissions", "validDomains",
    "webApplicationInfo", "graphConnector", "showLoadingIndicator",
    "isFullScreen", "activities", "defaultBlockUntilAdminAction",
    "defaultInstallScope", "defaultGroupCapability", "configurableProperties",
    "supportedChannelTypes", "devicePermissions", "subscriptionOffer",
    "meetingExtensionDefinition", "localizationInfo", "copilotAgents",
    "authorization", "supportsChannelFeatures", "hostedBots",
    "channelTabs", "intuneInfo", "backgroundColor",
}
# Declarative agent schema v1.6 allowed keys
DA_ALLOWED = {
    "$schema", "version", "id", "name", "description", "instructions",
    "conversation_starters", "capabilities", "actions", "starter_prompts",
    "localization_info", "disclaimer",
}
# Plugin schema v2.2 allowed top-level keys
PLUGIN_ALLOWED = {
    "schema_version", "name_for_model", "name_for_human", "description_for_model",
    "description_for_human", "namespace", "functions", "capabilities",
    "auth", "api", "contact_email", "legal_info_url", "privacy_url",
    "logo_url", "runtimes", "confirmation_required",
}

RAI_BANNED = re.compile(
    r"\b(osint|forensics?|jailbreak|exploit|offensive|threat intelligence)\b",
    re.IGNORECASE,
)


def load_json(path):
    try:
        with open(path, "r", encoding="utf-8-sig") as fh:
            return json.load(fh), None
    except Exception as exc:  # noqa: BLE001
        return None, f"{type(exc).__name__}: {exc}"


def registry_botids():
    """Cheap YAML scrape: slug -> botId."""
    slugs = {}
    cur = None
    with open(REGISTRY_YAML, "r", encoding="utf-8") as fh:
        for line in fh:
            m = re.match(r"^- slug:\s*(\S+)", line)
            if m:
                cur = m.group(1)
                slugs[cur] = {}
                continue
            if cur:
                b = re.match(r"^\s+botId:\s*(\S+)", line)
                if b:
                    slugs[cur]["botId"] = b.group(1)
                a = re.match(r"^\s+azureClientIdRef:\s*(\S+)", line)
                if a:
                    slugs[cur]["azureClientIdRef"] = a.group(1)
    return slugs


def rai_hits(text):
    return sorted(set(m.group(0).lower() for m in RAI_BANNED.finditer(text or "")))


def audit_agent(folder):
    d = os.path.join(MANIFEST_ROOT, folder)
    issues = []
    warnings = []

    # --- files ---
    for name in REQUIRED_FILES:
        if not os.path.exists(os.path.join(d, name)):
            issues.append(f"missing file: {name}")

    manifest, err = load_json(os.path.join(d, "manifest.json"))
    if err:
        issues.append(f"manifest.json parse error: {err}")
        manifest = {}
    da, err = load_json(os.path.join(d, "declarative-agent-manifest.json"))
    if err:
        issues.append(f"declarative-agent-manifest.json parse error: {err}")
        da = {}
    plugin, err = load_json(os.path.join(d, "korenet-tools-plugin.json"))
    if err:
        issues.append(f"korenet-tools-plugin.json parse error: {err}")
        plugin = {}
    openapi, err = load_json(os.path.join(d, "korenet-tools-openapi.json"))
    if err:
        issues.append(f"korenet-tools-openapi.json parse error: {err}")
        openapi = {}

    # --- versions ---
    mv = manifest.get("manifestVersion")
    if mv and mv != "1.19":
        issues.append(f"manifestVersion={mv} (expected 1.19)")
    dav = da.get("version")
    if dav and dav != "v1.6":
        issues.append(f"declarative agent version={dav} (expected v1.6)")
    pv = plugin.get("schema_version")
    if pv and pv != "v2.2":
        issues.append(f"plugin schema_version={pv} (expected v2.2)")

    # --- bots / copilotAgents ---
    bots = manifest.get("bots") or []
    da_ref = (manifest.get("copilotAgents") or {}).get("declarativeAgents") or []
    if not bots:
        issues.append("manifest.json: bots array empty/missing")
    if not da_ref:
        issues.append("manifest.json: copilotAgents.declarativeAgents empty/missing")

    # declarativeAgents file ref should exist
    for ref in da_ref:
        f = ref.get("file")
        if f and not os.path.exists(os.path.join(d, f)):
            issues.append(f"copilotAgents.declarativeAgents file not found: {f}")

    # --- non-schema custom fields ---
    for k in manifest:
        if k not in TEAMS_MANIFEST_ALLOWED:
            issues.append(f"manifest.json non-schema field: {k}")
    for k in da:
        if k not in DA_ALLOWED:
            issues.append(f"declarative-agent-manifest.json non-schema field: {k}")
    for k in plugin:
        if k not in PLUGIN_ALLOWED:
            warnings.append(f"korenet-tools-plugin.json extra field: {k}")

    # --- RAI-banned terms ---
    desc = ""
    if isinstance(manifest.get("description"), dict):
        desc += " ".join(str(v) for v in manifest["description"].values())
    desc += " " + str(da.get("description") or "")
    hits = rai_hits(desc)
    if hits:
        issues.append(f"RAI-banned terms in description: {hits}")
    hits = rai_hits(str(da.get("instructions") or ""))
    if hits:
        issues.append(f"RAI-banned terms in instructions: {hits}")
    starters = da.get("conversation_starters") or da.get("starter_prompts") or []
    for s in starters:
        hits = rai_hits(json.dumps(s))
        if hits:
            issues.append(f"RAI-banned terms in conversation starter: {hits}")
            break

    # --- plugin functions vs openapi operationIds ---
    funcs = plugin.get("functions") or []
    func_names = []
    for fn in funcs:
        # plugin functions may name operations via 'name' matching operationId
        func_names.append(fn.get("name") or "")
    openapi_ops = set()
    for path, ops in (openapi.get("paths") or {}).items():
        if isinstance(ops, dict):
            for method, spec in ops.items():
                if isinstance(spec, dict) and spec.get("operationId"):
                    openapi_ops.add(spec["operationId"])
    missing_ops = [f for f in func_names if f and f not in openapi_ops]
    if missing_ops:
        issues.append(f"plugin function names not in OpenAPI operationIds: {missing_ops}")

    # runtime auth / api checks
    runtimes = plugin.get("runtimes") or []
    for rt in runtimes:
        if rt.get("type") == "OpenApi":
            spec_url = (rt.get("spec") or {}).get("url")
            if spec_url and "localhost" in spec_url:
                warnings.append(f"plugin runtime spec url localhost: {spec_url}")
            auth = rt.get("auth") or {}
            if auth.get("type") == "OAuthPluginVault":
                if not auth.get("reference_id"):
                    warnings.append("OAuthPluginVault auth missing reference_id")
    api = plugin.get("api") or {}
    if api.get("type") == "openapi":
        f = api.get("file")
        if f and not os.path.exists(os.path.join(d, f)):
            issues.append(f"plugin api.file not found: {f}")

    # --- Entra provisioning consistency ---
    botid_manifest = (bots[0] if bots else {}).get("botId")
    wa = manifest.get("webApplicationInfo") or {}
    return {
        "folder": folder,
        "issues": issues,
        "warnings": warnings,
        "manifestBotId": botid_manifest,
        "manifestId": manifest.get("id"),
        "webAppInfoId": wa.get("id"),
        "manifestVersion": mv,
        "daVersion": dav,
        "pluginVersion": pv,
        "funcCount": len(func_names),
        "openApiOpCount": len(openapi_ops),
    }


def main():
    reg = registry_botids()
    folders = sorted(
        f for f in os.listdir(MANIFEST_ROOT)
        if os.path.isdir(os.path.join(MANIFEST_ROOT, f))
        and f not in ("production_zips", "_sigil_masters")
    )
    print(f"Auditing {len(folders)} manifest dirs\n")
    bad = {}
    version_drift = []
    entra_mismatch = []
    for folder in folders:
        r = audit_agent(folder)
        reginfo = reg.get(folder)
        if reginfo:
            reg_bot = reginfo.get("botId")
            if reg_bot and r["manifestBotId"] and reg_bot != r["manifestBotId"]:
                entra_mismatch.append(
                    (folder, "botId", reg_bot, r["manifestBotId"]))
            if r["manifestId"] and r["manifestBotId"] and r["manifestId"] != r["manifestBotId"]:
                warnings = None
        else:
            r["issues"].append("NOT in agents.yaml registry")
        if r["issues"] or r["warnings"]:
            bad[folder] = r
    for folder, r in bad.items():
        print(f"== {folder} ==")
        for i in r["issues"]:
            print(f"   ISSUE: {i}")
        for w in r["warnings"]:
            print(f"   WARN : {w}")
    print("\n=== ENTRA CONSISTENCY ===")
    for e in entra_mismatch:
        print(f"  {e[0]}: {e[1]} registry={e[2]} manifest={e[3]}")
    if not entra_mismatch:
        print("  all botIds consistent")
    print(f"\nTOTAL dirs: {len(folders)} | with issues/warnings: {len(bad)}")
    clean = [f for f in folders if f not in bad]
    print(f"clean: {len(clean)}")


if __name__ == "__main__":
    main()
