"""conftest for korenet-omega777 tests — adds package to sys.path."""

import sys
from pathlib import Path

# Add the korenet-omega777 directory to path so tests can import services directly
sys.path.insert(0, str(Path(__file__).parent.parent))
