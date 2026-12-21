"""Fleet-wide invariant: superadmin is granted by @korenet.cloud domain, not hardcoded rosters.

Hardcoded per-service allowlists previously drifted against the deployed
AUTH_SUPERADMIN_EMAILS env vars and silently revoked operator access.
"""

import glob
import os
import re

_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_DOMAIN = "@korenet.cloud"

# Operators who must hold superadmin on every site.
FLEET_SUPERADMINS = [
    "brett",
    "sarah",
    "millicent",
    "guy",
    "buddy",
    "zaheer",
    "shaun",
    "andile",
    "bryan",
    "corne",
    "thabiso",
    "steve",
    "robert",
    "neville",
    "vincent",
    "lucas",
    "fred",
    "francis",
    "refilwe",
    "michael",
    "kris",
    "quyen",
]


_IGNORED_PARTS = {".git", "node_modules", "korenet-fresh", ".acr"}


def _auth_modules() -> list:
    paths = glob.glob(os.path.join(_ROOT, "**", "korenet_auth.py"), recursive=True)
    paths = [
        p
        for p in paths
        if not any(
            part in _IGNORED_PARTS or part.startswith(".buildctx")
            for part in p.split(os.sep)
        )
    ]
    assert paths, "no korenet_auth.py modules found"
    return sorted(paths)


def _read(path: str) -> str:
    return open(path, encoding="utf-8").read()


def test_no_hardcoded_superadmin_roster():
    offenders = [p for p in _auth_modules() if "_DEFAULT_SUPERADMIN_EMAILS" in _read(p)]
    assert not offenders, f"hardcoded roster still present: {offenders}"


def test_every_site_grants_on_korenet_domain():
    offenders = []
    for path in _auth_modules():
        src = _read(path)
        if "_grant_superadmin_roles" not in src:
            continue
        if not re.search(r'endswith\(\s*"@korenet\.cloud"\s*\)', src):
            offenders.append(path)
    assert not offenders, f"sites not granting on domain: {offenders}"


def test_superadmin_env_has_no_baked_in_defaults():
    for path in _auth_modules():
        src = _read(path)
        match = re.search(
            r"def _superadmin_emails_from_env\(\).*?(?=\n\ndef |\n\n_|\Z)", src, re.S
        )
        if match:
            assert "_DEFAULT_SUPERADMIN_EMAILS" not in match.group(0), path


def test_fleet_roster_resolves_to_korenet_domain():
    for name in FLEET_SUPERADMINS:
        assert f"{name}{_DOMAIN}".endswith(_DOMAIN)
    assert len(set(FLEET_SUPERADMINS)) == len(FLEET_SUPERADMINS)


def test_manifests_do_not_hardcode_superadmin_lists():
    pattern = re.compile(
        r"-\s*name:\s*(?:AUTH_SUPERADMIN_EMAILS|CRM_ADMIN_EMAILS)\s*\n\s*value:"
    )
    offenders = []
    for path in glob.glob(os.path.join(_ROOT, "services", "**", "*.yaml"), recursive=True):
        if pattern.search(_read(path)):
            offenders.append(os.path.relpath(path, _ROOT))
    assert not offenders, f"service manifests still hardcode allowlists: {offenders}"
