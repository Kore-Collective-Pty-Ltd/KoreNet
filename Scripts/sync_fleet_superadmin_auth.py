#!/usr/bin/env python3
"""Sync fleet superadmin auth helpers across all korenet_auth.py copies."""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

DOMAIN_BLOCK = """FLEET_ALLOWED_M365_DOMAINS = frozenset({
    "korenet.cloud",
    "korecollective.co.za",
    "korenet.vip",
    "korechain.cloud",
})
"""

FLEET_BLOCK = """FLEET_EXEC_SUPERADMIN_EMAILS = frozenset({
    "millicent@korenet.cloud",
    "millicent.bozeman@korenet.cloud",
    "guy@korenet.cloud",
    "guy.vandal@korenet.cloud",
    "brett@korenet.cloud",
    "brett.riley@korenet.cloud",
    "buddy@korenet.cloud",
    "buddyf@korenet.cloud",
    "sarah@korenet.cloud",
    "sarah.thompson@korenet.cloud",
    "jonathan@korenet.cloud",
    "jonathan.adams@korenet.cloud",
    "corne@korenet.cloud",
    "shaun@korenet.cloud",
})
"""

DOMAIN_HELPERS = '''

def _allowed_m365_domains_from_env() -> frozenset[str]:
    configured = os.environ.get("AUTH_ALLOWED_M365_DOMAINS", "").strip()
    if configured:
        domains = {
            d.strip().lower().lstrip("@") for d in configured.split(",") if d.strip()
        }
        return FLEET_ALLOWED_M365_DOMAINS | frozenset(domains)
    legacy = os.environ.get("AUTH_REQUIRE_M365_DOMAIN", "").strip().lower().lstrip("@")
    if legacy:
        return FLEET_ALLOWED_M365_DOMAINS | frozenset({legacy})
    return FLEET_ALLOWED_M365_DOMAINS


def _email_domain(email: str) -> str:
    em = (email or "").lower().strip()
    if "@" not in em:
        return ""
    return em.rsplit("@", 1)[-1]


def _is_allowed_m365_email(email: str) -> bool:
    domain = _email_domain(email)
    return bool(domain) and domain in _allowed_m365_domains_from_env()
'''

OLD_SUPER = """def _superadmin_emails_from_env() -> set[str]:
    configured_admins = os.environ.get("AUTH_SUPERADMIN_EMAILS")
    if configured_admins is not None:
        return _parse_email_set(configured_admins)
    return _DEFAULT_SUPERADMIN_EMAILS | _parse_email_set(
        os.environ.get("AUTH_SUPERADMIN_EXTRA_EMAILS", "")
    )"""

NEW_SUPER = """def _superadmin_emails_from_env() -> set[str]:
    base = (
        _DEFAULT_SUPERADMIN_EMAILS
        | FLEET_EXEC_SUPERADMIN_EMAILS
        | _parse_email_set(os.environ.get("AUTH_SUPERADMIN_EXTRA_EMAILS", ""))
    )
    configured_admins = os.environ.get("AUTH_SUPERADMIN_EMAILS")
    if configured_admins is not None:
        return base | _parse_email_set(configured_admins)
    return base"""

OLD_IS_FLEET = """def _is_fleet_superadmin(email: str) -> bool:
    em = (email or "").lower().strip()
    if not em:
        return False
    if em.endswith("@korenet.cloud"):
        return True
    return em in _superadmin_emails_from_env()"""

NEW_IS_FLEET = """def _is_fleet_superadmin(email: str) -> bool:
    em = (email or "").lower().strip()
    if not em:
        return False
    if _is_allowed_m365_email(em):
        return True
    return em in _superadmin_emails_from_env()"""

OLD_GRANT = """def _grant_superadmin_roles(email: str, roles: list) -> list:
    em = email.lower()
    if em in _superadmin_emails_from_env() or em.endswith("@korenet.cloud"):
        return sorted(set(roles) | set(_SUPERADMIN_ROLES))
    return roles"""

NEW_GRANT = """def _grant_superadmin_roles(email: str, roles: list) -> list:
    if _is_fleet_superadmin(email):
        return sorted(set(roles) | set(_SUPERADMIN_ROLES))
    return roles"""

OLD_GRANT_M365 = """def _grant_superadmin_roles(email: str, roles: list, *, m365: bool = False) -> list:
    em = (email or "").lower().strip()
    if em.endswith("@korenet.cloud") or em in _superadmin_emails_from_env():
        return sorted(set(roles) | set(_SUPERADMIN_ROLES))
    return roles"""

NEW_GRANT_M365 = """def _grant_superadmin_roles(email: str, roles: list, *, m365: bool = False) -> list:
    if _is_fleet_superadmin(email):
        return sorted(set(roles) | set(_SUPERADMIN_ROLES))
    return roles"""


def patch_file(path: Path) -> bool:
    if path in {
        ROOT / "services" / "shared" / "korenet_auth.py",
        ROOT / "services" / "crm-portal" / "korenet_auth.py",
    }:
        return False

    text = path.read_text(encoding="utf-8")
    orig = text

    if "FLEET_ALLOWED_M365_DOMAINS" not in text:
        if "FLEET_EXEC_SUPERADMIN_EMAILS" in text:
            text = text.replace(
                "FLEET_EXEC_SUPERADMIN_EMAILS = frozenset({",
                DOMAIN_BLOCK + "\nFLEET_EXEC_SUPERADMIN_EMAILS = frozenset({",
                1,
            )
        else:
            anchor = "_SUPERADMIN_ROLES ="
            if anchor in text:
                text = text.replace(
                    anchor, DOMAIN_BLOCK + "\n" + FLEET_BLOCK + "\n" + anchor, 1
                )

    if "_is_allowed_m365_email" not in text and "_parse_email_set" in text:
        text = text.replace(
            "def _parse_email_set(raw: str) -> set[str]:",
            "def _parse_email_set(raw: str) -> set[str]:",
            1,
        )
        insert_at = text.find("\n\n", text.find("def _parse_email_set"))
        if insert_at != -1 and "_allowed_m365_domains_from_env" not in text:
            text = text[:insert_at] + DOMAIN_HELPERS + text[insert_at:]

    text = text.replace(OLD_SUPER, NEW_SUPER)
    text = text.replace(OLD_IS_FLEET, NEW_IS_FLEET)
    text = text.replace(OLD_GRANT, NEW_GRANT)
    text = text.replace(OLD_GRANT_M365, NEW_GRANT_M365)

    if "brett.riley@korenet.cloud" not in text and "_DEFAULT_SUPERADMIN_EMAILS" in text:
        text = text.replace(
            '    "brett@korenet.cloud",\n    "francis@korenet.cloud",',
            '    "brett@korenet.cloud",\n    "brett.riley@korenet.cloud",\n    "francis@korenet.cloud",',
        )
        text = text.replace(
            '    "sarah@korenet.cloud",\n    "lara@korenet.cloud",',
            '    "sarah@korenet.cloud",\n    "sarah.thompson@korenet.cloud",\n    "lara@korenet.cloud",',
        )

    if text != orig:
        path.write_text(text, encoding="utf-8")
        return True
    return False


def main() -> int:
    updated = 0
    for path in (ROOT / "services").rglob("korenet_auth.py"):
        if patch_file(path):
            print(f"updated {path.relative_to(ROOT)}")
            updated += 1
    print(f"Done - {updated} file(s) updated")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
