"""
Root-level pytest configuration file for KoreNet tests.

This file ensures that the ops_commands module and other local modules
can be imported when running tests with pytest from the repository root.

This file is loaded by pytest before any test modules are imported.
"""

import os
import sys

# Get the repository root directory
repo_root = os.path.dirname(os.path.abspath(__file__))

# Add the repository root to sys.path so ops_commands can be imported
# This must happen at module load time, before pytest imports test modules
if repo_root not in sys.path:
    sys.path.insert(0, repo_root)
