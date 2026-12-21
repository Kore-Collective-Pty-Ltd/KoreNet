"""Load Omega777 / GODMODE / Eternal stack config from fleet YAML + env."""

from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, List, Optional

_REPO_ROOT = Path(__file__).resolve().parents[2]
_STACK_YAML = _REPO_ROOT / "config" / "fleet" / "omega777-godmode-eternal-stack.yaml"


def _env_bool(key: str, default: bool = False) -> bool:
    raw = os.environ.get(key, "").strip().lower()
    if not raw:
        return default
    return raw in ("1", "true", "yes", "on")


@lru_cache(maxsize=1)
def load_stack_registry() -> Dict[str, Any]:
    if not _STACK_YAML.is_file():
        return {}
    try:
        import yaml

        raw = _STACK_YAML.read_bytes()
        for encoding in ("utf-8", "utf-8-sig", "cp1252", "latin-1"):
            try:
                text = raw.decode(encoding)
                break
            except UnicodeDecodeError:
                text = ""
        if not text:
            return {}
        return yaml.safe_load(text) or {}
    except Exception:
        return {}


def live_probes_enabled() -> bool:
    reg = load_stack_registry()
    env_key = reg.get("liveProbesEnv") or "SOVEREIGN_STACK_LIVE_PROBES"
    return _env_bool(env_key, default=False)


def probe_url(target: str) -> Optional[str]:
    """Resolve HTTPS probe URL for a named target (omega777, godmode, lifeBridge, ...)."""
    reg = load_stack_registry()
    endpoints = reg.get("probeEndpoints") or {}
    spec = endpoints.get(target)
    if not isinstance(spec, dict):
        return None
    host = (spec.get("host") or "").strip()
    path = (spec.get("path") or "/health").strip()
    if not host:
        return None
    override = os.environ.get(f"SOVEREIGN_PROBE_{target.upper()}_URL", "").strip()
    if override:
        return override.rstrip("/")
    return f"https://{host}{path}"


def layer_enabled(layer_key: str) -> bool:
    reg = load_stack_registry()
    layers = reg.get("sovereignLayers") or {}
    spec = layers.get(layer_key) or {}
    env_name = spec.get("enabledEnv") or ""
    if not env_name:
        return True
    return _env_bool(env_name, default=os.environ.get(env_name, "").lower() == "true")


def stack_mode() -> str:
    reg = load_stack_registry()
    env_name = reg.get("stackModeEnv") or "SOVEREIGN_STACK_MODE"
    default = reg.get("stackModeDefault") or "ETERNAL_GODMODE"
    return os.environ.get(env_name, default).strip() or default


def missing_required_env(groups: Optional[List[str]] = None) -> List[str]:
    """Return env var names that are unset for the requested groups."""
    reg = load_stack_registry()
    required = reg.get("requiredEnv") or {}
    selected = groups or ["all"]
    keys: List[str] = []
    for group in selected:
        keys.extend(required.get(group) or [])
    missing: List[str] = []
    for key in keys:
        if not os.environ.get(key, "").strip():
            missing.append(key)
    return missing


def recommended_env(profile: str) -> Dict[str, str]:
    reg = load_stack_registry()
    rec = reg.get("recommendedEnv") or {}
    block = rec.get(profile) or {}
    return {str(k): str(v) for k, v in block.items()}
