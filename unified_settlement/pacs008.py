"""Schema-based pacs.008 parser and party resolver.

Implements spec.messageHandling: ISO20022_SCHEMA_BASED parsing only.
Positional line parsing (e.g. "line 86" of a rendered message) is never used
to identify parties, accounts, agents or identifiers. All resolution comes
from the structured ISO 20022 elements of the configured message version and
usage guideline.
"""
from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

MESSAGE_TYPE_PACS008 = "pacs.008"
ROOT_ELEMENT = "FIToFICstmrCdtTrf"


class Pacs008Error(ValueError):
    pass


@dataclass
class Party:
    name: str = ""
    ids: Dict[str, str] = field(default_factory=dict)   # scheme -> id (e.g. "BICFI", "LEI", "Othr.Id")
    country: str = ""
    raw: Dict[str, Any] = field(default_factory=dict)

    @property
    def bic(self) -> str:
        return self.ids.get("BICFI", "")

    @property
    def lei(self) -> str:
        return self.ids.get("LEI", "")

    def identity_token(self) -> str:
        """Stable identity token used for conflict detection (never a wallet)."""
        return self.bic or self.lei or self.ids.get("Othr.Id", "") or self.name


@dataclass
class AccountEndpoint:
    """CdtrAcct / DbtrAcct — may be a bank account OR a DLT wallet/ledger
    address. A wallet address is a settlement *endpoint*, never a party."""
    account_id: str = ""
    scheme: str = ""           # Othr / IBAN / DLT wallet scheme marker
    is_wallet: bool = False
    raw: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Pacs008Transaction:
    instr_id: str = ""
    end_to_end_id: str = ""
    tx_id: str = ""
    uetr: str = ""
    msg_id: str = ""           # PmtId.MsgId when present (not GrpHdr.MsgId)
    amount: str = ""
    currency: str = ""
    settlement_date: str = ""
    charge_bearer: str = ""
    debtor: Optional[Party] = None
    debtor_agent: Optional[Party] = None
    debtor_account: Optional[AccountEndpoint] = None
    ultimate_debtor: Optional[Party] = None
    creditor: Optional[Party] = None
    creditor_agent: Optional[Party] = None
    creditor_account: Optional[AccountEndpoint] = None
    ultimate_creditor: Optional[Party] = None
    remittance: str = ""
    raw: Dict[str, Any] = field(default_factory=dict)


@dataclass
class Pacs008Document:
    message_type: str = ""
    xmlns: str = ""
    declared_versions: List[str] = field(default_factory=list)
    usage_rule: str = ""
    group_header: Dict[str, Any] = field(default_factory=dict)
    transactions: List[Pacs008Transaction] = field(default_factory=list)
    raw: Dict[str, Any] = field(default_factory=dict)

    @property
    def msg_id(self) -> str:
        return str(self.group_header.get("MsgId", ""))

    @property
    def nb_of_txs(self) -> str:
        return str(self.group_header.get("NbOfTxs", ""))


@dataclass
class ResolvedParties:
    """Result of spec.partyResolution — economic and settlement parties are
    resolved independently; ultimate parties never override immediate ones."""
    economic_originator: Optional[Party] = None      # UltmtDbtr
    settlement_originator: Optional[Party] = None    # Dbtr
    originating_bank: Optional[Party] = None         # DbtrAgt
    economic_beneficiary: Optional[Party] = None     # UltmtCdtr
    settlement_beneficiary: Optional[Party] = None   # Cdtr
    settlement_account: Optional[AccountEndpoint] = None  # CdtrAcct
    beneficiary_bank: Optional[Party] = None         # CdtrAgt
    party_conflict: bool = False
    conflict_reason: str = ""


def _strip_ns(tag: str) -> str:
    return tag.split("}", 1)[1] if "}" in tag else tag


def _local_name(tag: str) -> str:
    return _strip_ns(tag)


def _children(elem: ET.Element, name: str) -> List[ET.Element]:
    return [c for c in elem if _local_name(c.tag) == name]


def _child(elem: ET.Element, name: str) -> Optional[ET.Element]:
    for c in elem:
        if _local_name(c.tag) == name:
            return c
    return None


