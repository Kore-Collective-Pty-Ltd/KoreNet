"""
Pytest configuration file for KoreNet tests.

This file ensures that the ops_commands module and other local modules
can be imported when running tests with pytest from the repository root.
"""

import os
import sys

# Get the repository root directory (parent of tests/)
repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))

# Clear any pre-imported ops_commands to avoid name collisions
for key in list(sys.modules.keys()):
    if key == 'ops_commands' or key.startswith('ops_commands.'):
        del sys.modules[key]

# Add the repository root to sys.path so ops_commands can be imported
# This must happen at module load time, before pytest imports test modules
if repo_root not in sys.path:
    sys.path.insert(0, repo_root)

# Import pytest after path setup
import pytest


@pytest.fixture(autouse=True)
def add_repo_root_to_path():
    """Fixture to ensure repo root is in path during test execution."""
    if repo_root not in sys.path:
        sys.path.insert(0, repo_root)
    yield
