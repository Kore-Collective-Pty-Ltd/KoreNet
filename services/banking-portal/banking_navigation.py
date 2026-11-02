"""KoreBank module visibility and implemented route contracts."""

from dataclasses import dataclass

from employee_activation import activation_posture
from employee_kyc import kyc_posture
from employee_privacy import privacy_posture

INTERNAL_VERSION = (
    "2.0.0+omegafinal.master-sovereign.omega777.infinity-prime.onekore.quest"
)

# Requested programme names. Labels for the build only; they assert no capability,
# certification or production readiness, which the readiness evidence gate decides.
DESIGNATIONS = (
    "omegafinal",
    "master-sovereign",
    "quantum",
    "world-expert",
    "enterprise",
    "passport",
    "symbolic",
    "omega777",
    "omega-celestial",
    "omega-transcendental",
    "omega-ultra",
    "omegaomega",
    "infinity-prime",
    "onekore",
    "quest",
    "aiml",
)
HEADER_MODULES = (
    "Dashboard",
    "Accounts",
    "Payments",
    "ETransfer",
    "Cards",
    "Payroll",
    "Vault",
    "Support",
    "Profile",
)
ROLE_MODULES = {
    "Employee": frozenset(HEADER_MODULES),
    "Manager": frozenset((*HEADER_MODULES, "Team", "Approvals", "Budgets")),
    "BusinessUser": frozenset({"Business", "Merchant", "Invoices", "Corporate"}),
    "Treasury": frozenset(
        {
            "Treasury",
            "Liquidity",
            "Settlement",
            "FX",
            "Funding",
            "Escrow",
            "Nostro",
            "Vostro",
            "InsuranceVault",
        }
    ),
    "Compliance": frozenset({"AML", "KYC", "Monitoring", "Audit"}),
    "Administrator": frozenset(
        {"Users", "Roles", "Security", "Integrations", "System"}
    ),
}

# KoreNet's auth layer issues platform roles; KoreBank v2 keys off business roles.
# Administrator carries no Dashboard/Accounts/Payments, so administrators are also
# granted Employee or they would sign in to an admin-only portal with no banking.
PLATFORM_ROLE_GRANTS = {
    "superadmin": ("Employee", "Administrator"),
    "admin": ("Employee", "Administrator"),
    "portal_admin": ("Employee", "Administrator"),
    "m365_user": ("Employee",),
}


@dataclass(frozen=True)
class Destination:
    module: str
    label: str
    path: str
    endpoint: str


DESTINATIONS = (
    Destination("Dashboard", "Dashboard", "/dashboard", "dashboard"),
    Destination("Accounts", "Accounts", "/accounts", "accounts_page"),
    Destination("Payments", "Payments", "/payments", "transfer_page"),
    Destination("ETransfer", "e-Transfer", "/etransfer", "etransfer_page"),
    Destination("Cards", "Cards", "/cards", "cards"),
    Destination("Payroll", "Payroll", "/payroll", "payroll_readiness"),
    Destination("Vault", "Vault", "/vault", "vaults_page"),
    Destination("Support", "Support", "/support", "support_page"),
    Destination("Profile", "Profile", "/profile", "profile_page"),
    Destination("FX", "FX", "/fx", "fx_desk"),
    Destination("Nostro", "Investec nostro", "/nostro", "nostro_page"),
    Destination(
        "Integrations", "Integrations", "/pipeline-project", "pipeline_project"
    ),
    Destination("System", "System", "/platform-readiness", "platform_readiness"),
    Destination("System", "Continuity", "/continuity", "continuity_page"),
)
CONTEXT_DESTINATIONS = (
    Destination("Cards", "Card management", "/cards/management", "card_management"),
    Destination("Accounts", "Transactions", "/transactions", "transactions"),
    Destination("Accounts", "Linked wallets", "/wallets", "wallets_page"),
    Destination("Profile", "Identity verification", "/kyc", "kyc_page"),
    Destination("Profile", "Security", "/security", "security_page"),
)
ENDPOINT_MODULES = {
    destination.endpoint: destination.module
    for destination in (*DESTINATIONS, *CONTEXT_DESTINATIONS)
}
ENDPOINT_MODULES.update(
    {
        "transfer_submit": "Payments",
        "api_cards_reveal": "Cards",
        "api_cards_wallet_provision": "Cards",
        "api_fx_convert": "FX",
        "api_platform_handoff": "System",
        "api_continuity": "System",
        "api_v1_kyc": "Profile",
        "api_v1_kyc_status": "Profile",
        "api_v2_accounts": "Accounts",
        "api_v2_transactions": "Accounts",
        "api_v2_nostro_transactions": "Nostro",
        "api_v2_payment_options": "Payments",
        "api_v2_profile": "Profile",
    }
)