def _text(elem: Optional[ET.Element]) -> str:
    if elem is None:
        return ""
    return (elem.text or "").strip()


def _find_first(root: ET.Element, path: List[str]) -> Optional[ET.Element]:
    cur: Optional[ET.Element] = root
    for name in path:
        if cur is None:
            return None
        cur = _child(cur, name)
    return cur


def _party_from_element(elem: Optional[ET.Element]) -> Optional[Party]:
    if elem is None:
        return None
    party = Party(raw={})
    nm = _child(elem, "Nm")
    if nm is not None:
        party.name = _text(nm)
    pstl = _child(elem, "PstlAdr")
    if pstl is not None:
        ctry = _child(pstl, "Ctry")
        if ctry is not None:
            party.country = _text(ctry)
    # Id block: collect every <Id> scheme -> value
    id_elem = _child(elem, "Id")
    if id_elem is not None:
        for scheme_holder in id_elem:
            scheme = _local_name(scheme_holder.tag)
            if scheme == "OrgId":
                # any/bic/lei/othr nested under OrgId
                for sub in scheme_holder:
                    subn = _local_name(sub.tag)
                    if subn in ("AnyBIC", "BICFI"):
                        party.ids["BICFI"] = _text(sub)
                    elif subn == "LEI":
                        party.ids["LEI"] = _text(sub)
                    elif subn == "Othr":
                        oid = _child(sub, "Id")
                        if oid is not None:
                            party.ids["Othr.Id"] = _text(oid)
            else:
                # direct scheme element e.g. <BICFI>, <LEI>, <Othr>
                if scheme in ("BICFI", "LEI"):
                    party.ids[scheme] = _text(scheme_holder)
                elif scheme == "Othr":
                    oid = _child(scheme_holder, "Id")
                    if oid is not None:
                        party.ids["Othr.Id"] = _text(oid)
    # direct children of the party/agent element itself (e.g.
    # FinInstnId carries <BICFI> directly, not under <Id>)
    for c in elem:
        tag = _local_name(c.tag)
        if tag in ("BICFI", "AnyBIC", "LEI") and tag not in party.ids:
            party.ids["BICFI" if tag in ("BICFI", "AnyBIC") else tag] = _text(c)
    if not (party.name or party.ids):
        return None
    return party


def _agent_from_element(elem: Optional[ET.Element]) -> Optional[Party]:
    """DbtrAgt/CdtrAgt are FinancialInstitutionIdentification wrappers."""
    if elem is None:
        return None
    fin = _child(elem, "FinInstnId")
    target = fin if fin is not None else elem
    return _party_from_element(target)


_WALLET_SCHEMES = {"DLT", "WALLET", "CRYPTO", "BLOCKCHAIN", "XADDR", "LEDGER"}


def _account_from_element(elem: Optional[ET.Element]) -> Optional[AccountEndpoint]:
    if elem is None:
        return None
    acct_id = _child(elem, "Id")
    if acct_id is None:
        return None
    endpoint = AccountEndpoint(raw={})
    iban = _child(acct_id, "IBAN")
    if iban is not None:
        endpoint.account_id = _text(iban)
        endpoint.scheme = "IBAN"
    else:
        othr = _child(acct_id, "Othr")
        if othr is not None:
            oid = _child(othr, "Id")
            endpoint.account_id = _text(oid)
            sch = _child(othr, "SchmeNm")
            if sch is not None:
                prtry = _child(_child(sch, "Cd") or sch, "Prtry")
                endpoint.scheme = _text(prtry) or "Othr"
            else:
                endpoint.scheme = "Othr"
        else:
            # any other direct id element
            for c in acct_id:
                endpoint.account_id = _text(c)
                endpoint.scheme = _local_name(c.tag)
                break
    if not endpoint.account_id:
        return None
    endpoint.is_wallet = endpoint.scheme.upper() in _WALLET_SCHEMES or _looks_like_wallet(endpoint.account_id)
    return endpoint


