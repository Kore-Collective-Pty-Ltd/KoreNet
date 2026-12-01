"""Estate discovery for the Kore Academy Curriculum Factory.

Walks the accessible KoreNet repository and emits one :class:`ModuleRecord`
per discovered component.  Only *observed* facts are recorded (paths, file
presence, metadata read from manifests); nothing is inferred about behaviour.

Every record receives a stable ``KOREACADEMY-MODULE-…`` identity derived from its
category and repository-relative path, so repeated runs yield the same IDs.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from dataclasses import asdict, dataclass, field
from typing import Dict, Iterable, List, Optional, Tuple

try:  # PyYAML is optional; a tolerant line parser is used when absent.
    import yaml  # type: ignore
except Exception:  # pragma: no cover
    yaml = None

CATEGORY_ABBR = {
    "service": "SVC",
    "mcp-server": "MCP",
    "agent": "AGT",
    "dotnet-module": "MOD",
    "helm-chart": "HLM",
    "k8s-manifest": "K8S",
    "infrastructure": "INF",
    "fleet-config": "FLT",
    "skill": "SKL",
    "runbook": "RBK",
    "tool": "TOL",
    "package": "PKG",
}

_META_FILES = (
    "README.md",
    "readme.md",
    "package.json",
    "requirements.txt",
    "pyproject.toml",
    "Chart.yaml",
    "chart.yaml",
    "k8s.yaml",
    "deployment.yaml",
    "Dockerfile",
    "app.py",
    "main.py",
    "server.py",
    "Program.cs",
    "appsettings.json",
)
_MAX_META_BYTES = 64 * 1024
_SKIP_DIRS = {
    ".git",
    "node_modules",
    "__pycache__",
    "bin",
    "obj",
    "dist",
    ".venv",
    "venv",
}


@dataclass
class ModuleRecord:
    module_id: str
    canonical_name: str
    category: str
    source_location: str
    aliases: List[str] = field(default_factory=list)
    parent_system: Optional[str] = None
    owning_domain: Optional[str] = None
    repository: str = "Kore-Collective-Pty-Ltd/KoreNet"
    deployed_location: Dict[str, Optional[str]] = field(default_factory=dict)
    version: Optional[str] = None
    description: str = ""
    language: List[str] = field(default_factory=list)
    api_references: List[str] = field(default_factory=list)
    dependencies: List[str] = field(default_factory=list)
    upstream_dependencies: List[str] = field(default_factory=list)
    downstream_dependencies: List[str] = field(default_factory=list)
    associated_agents: List[str] = field(default_factory=list)
    related_workflows: List[str] = field(default_factory=list)
    security_requirements: List[str] = field(default_factory=list)
    compliance_requirements: List[str] = field(default_factory=list)
    documentation: List[str] = field(default_factory=list)
    operational_maturity: str = "source-only"
    evidence: Dict[str, bool] = field(default_factory=dict)
    # Filled by classification / coverage stages.
    school: Optional[str] = None
    domain: Optional[str] = None
    competencies: List[str] = field(default_factory=list)
    training_coverage: str = "none"
    certification_coverage: List[str] = field(default_factory=list)
    examination_coverage: int = 0
    last_curriculum_generation_date: Optional[str] = None
    curriculum_version: Optional[str] = None
    status: str = "active"

    def to_dict(self) -> Dict:
        return asdict(self)


# --------------------------------------------------------------------------- #
# Helpers                                                                      #
# --------------------------------------------------------------------------- #
def make_module_id(category: str, rel_path: str) -> str:
    abbr = CATEGORY_ABBR.get(category, "GEN")
    digest = hashlib.sha1(
        f"{category}:{rel_path.replace(os.sep, '/').lower()}".encode("utf-8")
    ).hexdigest()
    return f"KOREACADEMY-MODULE-{abbr}-{digest[:10].upper()}"


def _rel(root: str, path: str) -> str:
    return os.path.relpath(path, root).replace(os.sep, "/")


def _read_text(path: str, limit: int = _MAX_META_BYTES) -> str:
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            return fh.read(limit)
    except OSError:
        return ""


def _first_paragraph(text: str) -> str:
    for block in re.split(r"\n\s*\n", text.strip()):
        block = block.strip()
        if (
            not block
            or block.startswith("#")
            or block.startswith("---")
            or block.startswith("```")
        ):
            continue
        return re.sub(r"\s+", " ", block)[:400]
    return ""


def _frontmatter(text: str) -> Dict[str, str]:
    m = re.match(r"^---\s*\n(.*?)\n---", text, re.S)
    if not m:
        return {}
    out: Dict[str, str] = {}
    if yaml is not None:
        try:
            data = yaml.safe_load(m.group(1)) or {}
            if isinstance(data, dict):
                return {
                    str(k): (v if isinstance(v, str) else json.dumps(v))
                    for k, v in data.items()
                }
        except Exception:
            pass
    for line in m.group(1).splitlines():
        if ":" in line and not line.startswith(" "):
            k, v = line.split(":", 1)
            out[k.strip()] = v.strip().strip("'\"")
    return out


def _load_yaml(path: str) -> Dict:
    text = _read_text(path, limit=2 * 1024 * 1024)
    if yaml is not None:
        try:
            data = yaml.safe_load(text)
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}
    return {}


def _detect_languages(dir_path: str) -> List[str]:
    langs = set()
    try:
        names = os.listdir(dir_path)
    except OSError:
        return []
    for n in names:
        low = n.lower()
        if low.endswith(".csproj"):
            langs.add("csharp")
        elif low in ("package.json", "tsconfig.json"):
            langs.add("typescript")
        elif low in ("requirements.txt", "pyproject.toml") or low.endswith(".py"):
            langs.add("python")
        elif low.endswith(".ps1"):
            langs.add("powershell")
        elif low.endswith(".go") or low == "go.mod":
            langs.add("go")
        elif low.endswith(".sol"):
            langs.add("solidity")
    return sorted(langs)


def _evidence(dir_path: str) -> Dict[str, bool]:
    def has(*names: str) -> bool:
        return any(os.path.exists(os.path.join(dir_path, n)) for n in names)

    tests = False
    for cand in ("tests", "test", "__tests__", "Tests"):
        if os.path.isdir(os.path.join(dir_path, cand)):
            tests = True
            break
    if not tests:
        try:
            tests = any(
                re.search(r"(test|spec)\.(py|ts|js|cs)$", n) or n.startswith("test_")
                for n in os.listdir(dir_path)
            )
        except OSError:
            tests = False
    return {
        "dockerfile": has("Dockerfile"),
        "k8s_manifest": has("k8s.yaml", "deployment.yaml", "k8s")
        or os.path.isdir(os.path.join(dir_path, "k8s")),
        "readme": has("README.md", "readme.md"),
        "tests": tests,
        "package_manifest": has("package.json", "requirements.txt", "pyproject.toml")
        or any(n.endswith(".csproj") for n in _safe_listdir(dir_path)),
    }


def _safe_listdir(path: str) -> List[str]:
    try:
        return os.listdir(path)
    except OSError:
        return []


def _maturity(ev: Dict[str, bool], deployed: Dict) -> str:
    if deployed.get("host") or deployed.get("namespace"):
        return "deployed"
    if ev.get("dockerfile") and ev.get("k8s_manifest"):
        return "deployable"
    if ev.get("dockerfile") or ev.get("package_manifest"):
        return "buildable"
    return "source-only"


def _meta_text(dir_path: str) -> str:
    chunks = []
    for name in _META_FILES:
        p = os.path.join(dir_path, name)
        if os.path.isfile(p):
            chunks.append(_read_text(p, limit=16 * 1024))
    return "\n".join(chunks)


def _package_meta(dir_path: str) -> Tuple[Optional[str], Optional[str], str]:
    """Return (name, version, description) from package.json / Chart.yaml / csproj."""
    pj = os.path.join(dir_path, "package.json")
    if os.path.isfile(pj):
        try:
            data = json.loads(_read_text(pj))
            return (
                data.get("name"),
                data.get("version"),
                data.get("description", "") or "",
            )
        except Exception:
            pass
    for chart in ("Chart.yaml", "chart.yaml"):
        cp = os.path.join(dir_path, chart)
        if os.path.isfile(cp):
            data = _load_yaml(cp)
            return (
                data.get("name"),
                str(data.get("version") or data.get("appVersion") or "") or None,
                data.get("description", "") or "",
            )
    for n in _safe_listdir(dir_path):
        if n.endswith(".csproj"):
            txt = _read_text(os.path.join(dir_path, n))
            ver = re.search(r"<Version>([^<]+)</Version>", txt)
            desc = re.search(r"<Description>([^<]+)</Description>", txt)
            return n[:-7], ver.group(1) if ver else None, desc.group(1) if desc else ""
    return None, None, ""


# --------------------------------------------------------------------------- #
# Source-specific scanners                                                     #
# --------------------------------------------------------------------------- #
def _scan_dirs(
    root: str,
    parent: str,
    category: str,
    parent_system: str,
    pattern: Optional[str] = None,
) -> List[ModuleRecord]:
    out: List[ModuleRecord] = []
    base = os.path.join(root, parent)
    if not os.path.isdir(base):
        return out
    for name in sorted(os.listdir(base)):
        if name in _SKIP_DIRS or name.startswith("."):
            continue
        if pattern and not re.match(pattern, name):
            continue
        full = os.path.join(base, name)
        if not os.path.isdir(full):
            continue
        rel = _rel(root, full)
        pkg_name, version, desc = _package_meta(full)
        readme = os.path.join(full, "README.md")
        if not desc and os.path.isfile(readme):
            desc = _first_paragraph(_read_text(readme))
        if not desc:
            for entry in ("app.py", "main.py", "server.py"):
                ep = os.path.join(full, entry)
                if os.path.isfile(ep):
                    m = re.match(
                        r'^(?:#![^\n]*\n)?\s*(?:"""|\'\'\')(.*?)(?:"""|\'\'\')',
                        _read_text(ep, 4096),
                        re.S,
                    )
                    if m:
                        desc = re.sub(r"\s+", " ", m.group(1).strip())[:400]
                        break
        ev = _evidence(full)
        rec = ModuleRecord(
            module_id=make_module_id(category, rel),
            canonical_name=name,
            category=category,
            source_location=rel,
            aliases=[a for a in {pkg_name} if a and a != name],
            parent_system=parent_system,
            version=version,
            description=desc,
            language=_detect_languages(full),
            documentation=[_rel(root, readme)] if os.path.isfile(readme) else [],
            evidence=ev,
        )
        rec.operational_maturity = _maturity(ev, rec.deployed_location)
        out.append(rec)
    return out


