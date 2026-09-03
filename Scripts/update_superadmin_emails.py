#!/usr/bin/env python3
"""
Update _DEFAULT_SUPERADMIN_EMAILS / _DEFAULT_CRM_ADMIN_EMAILS across all
korenet_auth.py copies to the canonical authoritative set.

Complements sync_fleet_superadmin_auth.py (which syncs the FLEET_EXEC_*
block and the auth helper functions). Run from anywhere; ROOT resolves to
the repo root relative to this script.
"""
import os, re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# New canonical single-line set (used in most services)
NEW_SINGLE_LINE = (
    '_DEFAULT_SUPERADMIN_EMAILS = {'
    '"bryan@korenet.cloud", "bryan.maiden@korenet.cloud", '
    '"millicent@korenet.cloud", "millicent.bozeman@korenet.cloud", '
    '"guy@korenet.cloud", "guy.vandal@korenet.cloud", '
    '"buddy@korenet.cloud", "buddyf@korenet.cloud", '
    '"brett@korenet.cloud", "brett.riley@korenet.cloud", '
    '"francis@korenet.cloud", '
    '"sarah@korenet.cloud", "sarah.thompson@korenet.cloud", '
    '"lara@korenet.cloud", "benjii@korenet.cloud", '
    '"luke@korenet.cloud", "michael@korenet.cloud", '
    '"kris@korenet.cloud", "quyen@korenet.cloud", '
    '"petrus@korenet.cloud", '
    '"corne@korenet.cloud", "shaun@korenet.cloud", '
    '"zaheer@korenet.cloud", "thabiso@korenet.cloud"}'
)

# New multi-line set (for admin-portal, shared)
NEW_MULTI_LINE = '''\
_DEFAULT_SUPERADMIN_EMAILS = {
    "bryan@korenet.cloud",
    "bryan.maiden@korenet.cloud",
    "millicent@korenet.cloud",
    "millicent.bozeman@korenet.cloud",
    "guy@korenet.cloud",
    "guy.vandal@korenet.cloud",
    "buddy@korenet.cloud",
    "buddyf@korenet.cloud",
    "brett@korenet.cloud",
    "brett.riley@korenet.cloud",
    "francis@korenet.cloud",
    "sarah@korenet.cloud",
    "sarah.thompson@korenet.cloud",
    "lara@korenet.cloud",
    "benjii@korenet.cloud",
    "luke@korenet.cloud",
    "michael@korenet.cloud",
    "kris@korenet.cloud",
    "quyen@korenet.cloud",
    "petrus@korenet.cloud",
    "corne@korenet.cloud",
    "shaun@korenet.cloud",
    "zaheer@korenet.cloud",
    "thabiso@korenet.cloud",
}'''

# New CRM admin emails (single-line)
NEW_CRM_LINE = '''\
_DEFAULT_CRM_ADMIN_EMAILS = {
    "bryan@korenet.cloud",
    "bryan.maiden@korenet.cloud",
    "millicent@korenet.cloud",
    "millicent.bozeman@korenet.cloud",
    "guy@korenet.cloud",
    "guy.vandal@korenet.cloud",
    "buddy@korenet.cloud",
    "buddyf@korenet.cloud",
    "brett@korenet.cloud",
    "brett.riley@korenet.cloud",
    "francis@korenet.cloud",
    "sarah@korenet.cloud",
    "sarah.thompson@korenet.cloud",
    "lara@korenet.cloud",
    "benjii@korenet.cloud",
    "luke@korenet.cloud",
    "michael@korenet.cloud",
    "kris@korenet.cloud",
    "quyen@korenet.cloud",
    "petrus@korenet.cloud",
    "corne@korenet.cloud",
    "shaun@korenet.cloud",
    "zaheer@korenet.cloud",
    "thabiso@korenet.cloud",
}'''

# Domain catch-all: add to _grant_superadmin_roles / _grant_crm_admin_roles
OLD_GRANT_SUPERADMIN = '''\
def _grant_superadmin_roles(email: str, roles: list) -> list:
    if email.lower() in _superadmin_emails_from_env():
        return sorted(set(roles) | set(_SUPERADMIN_ROLES))
    return roles'''

