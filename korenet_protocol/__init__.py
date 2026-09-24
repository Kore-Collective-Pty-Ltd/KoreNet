"""KoreNet Protocol — shared primitives for all execute_*.py scripts.

Canonical home for the GFO 777-Operation Protocol and its backward-compatible
slice aliases (GFO_16/25/50/100/150). Every execution script should import
from this module so the protocol is locked-in, single-source-of-truth,
production sovereign, no stubs.
"""

from korenet_protocol.gfo_777 import (
    GFO_16_OPERATIONS,
    GFO_19_OPERATIONS,
    GFO_25_OPERATIONS,
    GFO_33_OPERATIONS,
    GFO_50_OPERATIONS,
    GFO_100_OPERATIONS,
    GFO_150_OPERATIONS,
    GFO_777_OPERATIONS,
    execute_gfo_777_protocol,
)

__all__ = [
    "GFO_16_OPERATIONS",
    "GFO_19_OPERATIONS",
    "GFO_25_OPERATIONS",
    "GFO_33_OPERATIONS",
    "GFO_50_OPERATIONS",
    "GFO_100_OPERATIONS",
    "GFO_150_OPERATIONS",
    "GFO_777_OPERATIONS",
    "execute_gfo_777_protocol",
]
