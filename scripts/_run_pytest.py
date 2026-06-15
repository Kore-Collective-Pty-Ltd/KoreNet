import pytest
import sys

if __name__ == "__main__":
    # run pytest programmatically
    ret = pytest.main(["-q"])
    print("pytest exit code:", ret)
    sys.exit(ret)
