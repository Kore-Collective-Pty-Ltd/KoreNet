"""Employee personal-ledger privacy boundary for KoreBank.

Settled payroll is employee-owned. Personal ledger surfaces therefore bind to the
signed-in identity only; an employer, manager or payroll operator cannot select
whose money they are looking at. Requests that try to steer identity are refused
and audited rather than silently normalised, so the attempt stays visible.

Only client-supplied query and form parameters are treated as override attempts.
Headers are deliberately excluded: ingress and service meshes inject tenant and
identity headers routinely, and refusing those would deny every request. Headers
already confer no authority in this portal.
"""

from __future__ import annotations

IDENTITY_OVERRIDE_PARAMETERS = frozenset({
    "email", "emailaddress", "mail", "upn", "username", "user",
    "userid", "employeeid", "staffid", "personid", "customerid", "clientid",
    "koreid", "subject", "sub", "onbehalfof", "impersonate", "actas",
    "tenantid", "tenant", "organizationid", "accountholder", "holder",
    "customeremail", "owner", "owneremail", "principal",
})

# Surfaces that expose an individual's own money, balances, instruments or spending.
PERSONAL_LEDGER_ENDPOINTS = frozenset({
    "dashboard", "accounts_page", "transactions", "wallets_page", "vaults_page",
    "cards", "card_management", "api_cards_reveal", "api_cards_wallet_provision",
    "api_v2_accounts", "api_v2_transactions", "api_v2_profile", "profile_page",
    "transfer_page", "transfer_submit", "fx_desk", "api_fx_convert",
    "api_v1_kyc", "api_v1_kyc_status",
})

# Roles that administer payroll or treasury but never gain personal spending visibility.
OPERATIONAL_ONLY_ROLES = frozenset({
    "payroll", "payrolladministrator", "payrolladmin", "treasury", "compliance",
    "administrator", "auditor", "manager", "hr", "humanresources",
})


def _normalise(value: object) -> str:
    return "".join(character for character in str(value).lower() if character.isalnum())


def is_personal_ledger(endpoint: str | None) -> bool:
    return endpoint in PERSONAL_LEDGER_ENDPOINTS


def identity_override_parameters(endpoint: str | None, *parameter_sources: object) -> list[str]:
    """Return the caller-supplied parameters attempting to select another identity."""
    if not is_personal_ledger(endpoint):
        return []
    attempted: set[str] = set()
    for source in parameter_sources:
        if not source:
            continue
        for name in source:
            if not isinstance(name, str):
                continue
            if _normalise(name) in IDENTITY_OVERRIDE_PARAMETERS:
                attempted.add(name)
    return sorted(attempted)


def employer_roles_present(roles: object) -> list[str]:
    """Operational roles held by the caller, for privileged-access audit context."""
    if not isinstance(roles, (list, tuple, set, frozenset)):
        return []
    return sorted({
        role for role in roles
        if isinstance(role, str) and _normalise(role) in OPERATIONAL_ONLY_ROLES
    })


def privacy_posture() -> dict:
    """Declared boundary. Enforcement of backend ownership is a separate control."""
    return {
        "payrollFundsAreEmployeeOwned": True,
        "ordinaryPersonalSpendingEmployerAudit": False,
        "employerTransactionVisibility": "NONE_BY_DEFAULT",
        "personalLedgerIdentity": "SESSION_BOUND",
        "callerSelectedIdentity": "REJECTED",
        "retainedControls": [
            "authentication and authorization",
            "legally required bank, issuer, processor and provider controls",
            "fraud and account security",
            "settlement, reconciliation, returns and disputes",
            "employee-requested support",
            "binding legal process",
            "documented, scoped and logged security investigation",
        ],
        "backendOwnershipEnforcement": "NOT_VERIFIED",
    }
