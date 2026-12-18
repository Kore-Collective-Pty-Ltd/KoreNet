"""Quantum Sovereign Global System Launcher — KoreNet full sovereign stack orchestrator."""

__version__ = "7.7.7"

from .root_trust_init import (  # noqa: F401
    IS_REAL_IMPLEMENTATION,
    RootTrustError,
    RootTrustEvidence,
    ensure_key_material,
    initialise as initialise_root_trust,
)
