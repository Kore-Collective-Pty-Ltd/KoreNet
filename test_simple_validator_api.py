#!/usr/bin/env python3

import sys
import os
import pytest

# allow tests to import a local service folder if present, but do not exit on failure
sys.path.append(os.path.join(os.path.dirname(__file__), 'simple-validator-api-production'))

try:
    import app
except Exception as e:
    pytest.fail(f"Error importing simple-validator-api-production: {e}")


def test_app_attributes():
    # Basic smoke assertions if import succeeded
    assert hasattr(app, 'PRODUCTION_MODE')
    assert hasattr(app, 'ENVIRONMENT')