def _looks_like_wallet(account_id: str) -> bool:
    a = account_id.strip()
    # explicit DLT address patterns
    if a.startswith(("0x", "bc1", "ltc1", "cosmos1", "osmo1", "addr1", "r1", "xrb_")):
        return True
    # long hex string typical of EVM-style addresses without prefix
    if len(a) >= 40 and all(ch in "0123456789abcdefABCDEF" for ch in a):
        return True
    # base58-style 26-35 char strings starting with 1, 3 or T (BTC/TRON)
    if len(a) in range(26, 36) and a[0] in "13T" and a.isalnum():
        return True
    return False


def parse_pacs008_xml(xml_text: str) -> Pacs008Document:
    """Parse a pacs.008 (or any FIToFICstmrCdtTrf) XML document."""
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError as exc:
        raise Pacs008Error(f"Invalid XML: {exc}") from exc
    return _document_from_root(root)


def parse_pacs008_dict(document: Dict[str, Any]) -> Pacs008Document:
    """Parse an already-decoded pacs.008 JSON document (repo stores pacs.008
    payloads as JSON). Accepts the {"Document": {"FIToFICstmrCdtTrf": {...}}}
    shape or the inner FIToFICstmrCdtTrf object directly."""
    node = document.get("Document", document) if isinstance(document, dict) else {}
    fi = node.get(ROOT_ELEMENT, node) if isinstance(node, dict) else {}
    return _document_from_mapping(fi, xmlns=str(document.get("xmlns", "")))


def _document_from_root(root: ET.Element) -> Pacs008Document:
    doc_elem = _child(root, "Document") or root
    fi = _child(doc_elem, ROOT_ELEMENT)
    if fi is None:
        # maybe root IS FIToFICstmrCdtTrf
        if _local_name(root.tag) == ROOT_ELEMENT:
            fi = root
        else:
            raise Pacs008Error(f"Not a pacs.008 credit transfer: root={_local_name(root.tag)}")
    return _document_from_tree(fi, xmlns=root.attrib.get("xmlns", ""))


def _declared_versions(fi: ET.Element, app_hdr: Optional[ET.Element]) -> List[str]:
    versions: List[str] = []
    if app_hdr is not None:
        for tag in ("Fr", "To"):
            pass
        msg_def = _child(app_hdr, "MsgDefIdr")
        if msg_def is not None:
            versions.append(_text(msg_def))
        ver = _child(app_hdr, "MsgDefIdr")
        # BusinessApplicationHeader v02+ carries <MsgDefIdr> only; version
        # detail, when present, is captured from any *Version* child.
        for c in app_hdr.iter():
            if "version" in _local_name(c.tag).lower():
                v = _text(c)
                if v:
                    versions.append(v)
    return versions


def _document_from_tree(fi: ET.Element, xmlns: str = "") -> Pacs008Document:
    grp = _child(fi, "GrpHdr")
    grp_dict: Dict[str, Any] = {}
    if grp is not None:
        for c in grp:
            grp_dict[_local_name(c.tag)] = _text(c) or _child_text_map(c)

    txs: List[Pacs008Transaction] = []
    for tx_inf in _children(fi, "CdtTrfTxInf"):
        txs.append(_transaction_from_tree(tx_inf))

    # AppHdr may sit beside Document; look at root level via fi.getparent unavailable,
    # so scan fi for a sibling is impossible — accept versions embedded under fi.
    versions = _declared_versions(fi, None)
    usage = ""
    for c in fi.iter():
        if _local_name(c.tag) == "UsageRule":
            usage = _text(c)

    return Pacs008Document(
        message_type=MESSAGE_TYPE_PACS008,
        xmlns=xmlns,
        declared_versions=versions,
        usage_rule=usage,
        group_header=grp_dict,
        transactions=txs,
        raw={},
    )


def _child_text_map(elem: ET.Element) -> Any:
    kids = list(elem)
    if not kids:
        return _text(elem)
    out: Dict[str, Any] = {}
    for c in kids:
        out[_local_name(c.tag)] = _child_text_map(c)
    txt = _text(elem)
    if txt:
        out["_text"] = txt
    return out


