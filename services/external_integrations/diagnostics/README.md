# KoreNet Payment Processor Diagnostics

Automated diagnostic and reporting system for Stripe and other payment processors.

## Features

1. **Configuration Check** - Validates API keys and environment
2. **API Connectivity Test** - Verifies account access and permissions  
3. **Diagnostics Report** - Generates JSON reports
4. **Auto-Repair** - Fixes common configuration issues

## Quick Start

```bash
# Install dependencies
pip install -r requirements.txt

# Run Stripe diagnostic
python stripe_diagnostic.py

# Run all processors
python payment_processor_diagnostics.py
```

## Environment Variables

```bash
export STRIPE_SECRET_KEY="sk_test_..."
export STRIPE_PUBLISHABLE_KEY="pk_test_..."
```

## Integration with KoreNet

The diagnostic system integrates with:
- KoreNet Fabric for audit logging
- Credential Manager for secure storage
- Payment Processing infrastructure

See inline documentation for detailed API usage.
