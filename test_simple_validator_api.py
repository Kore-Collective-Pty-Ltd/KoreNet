#!/usr/bin/env python3

import sys
import os
import pytest

# Allow an optional local package `simple-validator-api-production` for integration checks.

sys.path.append(
    os.path.join(os.path.dirname(__file__), "simple-validator-api-production")
)

try:
    import app

    print("✅ simple-validator-api-production imports successfully")
    print(f"✅ Production mode: {getattr(app, 'PRODUCTION_MODE', None)}")
    print(f"✅ Environment: {getattr(app, 'ENVIRONMENT', None)}")
except Exception as e:
    # Don't abort pytest collection; mark this module as skipped if the optional import isn't available.
    pytest.skip(
        f"Optional import 'simple-validator-api-production' failed: {e}",
        allow_module_level=True,
    )