CARD_SITES = (
    (
        "Cards portal",
        "https://cards.korenet.cloud/",
        "Portal",
        "config/fleet/service-inventory.option3.yaml",
    ),
    (
        "KCM2 Card Management",
        "https://kcm2.korenet.cloud/",
        "Dashboard",
        "config/pipeline-project-domain-map.yaml",
    ),
    (
        "Card Issuance",
        "https://card-issuance.korenet.cloud/",
        "Service",
        "config/fleet/service-inventory.option3.yaml",
    ),
    *(
        (
            label,
            f"https://{host}.korenet.cloud/",
            category,
            "docs/koreid/KoreBank-Card-Destinations.md",
        )
        for label, host, category in (
            ("Card portal", "cardportal", "Portal"),
            ("Cards portal (alternate)", "cards-portal", "Portal"),
            ("Virtual Card Manager", "korevirtualcardmanager", "Management"),
            ("Virtual Cards", "virtualcards", "Management"),
            ("Card Pairing", "card-pairing", "Management"),
            ("KoreCard", "korecard", "Service"),
            ("Card Correspondence", "cardcorrespondence", "Service"),
            ("Correspondence", "correspondence", "Service"),
            ("Card Processor", "cardprocessor", "Service"),
            ("Card Token Vault", "cardtokenvault", "Service"),
            ("KoreCard Gateway", "korecardgateway", "Gateway"),
            ("Card Gateway", "cardgateway", "Gateway"),
            ("Card Orchestrator", "cardorchestrator", "Service"),
            ("Liquidity Card", "liquiditycard", "Service"),
            ("KoreCard gRPC", "korecard-grpc", "gRPC endpoint"),
            ("Card Issuance gRPC", "card-issuance-grpc", "gRPC endpoint"),
        )
    ),
    (
        "Cards Dashboard",
        "https://api.korenet.cloud/cards-dashboard.html",
        "Dashboard",
        "docs/koreid/KoreBank-Card-Destinations.md",
    ),
    (
        "OneKore",
        "https://one.korenet.cloud/",
        "Hub",
        "config/fleet/service-inventory.option3.yaml",
    ),
)


def card_management_links(modules: frozenset[str]) -> list[dict]:
    if "Cards" not in modules:
        return []
    links = [
        {
            "label": label,
            "url": url,
            "category": category,
            "external": True,
            "source": source,
            "availability": "not-verified",
        }
        for label, url, category, source in CARD_SITES
    ]
    links.extend(
        {
            "label": item.label,
            "url": item.path,
            "category": "KoreBank",
            "external": False,
            "source": "banking_navigation.py",
            "availability": "registered",
        }
        for item in (*DESTINATIONS, *CONTEXT_DESTINATIONS)
        if item.module in modules
        and item.endpoint
        in {"cards", "wallets_page", "transfer_page", "vaults_page", "profile_page"}
    )
    return links


def modules_for_roles(roles: object) -> frozenset[str]:
    if not isinstance(roles, (list, tuple)):
        return frozenset()
    return frozenset(
        module
        for role in roles
        if isinstance(role, str)
        for module in ROLE_MODULES.get(role, ())
    )


def korebank_roles_for(roles: object) -> frozenset[str]:
    """Resolve KoreBank business roles from KoreNet platform roles."""
    if not isinstance(roles, (list, tuple)):
        return frozenset()
    granted: set[str] = set()
    for role in roles:
        if not isinstance(role, str):
            continue
        if role in ROLE_MODULES:
            granted.add(role)
        granted.update(PLATFORM_ROLE_GRANTS.get(role.strip().lower(), ()))
    return frozenset(granted)


def modules_for_platform_roles(roles: object) -> frozenset[str]:
    return modules_for_roles(sorted(korebank_roles_for(roles)))


def navigation_for(modules: frozenset[str], endpoint: str | None) -> dict:
    active_module = ENDPOINT_MODULES.get(endpoint or "", "")
    primary = [item for item in DESTINATIONS if item.module in modules]
    contextual = [
        item
        for item in (*DESTINATIONS, *CONTEXT_DESTINATIONS)
        if item.module == active_module and item.module in modules
    ]
    return {
        "primary_navigation": primary,
        "context_navigation": contextual,
        "active_module": active_module,
        "active_endpoint": endpoint,
    }


def integration_contract(modules: frozenset[str]) -> dict:
    destinations = [item for item in DESTINATIONS if item.module in modules]
    implemented_modules = {item.module for item in destinations}
    return {
        "version": "2.0.0",
        "internalVersion": INTERNAL_VERSION,
        "designations": list(DESIGNATIONS),
        "designationsAssertCapability": False,
        "implementationStatus": "PARTIAL",
        "financialExecution": False,
        "employeePrivacy": privacy_posture(),
        "employeeActivation": activation_posture(),
        "preSpendKyc": kyc_posture(),
        "primaryNavigation": [
            {"module": item.module, "label": item.label, "route": item.path}
            for item in destinations
        ],
        "unimplementedModules": sorted(modules - implemented_modules),
        "apiRoutes": {
            module: paths
            for module, paths in {
                "Accounts": ["/api/v2/accounts", "/api/v2/accounts/transactions"],
                "Nostro": ["/api/v2/treasury/nostro/transactions"],
                "Payments": ["/api/v2/payments/options"],
                "Profile": ["/api/v2/profile"],
            }.items()
            if module in modules
        },
    }