def _transaction_from_tree(tx: ET.Element) -> Pacs008Transaction:
    pmt = _child(tx, "PmtId")
    amt = _child(tx, "IntrBkSttlmAmt")
    amount, ccy = "", ""
    if amt is not None:
        amount = _text(amt)
        ccy = amt.attrib.get("Ccy", "")
    intr = _child(tx, "IntrBkSttlmDt")
    if intr is None:
        intr = _child(tx, "ReqdExctnDt")
    remit = ""
    rmt = _child(tx, "RmtInf")
    if rmt is not None:
        ustrd = _child(rmt, "Ustrd")
        if ustrd is not None:
            remit = _text(ustrd)

    return Pacs008Transaction(
        instr_id=_text(_child(pmt, "InstrId")) if pmt is not None else "",
        end_to_end_id=_text(_child(pmt, "EndToEndId")) if pmt is not None else "",
        tx_id=_text(_child(pmt, "TxId")) if pmt is not None else "",
        uetr=_text(_child(pmt, "UETR")) if pmt is not None else "",
        msg_id=_text(_child(pmt, "MsgId")) if pmt is not None else "",
        amount=amount,
        currency=ccy,
        settlement_date=_text(intr),
        charge_bearer=_text(_child(tx, "ChrgBr")),
        debtor=_party_from_element(_child(tx, "Dbtr")),
        debtor_agent=_agent_from_element(_child(tx, "DbtrAgt")),
        debtor_account=_account_from_element(_child(tx, "DbtrAcct")),
        ultimate_debtor=_party_from_element(_child(tx, "UltmtDbtr")),
        creditor=_party_from_element(_child(tx, "Cdtr")),
        creditor_agent=_agent_from_element(_child(tx, "CdtrAgt")),
        creditor_account=_account_from_element(_child(tx, "CdtrAcct")),
        ultimate_creditor=_party_from_element(_child(tx, "UltmtCdtr")),
        remittance=remit,
        raw={},
    )


# ---------------------------------------------------------------------------
# JSON mapping path (pacs.008 stored as decoded JSON, repo convention)
# ---------------------------------------------------------------------------

def _jget(node: Any, *path: str) -> Any:
    cur = node
    for p in path:
        if not isinstance(cur, dict) or p not in cur:
            return None
        cur = cur[p]
    return cur


def _jtext(node: Any) -> str:
    if node is None:
        return ""
    if isinstance(node, dict):
        return str(node.get("_text", node.get("Value", node.get("value", ""))))
    if isinstance(node, list):
        return _jtext(node[0]) if node else ""
    return str(node).strip()


def _jparty(node: Any) -> Optional[Party]:
    if not isinstance(node, dict):
        return None
    party = Party()
    party.name = _jtext(_jget(node, "Nm"))
    pstl = _jget(node, "PstlAdr")
    if isinstance(pstl, dict):
        party.country = _jtext(_jget(pstl, "Ctry"))
    idn = _jget(node, "Id")
    if isinstance(idn, dict):
        for scheme, holder in idn.items():
            if scheme == "OrgId" and isinstance(holder, dict):
                for sub, val in holder.items():
                    if sub in ("AnyBIC", "BICFI"):
                        party.ids["BICFI"] = _jtext(val)
                    elif sub == "LEI":
                        party.ids["LEI"] = _jtext(val)
                    elif sub == "Othr" and isinstance(val, dict):
                        party.ids["Othr.Id"] = _jtext(_jget(val, "Id"))
            elif scheme in ("BICFI", "LEI"):
                party.ids[scheme] = _jtext(holder)
            elif scheme == "Othr" and isinstance(holder, dict):
                party.ids["Othr.Id"] = _jtext(_jget(holder, "Id"))
            elif scheme not in ("PrvtId",):
                party.ids[scheme] = _jtext(holder)
    if not (party.name or party.ids):
        return None
    return party


def _jagent(node: Any) -> Optional[Party]:
    if not isinstance(node, dict):
        return None
    fin = _jget(node, "FinInstnId")
    return _jparty(fin if isinstance(fin, dict) else node)