def _scan_agents(root: str) -> List[ModuleRecord]:
    out: List[ModuleRecord] = []
    base = os.path.join(root, ".github", "agents")
    if not os.path.isdir(base):
        return out
    for name in sorted(os.listdir(base)):
        if not name.endswith(".agent.md"):
            continue
        full = os.path.join(base, name)
        rel = _rel(root, full)
        text = _read_text(full, limit=32 * 1024)
        fm = _frontmatter(text)
        display = fm.get("name") or name[: -len(".agent.md")]
        desc = re.sub(r"\s+", " ", fm.get("description", "")).strip()[:400]
        tools = []
        tools_m = re.search(r"^tools:\s*\n((?:\s+-\s*.*\n?)+)", text, re.M)
        if tools_m:
            tools = [
                t.strip().strip("'\"")
                for t in re.findall(r"-\s*(.+)", tools_m.group(1))
            ][:60]
        rec = ModuleRecord(
            module_id=make_module_id("agent", rel),
            canonical_name=display,
            category="agent",
            source_location=rel,
            aliases=(
                [name[: -len(".agent.md")]]
                if name[: -len(".agent.md")] != display
                else []
            ),
            parent_system="Agent Fleet",
            description=desc,
            api_references=tools,
            documentation=[rel],
            evidence={"manifest": True},
            operational_maturity="declared",
        )
        out.append(rec)
    return out


