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

try:
    from .stripe_diagnostic import (
        StripeEnvironmentDiagnostic,
        run_full_diagnostic_workflow
    )
except ImportError:
    from stripe_diagnostic import (
        StripeEnvironmentDiagnostic,
        run_full_diagnostic_workflow
    )

try:
    from .payment_processor_diagnostics import (
        PaymentProcessorDiagnostics
    )
except ImportError:
    from payment_processor_diagnostics import (
        PaymentProcessorDiagnostics
    )

__version__ = "1.0.0"
__all__ = [
    "StripeEnvironmentDiagnostic",
    "run_full_diagnostic_workflow",
    "PaymentProcessorDiagnostics"
]
