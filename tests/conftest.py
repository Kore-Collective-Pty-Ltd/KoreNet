import os
import sys
import pytest


@pytest.fixture(autouse=True)
def add_repo_root_to_path():
    repo = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
    if repo not in sys.path:
        sys.path.insert(0, repo)
    yield