def _scan_skills(root: str) -> List[ModuleRecord]:
    out: List[ModuleRecord] = []
    base = os.path.join(root, ".agents", "skills")
    if not os.path.isdir(base):
        return out
    for name in sorted(os.listdir(base)):
        full = os.path.join(base, name)
        skill_md = os.path.join(full, "SKILL.md")
        if not os.path.isfile(skill_md):
            continue
        rel = _rel(root, full)
        fm = _frontmatter(_read_text(skill_md))
        out.append(
            ModuleRecord(
                module_id=make_module_id("skill", rel),
                canonical_name=fm.get("name") or name,
                category="skill",
                source_location=rel,
                parent_system="Agent Skills",
                description=re.sub(r"\s+", " ", fm.get("description", "")).strip()[
                    :400
                ],
                documentation=[_rel(root, skill_md)],
                evidence={"skill_md": True},
                operational_maturity="declared",
            )
        )
    return out


def _scan_runbooks(root: str) -> List[ModuleRecord]:
    out: List[ModuleRecord] = []
    for parent in ("runbooks", os.path.join("docs", "runbooks")):
        base = os.path.join(root, parent)
        if not os.path.isdir(base):
            continue
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames[:] = [d for d in dirnames if d not in _SKIP_DIRS]
            for fn in sorted(filenames):
                if not fn.lower().endswith((".md", ".yaml", ".yml", ".json", ".ps1")):
                    continue
                full = os.path.join(dirpath, fn)
                rel = _rel(root, full)
                text = _read_text(full, limit=8 * 1024)
                title_m = re.search(r"^#\s+(.+)$", text, re.M)
                title = title_m.group(1).strip() if title_m else os.path.splitext(fn)[0]
                rb_ids = sorted(set(re.findall(r"\bRB-[A-Z0-9][A-Z0-9-]+\b", text)))[
                    :10
                ]
                out.append(
                    ModuleRecord(
                        module_id=make_module_id("runbook", rel),
                        canonical_name=title[:120],
                        category="runbook",
                        source_location=rel,
                        aliases=rb_ids,
                        parent_system="Runbooks",
                        description=_first_paragraph(text)[:400],
                        documentation=[rel],
                        related_workflows=rb_ids,
                        evidence={"document": True},
                        operational_maturity="documented",
                    )
                )
    return out


