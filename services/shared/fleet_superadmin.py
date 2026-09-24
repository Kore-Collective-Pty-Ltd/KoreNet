"""Canonical fleet superadmin emails and allowed M365 email domains."""

from __future__ import annotations

import os

FLEET_ALLOWED_M365_DOMAINS: frozenset[str] = frozenset(
    {
        "korenet.cloud",
        "korenet.cloud",
        "korenet.vip",
        "korechain.cloud",
    }
)

FLEET_ALLOWED_M365_DOMAINS_ENV_VALUE = ",".join(sorted(FLEET_ALLOWED_M365_DOMAINS))

FLEET_EXEC_SUPERADMIN_EMAILS: frozenset[str] = frozenset(
    {
        "bryan@korenet.cloud",
        "buddyf@korenet.cloud",
        "lara@korenet.cloud",
        "luke@korenet.cloud",
        "guy@korenet.cloud",
        "millicent@korenet.cloud",
        "zaheer@korenet.cloud",
        "brett@korenet.cloud",
        "francis@korenet.cloud",
        "sarah@korenet.cloud",
        "kris@korenet.cloud",
        "michael@korenet.cloud",
        "corne@korenet.cloud",
        "shaun@korenet.cloud",
        "thabiso.mokoena@korenet.cloud",
        "morrisonbank@korenet.cloud",
    }
)

FLEET_SUPERADMIN_ENV_VALUE = ",".join(sorted(FLEET_EXEC_SUPERADMIN_EMAILS))


def parse_domain_set(raw: str) -> frozenset[str]:
    domains: set[str] = set()
    for item in raw.split(","):
        domain = item.strip().lower().lstrip("@")
        if domain:
            domains.add(domain)
    return frozenset(domains)


def email_domain(email: str) -> str:
    em = (email or "").lower().strip()
    if "@" not in em:
        return ""
    return em.rsplit("@", 1)[-1]


def allowed_m365_domains_from_env() -> frozenset[str]:
    configured = os.environ.get("AUTH_ALLOWED_M365_DOMAINS", "").strip()
    if configured:
        return FLEET_ALLOWED_M365_DOMAINS | parse_domain_set(configured)
    legacy = os.environ.get("AUTH_REQUIRE_M365_DOMAIN", "").strip().lower().lstrip("@")
    if legacy:
        return FLEET_ALLOWED_M365_DOMAINS | frozenset({legacy})
    return FLEET_ALLOWED_M365_DOMAINS


def is_allowed_m365_email(email: str) -> bool:
    domain = email_domain(email)
    return bool(domain) and domain in allowed_m365_domains_from_env()


def is_fleet_superadmin_email(email: str, extra_emails: set[str]) -> bool:
    em = (email or "").lower().strip()
    if not em:
        return False
    if is_allowed_m365_email(em):
        return True
    return em in extra_emails
