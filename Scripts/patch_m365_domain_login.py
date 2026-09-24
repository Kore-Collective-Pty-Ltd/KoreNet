#!/usr/bin/env python3
"""Patch register_auth multi-domain login checks in korenet_auth copies."""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP = {
    ROOT / "services" / "shared" / "korenet_auth.py",
    ROOT / "services" / "crm-portal" / "korenet_auth.py",
}

INSERT_AFTER = """    allow_all_m365_users = _truthy(os.environ.get("AUTH_ALLOW_ALL_M365_USERS", "true"))
    required_domain = (
        "" if allow_all_m365_users else os.environ.get("AUTH_REQUIRE_M365_DOMAIN", "")
    )"""

REPLACEMENT = """    allow_all_m365_users = _truthy(os.environ.get("AUTH_ALLOW_ALL_M365_USERS", "true"))
    allowed_m365_domains = _allowed_m365_domains_from_env()
    required_domain = (
        "" if allow_all_m365_users else os.environ.get("AUTH_REQUIRE_M365_DOMAIN", "")
    )

    def _m365_login_allowed(email: str) -> bool:
        if os.environ.get("AUTH_ALLOWED_M365_DOMAINS", "").strip():
            return _is_allowed_m365_email(email)
        if allow_all_m365_users:
            return True
        if required_domain:
            return (email or "").lower().endswith(f"@{required_domain.lower()}")
        return _is_allowed_m365_email(email)

    allowed_domains_label = ", ".join(f"@{d}" for d in sorted(allowed_m365_domains))"""


def patch(path: Path) -> bool:
    text = path.read_text(encoding="utf-8")
    if "_m365_login_allowed" in text:
        return False
    if INSERT_AFTER not in text:
        return False
    text = text.replace(INSERT_AFTER, REPLACEMENT, 1)
    text = re.sub(
        r'if required_domain and not upn\.lower\(\)\.endswith\(f"@\{required_domain\.lower\(\)\}"\):.*?error=f"Access restricted to @\{required_domain\} accounts",\s*\)\s*\)',
        'if not _m365_login_allowed(upn):\n            log.warning("Login rejected: domain restriction - %s", upn)\n            return redirect(\n                url_for(\n                    "korenet_auth.login_page",\n                    error=f"Access restricted to {allowed_domains_label} accounts",\n                )\n            )',
        text,
        count=1,
        flags=re.DOTALL,
    )
    text = text.replace(
        """                if required_domain and not upn.lower().endswith(
                    f"@{required_domain.lower()}"
                ):
                    return (
                        jsonify(
                            {
                                "ok": False,
                                "error": f"Access restricted to @{required_domain}",
                            }
                        ),
                        403,
                    )""",
        """                if not _m365_login_allowed(upn):
                    return (
                        jsonify(
                            {
                                "ok": False,
                                "error": f"Access restricted to {allowed_domains_label}",
                            }
                        ),
                        403,
                    )""",
    )
    text = text.replace(
        """                    if required_domain and not upn.lower().endswith(
                        f"@{required_domain.lower()}"
                    ):
                        return (
                            jsonify(
                                {"error": "forbidden", "detail": "Domain restriction"}
                            ),
                            403,
                        )""",
        """                    if not _m365_login_allowed(upn):
                        return (
                            jsonify(
                                {"error": "forbidden", "detail": "Domain restriction"}
                            ),
                            403,
                        )""",
    )
    if '"allowed_m365_domains"' not in text:
        text = text.replace(
            '"required_domain": required_domain or None,',
            '"allowed_m365_domains": sorted(allowed_m365_domains),\n                "required_domain": required_domain or None,',
            1,
        )
    path.write_text(text, encoding="utf-8")
    return True


def main() -> int:
    n = 0
    for path in (ROOT / "services").rglob("korenet_auth.py"):
        if path in SKIP:
            continue
        if patch(path):
            print(path.relative_to(ROOT))
            n += 1
    print(f"Patched {n} files")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