def _scan_k8s(root: str) -> List[ModuleRecord]:
    out: List[ModuleRecord] = []
    base = os.path.join(root, "k8s")
    if not os.path.isdir(base):
        return out
    for name in sorted(os.listdir(base)):
        full = os.path.join(base, name)
        if not os.path.isdir(full):
            continue
        rel = _rel(root, full)
        manifests = [f for f in _safe_listdir(full) if f.endswith((".yaml", ".yml"))]
        hosts = set()
        namespaces = set()
        for mf in manifests[:40]:
            txt = _read_text(os.path.join(full, mf), limit=32 * 1024)
            hosts.update(re.findall(r"-\s*host:\s*([a-z0-9.\-]+\.korenet\.cloud)", txt))
            namespaces.update(
                re.findall(r"^\s*namespace:\s*([a-z0-9\-]+)\s*$", txt, re.M)
            )
        rec = ModuleRecord(
            module_id=make_module_id("k8s-manifest", rel),
            canonical_name=name,
            category="k8s-manifest",
            source_location=rel,
            parent_system="Kubernetes Manifests",
            description=f"{len(manifests)} Kubernetes manifest file(s).",
            deployed_location={
                "host": sorted(hosts)[0] if hosts else None,
                "namespace": sorted(namespaces)[0] if namespaces else None,
            },
            evidence={"k8s_manifest": bool(manifests)},
        )
        rec.operational_maturity = (
            _maturity(rec.evidence, rec.deployed_location) if not hosts else "deployed"
        )
        out.append(rec)
    return out


def _scan_fleet_config(root: str) -> List[ModuleRecord]:
    out: List[ModuleRecord] = []
    base = os.path.join(root, "config", "fleet")
    if not os.path.isdir(base):
        return out
    for name in sorted(os.listdir(base)):
        if not name.endswith((".yaml", ".yml")):
            continue
        full = os.path.join(base, name)
        rel = _rel(root, full)
        data = _load_yaml(full)
        desc = ""
        if isinstance(data, dict):
            desc = str(data.get("description") or "").strip()
            desc = re.sub(r"\s+", " ", desc)[:400]
        out.append(
            ModuleRecord(
                module_id=make_module_id("fleet-config", rel),
                canonical_name=os.path.splitext(name)[0],
                category="fleet-config",
                source_location=rel,
                parent_system="Fleet Configuration",
                description=desc,
                version=(
                    str(data.get("version"))
                    if isinstance(data, dict) and data.get("version") is not None
                    else None
                ),
                documentation=[rel],
                evidence={"config": True},
                operational_maturity="declared",
            )
        )
    return out


