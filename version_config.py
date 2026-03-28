#!/usr/bin/env python3
"""
KoreNet Version Configuration v77777.7.7
Central version management for all KoreNet modules
"""

# System Version Information
KORENET_VERSION = "77777.7.7"
MODULE_TAG = "77777.7.7"
CHART_VERSION = "77777.7.7"

# Version metadata
VERSION_INFO = {
    "major": 7,
    "minor": 7,
    "patch": 7,
    "full_version": KORENET_VERSION,
    "tag": MODULE_TAG,
    "chart_version": CHART_VERSION,
    "release_date": "2025-10-06",
    "codename": "Universal Gateway",
    "build_type": "production",
}

# Module versions - all aligned to 77777.7.7
MODULE_VERSIONS = {
    "korenet_core": "77777.7.7",
    "escrow_orchestrator": "77777.7.7",
    "transaction_processor": "77777.7.7",
    "kip_workflow": "77777.7.7",
    "payment_gateway": "77777.7.7",
    "database_layer": "77777.7.7",
    "smart_contracts": "77777.7.7",
    "api_gateway": "77777.7.7",
    "settlement_engine": "77777.7.7",
    "reconciliation_system": "77777.7.7",
}

# Kubernetes/Helm Chart versions
CHART_VERSIONS = {
    "korenet-umbrella": "77777.7.7",
    "payment-processor": "77777.7.7",
    "escrow-contracts": "77777.7.7",
    "api-gateway": "77777.7.7",
    "database": "77777.7.7",
    "monitoring": "77777.7.7",
    "security": "77777.7.7",
}

# Feature flags for version 77777.7.7
FEATURE_FLAGS = {
    "escrow_smart_contracts": True,
    "legacy_transaction_support": True,  # Allow existing transactions to complete without ESC
    "hybrid_processing_mode": True,  # Support both ESC and non-ESC processing
    "6_layer_architecture": True,
    "universal_payment_gateway": True,
    "comprehensive_reconciliation": True,
    "kip_workflow_integration": True,
    "multi_currency_support": True,
    "cross_border_payments": True,
    "sarb_samos_integration": True,
}

# Compatibility matrix
COMPATIBILITY = {
    "minimum_database_version": "12.0",
    "minimum_dotnet_version": "9.0",
    "minimum_python_version": "3.9",
    "kubernetes_version": "1.28+",
    "helm_version": "3.12+",
    "docker_version": "24.0+",
}


def get_version() -> str:
    """Get current KoreNet version"""
    return KORENET_VERSION


def get_module_version(module_name: str) -> str:
    """Get version for specific module"""
    return MODULE_VERSIONS.get(module_name, KORENET_VERSION)


def get_chart_version(chart_name: str) -> str:
    """Get Helm chart version"""
    return CHART_VERSIONS.get(chart_name, CHART_VERSION)


def is_feature_enabled(feature_name: str) -> bool:
    """Check if feature is enabled in current version"""
    return FEATURE_FLAGS.get(feature_name, False)


def get_version_info() -> dict:
    """Get complete version information"""
    return VERSION_INFO


def get_version_header() -> str:
    """Get formatted version header for logs/reports"""
    return f"KoreNet Universal Payment Gateway v{KORENET_VERSION} (Tag: {MODULE_TAG})"


def should_use_escrow_for_transaction(transaction: dict) -> bool:
    """
    Determine if transaction should use escrow smart contracts
    Existing transactions can complete without ESC
    New transactions use ESC by default
    """
    # Check if this is an existing transaction (has legacy markers)
    legacy_markers = [
        "legacy_mode",
        "pre_escrow",
        "existing_transaction",
        "no_escrow_required",
    ]

    # If transaction has any legacy markers, allow completion without ESC
    for marker in legacy_markers:
        if transaction.get(marker, False):
            return False

    # Check if transaction was created before ESC implementation
    if "created_before_escrow" in transaction:
        return False

    # Check if explicitly disabled for this transaction
    if transaction.get("disable_escrow", False):
        return False

    # Default: use escrow for new transactions
    return is_feature_enabled("escrow_smart_contracts")


# Export version constants
__version__ = KORENET_VERSION
__tag__ = MODULE_TAG
__chart_version__ = CHART_VERSION

if __name__ == "__main__":
    print(get_version_header())
    print(f"Module Versions: {MODULE_VERSIONS}")
    print(f"Chart Versions: {CHART_VERSIONS}")
    print(f"Feature Flags: {FEATURE_FLAGS}")
