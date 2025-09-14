#!/usr/bin/env python3

import sys
import os
sys.path.append(os.path.join(os.path.dirname(__file__), 'simple-validator-api-production'))

try:
    import app
    print("✅ simple-validator-api-production imports successfully")
    print(f"✅ Production mode: {app.PRODUCTION_MODE}")
    print(f"✅ Environment: {app.ENVIRONMENT}")
except Exception as e:
    print(f"❌ Error importing simple-validator-api-production: {e}")
    sys.exit(1)