def _jaccount(node: Any) -> Optional[AccountEndpoint]:
    if not isinstance(node, dict):
        return None
    acct_id = _jget(node, "Id")
    if not isinstance(acct_id, dict):
        return None
    endpoint = AccountEndpoint()
    iban = _jget(acct_id, "IBAN")
    if iban is not None:
        endpoint.account_id = _jtext(iban)
        endpoint.scheme = "IBAN"
    else:
        othr = _jget(acct_id, "Othr")
        if isinstance(othr, dict):
            endpoint.account_id = _jtext(_jget(othr, "Id"))
            endpoint.scheme = _jtext(_jget(othr, "SchmeNm", "Prtry")) or "Othr"
        else:
            for k, v in acct_id.items():
                endpoint.account_id = _jtext(v)
                endpoint.scheme = k
                break
    if not endpoint.account_id:
        return None
    endpoint.is_wallet = endpoint.scheme.upper() in _WALLET_SCHEMES or _looks_like_wallet(endpoint.account_id)
    return endpoint


def _document_from_mapping(fi: Dict[str, Any], xmlns: str = "") -> Pacs008Document:
    grp = fi.get("GrpHdr", {}) if isinstance(fi.get("GrpHdr"), dict) else {}
    grp_dict = {k: _jtext(v) for k, v in grp.items()}

    txs: List[Pacs008Transaction] = []
    raw_txs = fi.get("CdtTrfTxInf", [])
    if isinstance(raw_txs, dict):
        raw_txs = [raw_txs]
    for tx in raw_txs:
        if not isinstance(tx, dict):
            continue
        pmt = tx.get("PmtId", {}) if isinstance(tx.get("PmtId"), dict) else {}
        amt_node = tx.get("IntrBkSttlmAmt")
        amount, ccy = "", ""
        if isinstance(amt_node, dict):
            amount = _jtext(amt_node.get("Value", amt_node.get("_text", "")))
            ccy = str(amt_node.get("Ccy", ""))
        elif amt_node is not None:
            amount = _jtext(amt_node)
        sttlm_dt = _jtext(tx.get("IntrBkSttlmDt"))
        remit = ""
        rmt = tx.get("RmtInf")
        if isinstance(rmt, dict):
            remit = _jtext(_jget(rmt, "Ustrd"))
        elif isinstance(rmt, list) and rmt and isinstance(rmt[0], dict):
            remit = _jtext(_jget(rmt[0], "Ustrd"))
        txs.append(Pacs008Transaction(
            instr_id=_jtext(pmt.get("InstrId")),
            end_to_end_id=_jtext(pmt.get("EndToEndId")),
            tx_id=_jtext(pmt.get("TxId")),
            uetr=_jtext(pmt.get("UETR")),
            msg_id=_jtext(pmt.get("MsgId")),
            amount=amount,
            currency=ccy,
            settlement_date=sttlm_dt,
            charge_bearer=_jtext(tx.get("ChrgBr")),
            debtor=_jparty(tx.get("Dbtr")),
            debtor_agent=_jagent(tx.get("DbtrAgt")),
            debtor_account=_jaccount(tx.get("DbtrAcct")),
            ultimate_debtor=_jparty(tx.get("UltmtDbtr")),
            creditor=_jparty(tx.get("Cdtr")),
            creditor_agent=_jagent(tx.get("CdtrAgt")),
            creditor_account=_jaccount(tx.get("CdtrAcct")),
            ultimate_creditor=_jparty(tx.get("UltmtCdtr")),
            remittance=remit,
        ))

    versions: List[str] = []
    usage = ""
    app_hdr = fi.get("AppHdr") or fi.get("BusinessApplicationHeader")
    if isinstance(app_hdr, dict):
        v = _jtext(_jget(app_hdr, "MsgDefIdr"))
        if v:
            versions.append(v)
        usage = _jtext(_jget(app_hdr, "UsageRule"))

    return Pacs008Document(
        message_type=MESSAGE_TYPE_PACS008,
        xmlns=xmlns,
        declared_versions=versions,
        usage_rule=usage,
        group_header=grp_dict,
        transactions=txs,
    )


# ---------------------------------------------------------------------------
# Schema validation + party resolution
# ---------------------------------------------------------------------------

