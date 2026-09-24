"""
Blockchain ↔ SWIFT Integration Platform

This module provides the core components for integrating blockchain transactions
with SWIFT banking networks through ISO20022 messaging standards.

Components:
- TXIDUETRMapper: Maps blockchain transaction IDs to SWIFT UETRs
- JSONToISO20022Mapper: Transforms JSON data to ISO20022 format
- BridgeRelayMonitor: Monitors health and performance of bridge relay nodes
"""

from .bridge_relay_monitor import BridgeRelayMonitor
from .json_iso_mapper import JSONToISO20022Mapper
from .txid_uetr_mapper import TXIDUETRMapper

__all__ = ["TXIDUETRMapper", "JSONToISO20022Mapper", "BridgeRelayMonitor"]
__version__ = "1.0.0"
