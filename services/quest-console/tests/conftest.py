import os
import sys

_here = os.path.dirname(__file__)
for p in (os.path.join(_here, ".."), os.path.join(_here, "..", "..", "shared")):
    p = os.path.abspath(p)
    if p not in sys.path:
        sys.path.insert(0, p)
