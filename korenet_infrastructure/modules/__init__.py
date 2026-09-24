"""KoreNet ecosystem module genesis package (PR-5).

Real, fail-closed genesis orchestrators for each institutional module in the
Kore Nation ecosystem:

    - ACB    : African Central Bank (monetary policy, 54 member-bank
               supervision, reserve requirements).
    - AFRA   : African Free Trade Area Authority (corridor licensing,
               regulatory harmonization, consumer protection).
    - IFICH  : Financial & Information Clearing House (neutral truth engine;
               clearing, netting, notarisation, settlement finality).
    - LIFE   : Asset Lifecycle registry (instrument lifecycle state machine
               for every ecosystem product token).

Plus the cross-cutting ProductActivationLauncher, which activates every
deployed ecosystem product (AFRI / FUX / HELP / KoreCoin / KoreSilver /
KoreSovereign / KoreBond / KoreUBI / KoreCard / KoreDAO / KoreTimelock / PMIR
/ M1 / M2) against IFICH clearing, AFRA corridor licensing, and ACB
supervision — then writes the product-activation evidence pack.

The composite EcosystemModuleGenesisOrchestrator chains ACB → AFRA → IFICH →
LIFE → ProductActivationLauncher, emits a single LICK-signed proof pack, and
is wired into the master orchestrator as Phase 5.

All modules are REAL: each step either succeeds and records cryptographic
proof (hash-chained postings, deterministic state root, HMAC-SHA256 LICK
signature) or raises. No narrative placeholders.
"""

from ._base import (
    IS_REAL_IMPLEMENTATION,
    BaseModuleOrchestrator,
    ModuleGenesisResult,
    canonical_json,
    lick_sign,
    resolve_lick_hmac_key,
)
from .acb import ACBGenesisOrchestrator
from .afra import AFRAGenesisOrchestrator
from .ecosystem_genesis import EcosystemModuleGenesisOrchestrator
from .ifich import IFICHGenesisOrchestrator
from .life import LIFEGenesisOrchestrator
from .product_activation_launcher import ProductActivationLauncher

__all__ = [
    "IS_REAL_IMPLEMENTATION",
    "BaseModuleOrchestrator",
    "ModuleGenesisResult",
    "canonical_json",
    "lick_sign",
    "resolve_lick_hmac_key",
    "ACBGenesisOrchestrator",
    "AFRAGenesisOrchestrator",
    "IFICHGenesisOrchestrator",
    "LIFEGenesisOrchestrator",
    "ProductActivationLauncher",
    "EcosystemModuleGenesisOrchestrator",
]