NEW_GRANT_SUPERADMIN = '''\
def _grant_superadmin_roles(email: str, roles: list) -> list:
    em = email.lower()
    if em in _superadmin_emails_from_env() or em.endswith("@korenet.cloud"):
        return sorted(set(roles) | set(_SUPERADMIN_ROLES))
    return roles'''

OLD_GRANT_CRM = '''\
    def _grant_crm_admin_roles(email: str, roles: list) -> list:'''
NEW_GRANT_CRM_FULL_OLD = '''\
    def _grant_crm_admin_roles(email: str, roles: list) -> list:
        if email.lower() in crm_admin_emails:
            return sorted(set(roles) | set(_CRM_ADMIN_ROLES))
        return roles'''
NEW_GRANT_CRM_FULL_NEW = '''\
    def _grant_crm_admin_roles(email: str, roles: list) -> list:
        em = email.lower()
        if em in crm_admin_emails or em.endswith("@korenet.cloud"):
            return sorted(set(roles) | set(_CRM_ADMIN_ROLES))
        return roles'''

# Single-line pattern (most services)
SINGLE_LINE_PAT = re.compile(
    r'_DEFAULT_SUPERADMIN_EMAILS\s*=\s*\{[^\n]+\}\s*$',
    re.MULTILINE
)

# Multi-line pattern (admin-portal, shared)
MULTI_LINE_PAT = re.compile(
    r'_DEFAULT_SUPERADMIN_EMAILS\s*=\s*\{[^}]*\}',
    re.DOTALL
)

# CRM multi-line pattern
CRM_PAT = re.compile(
    r'_DEFAULT_CRM_ADMIN_EMAILS\s*=\s*\{[^}]*\}',
    re.DOTALL
)

changed = []
errors = []

for dirpath, dirs, files in os.walk(ROOT):
    dirs[:] = [d for d in dirs if d not in {
        'node_modules', '.git', '__pycache__', 'korenet-env',
        '_publish', '.tmp', '_fxbuild_ctx', 'bin', 'obj',
    }]
    for fname in files:
        if fname != 'korenet_auth.py':
            continue
        fpath = os.path.join(dirpath, fname)
        try:
            with open(fpath, encoding='utf-8') as f:
                original = f.read()
        except Exception as e:
            errors.append(f"READ ERROR {fpath}: {e}")
            continue

        text = original

        # --- Update _DEFAULT_SUPERADMIN_EMAILS ---
        if '_DEFAULT_SUPERADMIN_EMAILS' in text:
            if 'admin-portal' in fpath or 'shared' in fpath:
                text = MULTI_LINE_PAT.sub(NEW_MULTI_LINE, text, count=1)
            else:
                # Try single-line first
                if SINGLE_LINE_PAT.search(text):
                    text = SINGLE_LINE_PAT.sub(NEW_SINGLE_LINE, text, count=1)
                else:
                    # Fall back to multi-line
                    text = MULTI_LINE_PAT.sub(NEW_MULTI_LINE, text, count=1)

        # --- Update _DEFAULT_CRM_ADMIN_EMAILS ---
        if '_DEFAULT_CRM_ADMIN_EMAILS' in text:
            text = CRM_PAT.sub(NEW_CRM_LINE, text, count=1)

        # --- Add domain catch-all to _grant_superadmin_roles ---
        if OLD_GRANT_SUPERADMIN in text:
            text = text.replace(OLD_GRANT_SUPERADMIN, NEW_GRANT_SUPERADMIN, 1)

        # --- Add domain catch-all to _grant_crm_admin_roles ---
        if NEW_GRANT_CRM_FULL_OLD in text:
            text = text.replace(NEW_GRANT_CRM_FULL_OLD, NEW_GRANT_CRM_FULL_NEW, 1)

        if text != original:
            with open(fpath, 'w', encoding='utf-8') as f:
                f.write(text)
            rel = os.path.relpath(fpath, ROOT)
            changed.append(rel)

print(f"Updated {len(changed)} files:")
for f in sorted(changed):
    print(f"  {f}")
if errors:
    print(f"\nERRORS ({len(errors)}):")
    for e in errors:
        print(f"  {e}")