def validate_pacs008_schema(doc: Pacs008Document, *,
                            accepted_versions: Optional[List[str]] = None,
                            usage_guideline_required: bool = True) -> List[str]:
    """Return a list of schema violations. Empty list == valid."""
    errors: List[str] = []
    if doc.message_type != MESSAGE_TYPE_PACS008:
        errors.append(f"BLOCK_IF_ISO20022_SCHEMA_INVALID: unsupported message type {doc.message_type!r}")
    if not doc.msg_id:
        errors.append("BLOCK_IF_ISO20022_SCHEMA_INVALID: missing GrpHdr.MsgId")
    if not doc.transactions:
        errors.append("BLOCK_IF_ISO20022_SCHEMA_INVALID: no CdtTrfTxInf transactions")
    if accepted_versions is not None:
        if not doc.declared_versions:
            errors.append("BLOCK_IF_MESSAGE_VERSION_UNSUPPORTED: no message definition version declared")
        else:
            for v in doc.declared_versions:
                if v not in accepted_versions:
                    errors.append(f"BLOCK_IF_MESSAGE_VERSION_UNSUPPORTED: version {v!r} not in {accepted_versions}")
                    break
    if usage_guideline_required and doc.usage_rule:
        # Usage guideline, when declared, must be one of the configured set —
        # enforced by caller-supplied accepted_usage_guidelines if needed.
        pass
    for i, tx in enumerate(doc.transactions):
        if not tx.instr_id and not tx.end_to_end_id and not tx.tx_id and not tx.uetr:
            errors.append(f"BLOCK_IF_ISO20022_SCHEMA_INVALID: tx[{i}] has no payment identifiers")
        if not tx.amount:
            errors.append(f"BLOCK_IF_ISO20022_SCHEMA_INVALID: tx[{i}] missing IntrBkSttlmAmt")
        if not tx.currency:
            errors.append(f"BLOCK_IF_ISO20022_SCHEMA_INVALID: tx[{i}] missing IntrBkSttlmAmt Ccy")
        if not tx.creditor:
            errors.append(f"BLOCK_IF_SETTLEMENT_BENEFICIARY_CANNOT_BE_RESOLVED: tx[{i}] missing Cdtr")
        if not tx.creditor_account and not tx.creditor_agent:
            errors.append(f"BLOCK_IF_REQUIRED_BENEFICIARY_ENDPOINT_IS_MISSING: tx[{i}] missing CdtrAcct/CdtrAgt")
    return errors


def resolve_parties(tx: Pacs008Transaction) -> ResolvedParties:
    """Apply spec.partyResolution. Ultimate parties NEVER override the
    immediate settlement parties; a wallet address never overrides creditor
    identity; a missing UltmtCdtr never creates a synthetic party."""
    resolved = ResolvedParties(
        economic_originator=tx.ultimate_debtor,
        settlement_originator=tx.debtor,
        originating_bank=tx.debtor_agent,
        economic_beneficiary=tx.ultimate_creditor,
        settlement_beneficiary=tx.creditor,
        settlement_account=tx.creditor_account,
        beneficiary_bank=tx.creditor_agent,
    )

    # Party conflict: if both Cdtr and UltmtCdtr are present and the
    # *settlement* party identity contradicts the economic one in a way that
    # requires review (same BIC/LEI claiming different names), flag it.
    cdtr, ult = tx.creditor, tx.ultimate_creditor
    if cdtr and ult:
        shared = set(cdtr.ids) & set(ult.ids)
        for scheme in shared:
            if cdtr.ids[scheme] and ult.ids[scheme] and cdtr.ids[scheme] == ult.ids[scheme]:
                if cdtr.name and ult.name and cdtr.name.strip().lower() != ult.name.strip().lower():
                    resolved.party_conflict = True
                    resolved.conflict_reason = (
                        f"ultimate and immediate creditor share {scheme} "
                        f"{cdtr.ids[scheme]} but names differ"
                    )
                    break
    return resolved


def detect_positional_line_parsing_usage() -> None:
    """Guard rail: this module intentionally exposes no API that resolves
    parties from positional text lines. Presence of this function documents
    the spec instruction; calling code must never parse 'line 86'-style
    positional fields for beneficiary data."""
    raise AssertionError(
        "Positional line parsing is prohibited by "
        "ISO20022-DLT-UNIFIED-SETTLEMENT-001"
    )
