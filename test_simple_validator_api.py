#!/usr/bin/env python3

import sys
import os
import pytest

<<<<<<< HEAD
# Allow an optional local package `simple-validator-api-production` for integration checks.
=======
# allow tests to import a local service folder if present, but do not exit on failure
>>>>>>> 4984e1371b8b0adf83eea6d337f1914fe885cfe8
sys.path.append(os.path.join(os.path.dirname(__file__), 'simple-validator-api-production'))

try:
    import app
<<<<<<< HEAD
    print("✅ simple-validator-api-production imports successfully")
    print(f"✅ Production mode: {getattr(app, 'PRODUCTION_MODE', None)}")
    print(f"✅ Environment: {getattr(app, 'ENVIRONMENT', None)}")
except Exception as e:
    # Don't abort pytest collection; mark this module as skipped if the optional import isn't available.
    pytest.skip(f"Optional import 'simple-validator-api-production' failed: {e}", allow_module_level=True)
=======
except Exception as e:
    pytest.fail(f"Error importing simple-validator-api-production: {e}")


def test_app_attributes():
    # Basic smoke assertions if import succeeded
    assert hasattr(app, 'PRODUCTION_MODE')
    assert hasattr(app, 'ENVIRONMENT')
>>>>>>> 4984e1371b8b0adf83eea6d337f1914fe885cfe8
