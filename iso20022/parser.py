from __future__ import annotations

from typing import Any, Dict
import json
import xml.etree.ElementTree as ET


class ISO20022ParseError(ValueError):
    pass


def parse_xml_message(xml_text: str) -> Dict[str, Any]:
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        raise ISO20022ParseError(f"Invalid XML: {exc}") from exc

    return _element_to_dict(root)


def extract_payment_summary(document: Dict[str, Any]) -> Dict[str, Any]:
    grp_hdr = _deep_get(document, ["Document", "FIToFICstmrCdtTrf", "GrpHdr"], default={})
    tx = _deep_get(document, ["Document", "FIToFICstmrCdtTrf", "CdtTrfTxInf"], default={})

    amount = _deep_get(tx, ["IntrBkSttlmAmt", "_text"], default="0")
    currency = _deep_get(tx, ["IntrBkSttlmAmt", "Ccy"], default="")

    return {
        "messageId": grp_hdr.get("MsgId", ""),
        "creationDateTime": grp_hdr.get("CreDtTm", ""),
        "numberOfTransactions": grp_hdr.get("NbOfTxs", ""),
        "interbankSettlementAmount": amount,
        "currency": currency,
        "uetr": _deep_get(tx, ["PmtId", "UETR"], default=""),
        "instructionId": _deep_get(tx, ["PmtId", "InstrId"], default=""),
        "endToEndId": _deep_get(tx, ["PmtId", "EndToEndId"], default=""),
    }


def to_canonical_json(data: Dict[str, Any]) -> str:
    return json.dumps(data, sort_keys=True, separators=(",", ":"))


def _element_to_dict(node: ET.Element) -> Dict[str, Any]:
    result: Dict[str, Any] = {}

    for key, value in node.attrib.items():
        result[key] = value

    children = list(node)
    if children:
        grouped: Dict[str, Any] = {}
        for child in children:
            key = _strip_ns(child.tag)
            val = _element_to_dict(child)
            if key in grouped:
                if not isinstance(grouped[key], list):
                    grouped[key] = [grouped[key]]
                grouped[key].append(val)
            else:
                grouped[key] = val
        result.update(grouped)

    text = (node.text or "").strip()
    if text:
        if result:
            result["_text"] = text
        else:
            return text  # type: ignore[return-value]

    return {_strip_ns(node.tag): result} if result and _strip_ns(node.tag) != "Document" else result


def _deep_get(payload: Dict[str, Any], path: list[str], default: Any) -> Any:
    cur: Any = payload
    for part in path:
        if isinstance(cur, dict) and part in cur:
            cur = cur[part]
        else:
            return default
    return cur


def _strip_ns(tag: str) -> str:
    if "}" in tag:
        return tag.split("}", 1)[1]
    return tag
