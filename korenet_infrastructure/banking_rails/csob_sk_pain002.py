"""
pain.002 payment status report parser for the ČSOB Slovakia channel.

A `pain.002` is the bank's verdict on a payment file KoreNet sent. It is the
only thing that turns "we uploaded a file" into "the bank accepted it".

Parsing is strict and fail-closed:

- An unrecognised status code raises rather than being treated as success.
  A silent default to "accepted" on an unknown code is how a rejected payment
  gets reported as settled.
- ``RJCT`` always wins over any other status present in the document.
- Reason codes and free text are carried through verbatim so the rejection can
  be actioned without re-reading the raw file.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from defusedxml import ElementTree as SafeET

from .base import PaymentStatus


class Pain002ParseError(ValueError):
    """The document is not a readable pain.002 status report."""


#: ISO 20022 external payment transaction status codes -> KoreNet status.
#: Deliberately explicit: anything absent from this map is refused.
_STATUS_MAP: Dict[str, PaymentStatus] = {
    "ACTC": PaymentStatus.ACKNOWLEDGED,  # accepted technical validation
    "ACCP": PaymentStatus.ACKNOWLEDGED,  # accepted customer profile
    "ACWC": PaymentStatus.ACKNOWLEDGED,  # accepted with change
    "ACSP": PaymentStatus.PROCESSING,  # accepted, settlement in process
    "ACSC": PaymentStatus.SETTLED,  # accepted, settlement completed
    "ACCC": PaymentStatus.SETTLED,  # accepted, credit posted
    "PDNG": PaymentStatus.PROCESSING,  # pending
    "PART": PaymentStatus.PROCESSING,  # partially accepted - inspect per tx
    "RCVD": PaymentStatus.SUBMITTED,  # received, not yet processed
    "RJCT": PaymentStatus.REJECTED,  # rejected
    "CANC": PaymentStatus.CANCELLED,  # cancelled
}

#: Statuses that mean at least one instruction did not go through.
_FAILED = {PaymentStatus.REJECTED, PaymentStatus.CANCELLED}


def _local(tag: str) -> str:
    return tag.rsplit("}", 1)[-1]


def _find(node: Any, *path: str) -> Optional[Any]:
    current = node
    for want in path:
        if current is None:
            return None
        current = next((c for c in current if _local(c.tag) == want), None)
    return current


def _find_all(node: Any, want: str) -> List[Any]:
    return [c for c in node if _local(c.tag) == want]


def _text(node: Optional[Any]) -> str:
    return (node.text or "").strip() if node is not None else ""


def _map_status(code: str, where: str) -> PaymentStatus:
    resolved = _STATUS_MAP.get(code.upper())
    if resolved is None:
        raise Pain002ParseError(
            f"unrecognised status code {code!r} in {where}; refusing to guess "
            "whether the bank accepted this payment"
        )
    return resolved


def _reason(node: Any) -> tuple[str, str]:
    """(code, additional info) from a StsRsnInf block, if present."""
    info = _find(node, "StsRsnInf")
    if info is None:
        return "", ""
    code = _text(_find(info, "Rsn", "Cd")) or _text(_find(info, "Rsn", "Prtry"))
    return code, _text(_find(info, "AddtlInf"))


@dataclass
class TransactionStatus:
    """The bank's verdict on one instruction."""

    end_to_end_id: str
    status: PaymentStatus
    raw_status: str
    reason_code: str = ""
    reason_info: str = ""
    uetr: str = ""

    @property
    def accepted(self) -> bool:
        return self.status not in _FAILED

    def to_dict(self) -> Dict[str, Any]:
        return {
            "endToEndId": self.end_to_end_id,
            "status": self.status.value,
            "rawStatus": self.raw_status,
            "reasonCode": self.reason_code,
            "reasonInfo": self.reason_info,
            "uetr": self.uetr,
            "accepted": self.accepted,
        }


@dataclass
class Pain002Report:
    """A parsed payment status report."""

    message_id: str
    original_message_id: str
    group_status: PaymentStatus
    raw_group_status: str
    reason_code: str = ""
    reason_info: str = ""
    transactions: List[TransactionStatus] = field(default_factory=list)

    @property
    def rejected(self) -> bool:
        """True if the group or any instruction was rejected."""
        return self.group_status in _FAILED or any(
            not t.accepted for t in self.transactions
        )

    def for_end_to_end_id(self, end_to_end_id: str) -> Optional[TransactionStatus]:
        return next(
            (t for t in self.transactions if t.end_to_end_id == end_to_end_id), None
        )

    def to_dict(self) -> Dict[str, Any]:
        return {
            "messageId": self.message_id,
            "originalMessageId": self.original_message_id,
            "groupStatus": self.group_status.value,
            "rawGroupStatus": self.raw_group_status,
            "reasonCode": self.reason_code,
            "reasonInfo": self.reason_info,
            "rejected": self.rejected,
            "transactions": [t.to_dict() for t in self.transactions],
        }


def parse_pain002(payload: bytes | str) -> Pain002Report:
    """
    Parse one pain.002 status report.

    Raises :class:`Pain002ParseError` on malformed XML, a missing group status,
    or any status code not in the explicit map.
    """
    if isinstance(payload, (bytes, bytearray)):
        payload = payload.decode("utf-8", "replace")
    try:
        root = SafeET.fromstring(payload)
    except Exception as exc:
        raise Pain002ParseError(f"not well-formed XML: {exc}") from exc

    report_node = _find(root, "CstmrPmtStsRpt")
    if report_node is None:
        report_node = root if _local(root.tag) == "CstmrPmtStsRpt" else None
    if report_node is None:
        raise Pain002ParseError("no CstmrPmtStsRpt element found")

    group = _find(report_node, "OrgnlGrpInfAndSts")
    if group is None:
        raise Pain002ParseError("no OrgnlGrpInfAndSts element found")

    raw_group_status = _text(_find(group, "GrpSts"))
    if not raw_group_status:
        raise Pain002ParseError(
            "status report carries no GrpSts; the bank's verdict is unknown "
            "and must not be assumed"
        )
    group_reason_code, group_reason_info = _reason(group)

    transactions: List[TransactionStatus] = []
    for payment_info in _find_all(report_node, "OrgnlPmtInfAndSts"):
        for tx in _find_all(payment_info, "TxInfAndSts"):
            raw_status = _text(_find(tx, "TxSts")) or raw_group_status
            code, info = _reason(tx)
            transactions.append(
                TransactionStatus(
                    end_to_end_id=_text(_find(tx, "OrgnlEndToEndId")),
                    status=_map_status(raw_status, "TxInfAndSts"),
                    raw_status=raw_status.upper(),
                    reason_code=code,
                    reason_info=info,
                    uetr=_text(_find(tx, "OrgnlUETR")),
                )
            )

    return Pain002Report(
        message_id=_text(_find(report_node, "GrpHdr", "MsgId")),
        original_message_id=_text(_find(group, "OrgnlMsgId")),
        group_status=_map_status(raw_group_status, "OrgnlGrpInfAndSts"),
        raw_group_status=raw_group_status.upper(),
        reason_code=group_reason_code,
        reason_info=group_reason_info,
        transactions=transactions,
    )