def _service_inventory(root: str) -> Dict[str, Dict]:
    """key/alias -> {host, namespace, domain, aliases} from service-inventory.option3.yaml."""
    path = os.path.join(root, "config", "fleet", "service-inventory.option3.yaml")
    index: Dict[str, Dict] = {}
    if not os.path.isfile(path):
        return index
    data = _load_yaml(path)
    services = data.get("services") if isinstance(data, dict) else None
    if isinstance(services, list):
        for svc in services:
            if not isinstance(svc, dict) or not svc.get("key"):
                continue
            entry = {
                "key": svc["key"],
                "host": svc.get("host"),
                "namespace": svc.get("namespace"),
                "domain": svc.get("domain"),
                "aliases": [
                    a for a in (svc.get("aliases") or []) if isinstance(a, str)
                ],
                "adapterHints": [
                    a for a in (svc.get("adapterHints") or []) if isinstance(a, str)
                ],
            }
            index[str(svc["key"]).lower()] = entry
            for a in entry["aliases"]:
                index.setdefault(a.lower(), entry)
        return index
    # Fallback line parser when PyYAML is unavailable.
    text = _read_text(path, limit=2 * 1024 * 1024)
    for block in re.split(r"\n\s*-\s+key:\s*", text)[1:]:
        key = block.split("\n", 1)[0].strip()
        host = re.search(r"\n\s*host:\s*([^\s]+)", block)
        ns = re.search(r"\n\s*namespace:\s*([^\s]+)", block)
        dom = re.search(r"\n\s*domain:\s*([^\s]+)", block)
        aliases_m = re.search(r"\n\s*aliases:\s*\[([^\]]*)\]", block)
        aliases = (
            [a.strip() for a in aliases_m.group(1).split(",") if a.strip()]
            if aliases_m
            else []
        )
        entry = {
            "key": key,
            "host": None if not host or host.group(1) == "null" else host.group(1),
            "namespace": ns.group(1) if ns else None,
            "domain": dom.group(1) if dom else None,
            "aliases": aliases,
            "adapterHints": [],
        }
        index[key.lower()] = entry
        for a in aliases:
            index.setdefault(a.lower(), entry)
    return index


def _watchdog_registry(root: str) -> Dict[str, Dict]:
    path = os.path.join(root, "infra", "mcp-watchdog", "mcp-servers.json")
    out: Dict[str, Dict] = {}
    if not os.path.isfile(path):
        return out
    try:
        data = json.loads(_read_text(path, limit=1024 * 1024))
    except Exception:
        return out
    servers = data.get("servers") if isinstance(data, dict) else data
    if isinstance(servers, dict):
        servers = [
            {"name": k, **(v if isinstance(v, dict) else {})}
            for k, v in servers.items()
        ]
    for s in servers or []:
        if isinstance(s, dict) and s.get("name"):
            out[str(s["name"]).lower()] = s
    return out


# --------------------------------------------------------------------------- #
# Enrichment                                                                   #
# --------------------------------------------------------------------------- #
def _enrich_with_inventory(
    records: List[ModuleRecord], inventory: Dict[str, Dict]
) -> None:
    for rec in records:
        if rec.category not in ("service", "mcp-server", "k8s-manifest", "helm-chart"):
            continue
        keys = [rec.canonical_name.lower()] + [a.lower() for a in rec.aliases]
        # services named e.g. "mcp-foo-server" map to inventory key "foo" occasionally
        for k in list(keys):
            keys.append(re.sub(r"^mcp-|-server$|-service$|-portal$", "", k))
        entry = next((inventory[k] for k in keys if k in inventory), None)
        if not entry:
            continue
        rec.deployed_location = {
            "host": entry.get("host"),
            "namespace": entry.get("namespace"),
        }
        rec.owning_domain = entry.get("domain")
        for a in entry.get("aliases", []):
            if a and a != rec.canonical_name and a not in rec.aliases:
                rec.aliases.append(a)
        for hint in entry.get("adapterHints", []):
            if hint not in rec.related_workflows:
                rec.related_workflows.append(hint)
        rec.operational_maturity = _maturity(rec.evidence, rec.deployed_location)


