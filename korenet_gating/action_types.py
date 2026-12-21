"""
Canonical Action Types for KoreNet Gating
Single source of truth for action type definitions.
"""

from enum import Enum
from typing import Set


class ActionType(str, Enum):
    """Canonical action types requiring gate authorization"""
    POST_LEDGER = "POST_LEDGER"
    RELEASE_TO_BENEFICIARY = "RELEASE_TO_BENEFICIARY"
    SETTLE = "SETTLE"
    RESEND = "RESEND"
    KRPT_FIRE = "KRPT_FIRE"
    DISSOLVE = "DISSOLVE"
    WIPE = "WIPE"
    NET = "NET"
    REBALANCE = "REBALANCE"
    VAULT_UNLOCK = "VAULT_UNLOCK"
    TREASURY_TRANSFER = "TREASURY_TRANSFER"
    ESCROW_RELEASE = "ESCROW_RELEASE"
    BRIDGE_TRANSFER = "BRIDGE_TRANSFER"
    SWIFT_SEND = "SWIFT_SEND"
    MT103_SEND = "MT103_SEND"
    MT910_CONFIRM = "MT910_CONFIRM"
    GENESIS_EXECUTE = "GENESIS_EXECUTE"


class Tier(str, Enum):
    """Tier classification for action authorization"""
    A = "A"  # Highest risk - always requires human ACK
    B = "B"  # High value - may require ACK based on amount
    C = "C"  # Standard operations - auto-allowed
    D = "D"  # Low risk - always allowed
    AUTO = "AUTO"  # Let Sentinel determine tier


class Decision(str, Enum):
    """Gate authorization decision"""
    ALLOW = "ALLOW"
    DENY = "DENY"
    REQUIRE_ACK = "REQUIRE_ACK"


# Tier A actions - always require human ACK
TIER_A_ACTIONS: Set[str] = {
    ActionType.DISSOLVE,
    ActionType.WIPE,
    ActionType.VAULT_UNLOCK,
    ActionType.TREASURY_TRANSFER,
}

# Tier B actions - high value, may require ACK based on amount
TIER_B_ACTIONS: Set[str] = {
    ActionType.RELEASE_TO_BENEFICIARY,
    ActionType.ESCROW_RELEASE,
    ActionType.BRIDGE_TRANSFER,
}

# Tier C actions - standard operations
TIER_C_ACTIONS: Set[str] = {
    ActionType.POST_LEDGER,
    ActionType.SETTLE,
    ActionType.RESEND,
    ActionType.SWIFT_SEND,
    ActionType.MT103_SEND,
    ActionType.MT910_CONFIRM,
    ActionType.KRPT_FIRE,
}

# Tier D actions - low risk
TIER_D_ACTIONS: Set[str] = {
    ActionType.NET,
    ActionType.REBALANCE,
    ActionType.GENESIS_EXECUTE,
}

# Destructive actions that require LICK_MODE=FULL
DESTRUCTIVE_ACTIONS: Set[str] = {
    ActionType.DISSOLVE,
    ActionType.WIPE,
    ActionType.NET,
    ActionType.REBALANCE,
}

# Actions that can trigger KRPT autonomous execution
KRPT_FIREABLE_ACTIONS: Set[str] = {
    ActionType.KRPT_FIRE,
    ActionType.RELEASE_TO_BENEFICIARY,
    ActionType.SETTLE,
    ActionType.TREASURY_TRANSFER,
}

# HTTP headers for gate tokens
HEADER_DECISION_TOKEN = "X-Gate-Decision-Token"
HEADER_ACK_TOKEN = "X-Gate-Ack-Token"
HEADER_INTENT_HASH = "X-Gate-Intent-Hash"
HEADER_CALLER_SERVICE = "X-Gate-Caller-Service"
