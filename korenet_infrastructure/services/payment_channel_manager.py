# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
Payment Channel Manager - Round 17 Feature 1.
Multi-channel payment routing (mobile, web, POS, API).
"""
from __future__ import annotations
from korenet_infrastructure.services.scaffold_persistence import ScaffoldPersistedDict, ScaffoldPersistedRecords
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

class Channel(Enum):
    MOBILE = "MOBILE"
    WEB = "WEB"
    POS = "POS"
    API = "API"
    USSD = "USSD"
    BRANCH = "BRANCH"

class ChannelStatus(Enum):
    ACTIVE = "ACTIVE"
    MAINTENANCE = "MAINTENANCE"
    DISABLED = "DISABLED"

@dataclass
class ChannelConfig:
    channel_id: str = field(default_factory=lambda: f"CHN-{uuid.uuid4().hex[:10]}")
    channel: Channel = Channel.API
    name: str = ""
    status: ChannelStatus = ChannelStatus.ACTIVE
    max_amount_zar: float = 1000000.0
    min_amount_zar: float = 1.0
    allowed_rails: List[str] = field(default_factory=lambda: ["EFT", "PAYSHAP", "RTGS"])
    transaction_count: int = 0
    total_amount_zar: float = 0.0
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"channel_id": self.channel_id, "channel": self.channel.value, "name": self.name, "status": self.status.value, "max_amount_zar": self.max_amount_zar, "min_amount_zar": self.min_amount_zar, "allowed_rails": self.allowed_rails, "transaction_count": self.transaction_count, "total_amount_zar": round(self.total_amount_zar, 2), "created_at": self.created_at}

@dataclass
class ChannelTransaction:
    txn_id: str = field(default_factory=lambda: f"CTX-{uuid.uuid4().hex[:10]}")
    channel_id: str = ""
    channel: Channel = Channel.API
    amount_zar: float = 0.0
    rail: str = ""
    kore_id: str = ""
    status: str = "NOT_EVIDENCED"
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    def to_dict(self) -> Dict[str, Any]:
        return {"txn_id": self.txn_id, "channel": self.channel.value, "amount_zar": round(self.amount_zar, 2), "rail": self.rail, "kore_id": self.kore_id, "status": self.status, "created_at": self.created_at}

class PaymentChannelManager:
    """Multi-channel payment routing."""
    def __init__(self) -> None:
        self._channels: Dict[str, ChannelConfig] = {}
        self._transactions: List[ChannelTransaction] = []
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def create_channel(self, channel: str, name: str = "", max_amount_zar: float = 1000000.0, min_amount_zar: float = 1.0, allowed_rails: Optional[List[str]] = None) -> ChannelConfig:
        ch = Channel(channel)
        config = ChannelConfig(channel=ch, name=name or ch.value, max_amount_zar=max_amount_zar, min_amount_zar=min_amount_zar, allowed_rails=allowed_rails or ["EFT", "PAYSHAP", "RTGS"])
        self._channels[config.channel_id] = config
        return config

    def route_payment(self, channel_id: str, amount_zar: float, preferred_rail: str = "") -> ChannelTransaction:
        if channel_id not in self._channels: raise ValueError(f"Channel {channel_id} not found")
        ch = self._channels[channel_id]
        if ch.status != ChannelStatus.ACTIVE: raise ValueError(f"Channel is {ch.status.value}")
        if amount_zar < ch.min_amount_zar or amount_zar > ch.max_amount_zar:
            raise ValueError(f"Amount R{amount_zar} outside channel limits [{ch.min_amount_zar}, {ch.max_amount_zar}]")
        rail = preferred_rail if preferred_rail in ch.allowed_rails else ch.allowed_rails[0]
        txn = ChannelTransaction(channel_id=channel_id, channel=ch.channel, amount_zar=amount_zar, rail=rail, kore_id=f"KID-CHN-{uuid.uuid4().hex[:8]}")
        ch.transaction_count += 1
        ch.total_amount_zar += amount_zar
        self._transactions.append(txn)
        return txn

    def update_channel(self, channel_id: str, status: Optional[str] = None, max_amount_zar: Optional[float] = None) -> ChannelConfig:
        if channel_id not in self._channels: raise ValueError(f"Channel {channel_id} not found")
        ch = self._channels[channel_id]
        if status: ch.status = ChannelStatus(status)
        if max_amount_zar is not None: ch.max_amount_zar = max_amount_zar
        return ch

    def get_channel(self, channel_id: str) -> Optional[ChannelConfig]:
        return self._channels.get(channel_id)

    def list_channels(self, status: Optional[str] = None) -> List[ChannelConfig]:
        channels = list(self._channels.values())
        if status:
            try:
                s = ChannelStatus(status)
                channels = [c for c in channels if c.status == s]
            except ValueError: pass
        return channels

    def list_transactions(self, channel_id: Optional[str] = None, limit: int = 100) -> List[ChannelTransaction]:
        txns = self._transactions
        if channel_id: txns = [t for t in txns if t.channel_id == channel_id]
        return txns[-limit:]

    def get_dashboard(self) -> Dict[str, Any]:
        all_ch = list(self._channels.values())
        return {"total_channels": len(all_ch), "active": sum(1 for c in all_ch if c.status == ChannelStatus.ACTIVE), "total_transactions": len(self._transactions), "total_amount_zar": round(sum(c.total_amount_zar for c in all_ch), 2), "channel_breakdown": {c.channel.value: c.transaction_count for c in all_ch}, "initialized_at": self._initialized_at}