def _link_dependencies(root: str, records: List[ModuleRecord]) -> None:
    """Bounded textual cross-reference: a module's metadata mentioning another
    module's canonical name (>= 5 chars) is recorded as a dependency edge."""
    name_index: Dict[str, str] = {}
    for rec in records:
        if rec.category in ("runbook", "fleet-config"):
            continue
        for n in [rec.canonical_name] + rec.aliases:
            n_low = n.lower()
            if len(n_low) >= 5 and not n_low.isdigit():
                name_index.setdefault(n_low, rec.module_id)
    by_id = {r.module_id: r for r in records}
    names_sorted = sorted(name_index.keys(), key=len, reverse=True)
    for rec in records:
        if rec.category in ("runbook", "fleet-config", "skill"):
            continue
        full = os.path.join(root, rec.source_location)
        text = (
            _meta_text(full).lower()
            if os.path.isdir(full)
            else _read_text(full, 16 * 1024).lower()
        )
        if not text:
            continue
        hits = []
        for n in names_sorted:
            if name_index[n] == rec.module_id:
                continue
            if n in text:
                hits.append(name_index[n])
            if len(hits) >= 25:
                break
        for dep in hits:
            if dep not in rec.upstream_dependencies:
                rec.upstream_dependencies.append(dep)
            tgt = by_id.get(dep)
            if tgt is not None and rec.module_id not in tgt.downstream_dependencies:
                tgt.downstream_dependencies.append(rec.module_id)
        rec.dependencies = list(rec.upstream_dependencies)


def _link_agents(records: List[ModuleRecord]) -> None:
    agents = [r for r in records if r.category == "agent"]
    if not agents:
        return
    for rec in records:
        if rec.category == "agent":
            continue
        name_low = rec.canonical_name.lower()
        if len(name_low) < 5:
            continue
        for ag in agents:
            if name_low in ag.description.lower() or any(
                name_low in t.lower() for t in ag.api_references
            ):
                if ag.canonical_name not in rec.associated_agents:
                    rec.associated_agents.append(ag.canonical_name)


# --------------------------------------------------------------------------- #
# Public API                                                                   #
# --------------------------------------------------------------------------- #
def discover(repo_root: str) -> List[ModuleRecord]:
    """Discover every component of the estate reachable under ``repo_root``."""
    repo_root = os.path.abspath(repo_root)
    records: List[ModuleRecord] = []
    records += _scan_dirs(repo_root, "services", "service", "Services")
    records += _scan_dirs(
        repo_root, "Tools", "mcp-server", "MCP Servers", pattern=r"^mcp-"
    )
    records += _scan_dirs(repo_root, "Tools", "tool", "Tooling", pattern=r"^(?!mcp-).+")
    records += _scan_dirs(
        repo_root,
        ".",
        "dotnet-module",
        ".NET Modules",
        pattern=r"^[A-Za-z0-9]+(\.[A-Za-z0-9]+)*\.Module$",
    )
    records += _scan_dirs(repo_root, "charts", "helm-chart", "Helm Charts")
    records += _scan_dirs(
        repo_root, os.path.join("infra", "helm"), "helm-chart", "Helm Charts (infra)"
    )
    records += _scan_dirs(
        repo_root, "infra", "infrastructure", "Infrastructure", pattern=r"^(?!helm$).+"
    )
    records += _scan_k8s(repo_root)
    records += _scan_fleet_config(repo_root)
    records += _scan_agents(repo_root)
    records += _scan_skills(repo_root)
    records += _scan_runbooks(repo_root)

    # De-duplicate on module_id (stable path-based identity).
    seen: Dict[str, ModuleRecord] = {}
    for r in records:
        seen.setdefault(r.module_id, r)
    records = list(seen.values())

    _enrich_with_inventory(records, _service_inventory(repo_root))
    watchdog = _watchdog_registry(repo_root)
    for rec in records:
        if rec.category == "mcp-server" and rec.canonical_name.lower() in watchdog:
            rec.related_workflows.append("mcp-watchdog")
    _link_dependencies(repo_root, records)
    _link_agents(records)
    return records


def summarise(records: Iterable[ModuleRecord]) -> Dict:
    by_cat: Dict[str, int] = {}
    by_mat: Dict[str, int] = {}
    total = 0
    for r in records:
        total += 1
        by_cat[r.category] = by_cat.get(r.category, 0) + 1
        by_mat[r.operational_maturity] = by_mat.get(r.operational_maturity, 0) + 1
    return {
        "total": total,
        "by_category": dict(sorted(by_cat.items())),
        "by_maturity": dict(sorted(by_mat.items())),
    }
