"""
KoreNet Payment Processor Diagnostics Module

Provides comprehensive diagnostic and reporting capabilities for external payment processors
including Stripe, Paystack, Flutterwave, and others.

Features:
- Automated environment configuration checks
- API connectivity testing and validation
- Comprehensive reporting (JSON + PDF)
- Auto-repair and credential rotation
- Platform synchronization
- Integration with KoreNet Fabric and credential management
"""


# Imports are fail-soft: an optional/absent dependency (e.g. the ``stripe`` SDK)
# must not crash the whole diagnostics package. Symbols that cannot be imported
# resolve to ``None`` and degrade gracefully at call sites.
def _optional(relative: str, top: str, names):
    import importlib

    for modpath in (f"{__name__}.{relative}", top):
        try:
            mod = importlib.import_module(modpath)
            return tuple(getattr(mod, n, None) for n in names)
        except Exception:  # noqa: BLE001
            continue
    return tuple(None for _ in names)


StripeEnvironmentDiagnostic, run_full_diagnostic_workflow = _optional(
    "stripe_diagnostic",
    "stripe_diagnostic",
    ("StripeEnvironmentDiagnostic", "run_full_diagnostic_workflow"),
)
(PaymentProcessorDiagnostics,) = _optional(
    "payment_processor_diagnostics",
    "payment_processor_diagnostics",
    ("PaymentProcessorDiagnostics",),
)
EnterpriseOrchestrator, ExpertiseLevel = _optional(
    "enterprise_orchestrator",
    "enterprise_orchestrator",
    ("EnterpriseOrchestrator", "ExpertiseLevel"),
)
(MilitarySecurityModule,) = _optional(
    "military_security", "military_security", ("MilitarySecurityModule",)
)
(MilitaryOrchestrator,) = _optional(
    "military_orchestrator", "military_orchestrator", ("MilitaryOrchestrator",)
)
(ComprehensiveOrchestrator,) = _optional(
    "comprehensive_orchestrator",
    "comprehensive_orchestrator",
    ("ComprehensiveOrchestrator",),
)

__version__ = "2.0.5"
__all__ = [
    "StripeEnvironmentDiagnostic",
    "run_full_diagnostic_workflow",
    "PaymentProcessorDiagnostics",
    "EnterpriseOrchestrator",
    "ExpertiseLevel",
    "MilitarySecurityModule",
    "MilitaryOrchestrator",
    "ComprehensiveOrchestrator",
]
