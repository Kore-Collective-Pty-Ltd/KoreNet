"""KoreOne chip — GlobalPlatform / ISO 7816 personalization script generator.

Turns a validated ``Chip`` snapshot into a deterministic, ordered **personalization
script** the card bureau / chip programmer executes against the secure element. The
script is standards-based:

  * **GlobalPlatform 2.3** card & Security Domain management (SELECT ISD,
    INITIALIZE UPDATE / EXTERNAL AUTHENTICATE for an SCP03 secure channel, INSTALL
    [for install and make-selectable], PUT KEY, STORE DATA).
  * **ISO/IEC 7816-4** APDUs and **BER-TLV** data objects for STORE DATA payloads.

Security invariants baked into the output:
  * STORE DATA only ever carries **tokens and hashes** — never a clear PAN, raw PII
    or a raw biometric sample (those never exist in the snapshot).
  * PUT KEY steps reference **HSM-resident keys by Key Check Value (KCV)**; no key
    material is ever emitted into the script. The bureau HSM injects the actual key
    bytes under the SCP03 session using the referenced key; this generator only
    tells it *which* key and lets it verify with the KCV.
  * The script is inert data: executing it is a physical bureau operation, not a
    KoreNet state change.
"""

from __future__ import annotations

from typing import Any, Dict, List, Mapping

__all__ = ["ApduError", "build_personalization_script", "ber_tlv"]

# ISO 7816 / GlobalPlatform instruction bytes (CLA 80/84 = GP proprietary).
_INS = {
    "SELECT": "00A40400",
    "INITIALIZE_UPDATE": "8050",
    "EXTERNAL_AUTHENTICATE": "8482",
    "INSTALL": "80E6",
    "LOAD": "80E8",
    "PUT_KEY": "80D8",
    "STORE_DATA": "80E2",
    "SET_STATUS": "80F0",
}

# BER-TLV tags used in KoreOne STORE DATA payloads (proprietary 0xDFxx range +
# some ISO 7816 / ICAO tags for the passport applet).
_TAG = {
    # payment
    "cardId": "DF01", "scheme": "DF02", "network": "DF03", "token": "DF04",
    "bin": "DF05", "last4": "DF06", "expiry": "DF07", "currency": "DF08",
    "emvKernelVersion": "DF09",
    # kore_id
    "koreId": "DF10", "identityHash": "DF11", "assuranceLevel": "DF12", "issuer": "DF13",
    # medical_aid
    "schemeName": "DF20", "planCode": "DF21", "membershipToken": "DF22",
    "dependentCode": "DF23", "bloodType": "DF24", "allergiesHash": "DF25",
    "emergencyContactHash": "DF26",
    # passport (ICAO-style)
    "ldsVersion": "DF30", "issuingState": "DF31", "documentNumberToken": "DF32",
    "sodHash": "DF33", "mrzHash": "DF34", "dataGroupHash": "DF35",
    # biometric
    "templateId": "DF40", "modality": "DF41", "format": "DF42", "templateHash": "DF43",
    # esim
    "eid": "DF50", "iccidToken": "DF51", "mno": "DF52", "profileState": "DF53",
    "activationCodeHash": "DF54",
    # security
    "kcv": "DF60", "keyReference": "DF61", "keyPurpose": "DF62",
}


# appletType -> the key the snapshot stores its normalized data under.
_DATA_KEY = {
    "payment": "payment", "kore_id": "koreIdentity", "medical_aid": "medicalAid",
    "passport": "passport", "biometric": "biometrics", "esim": "euicc",
}


class ApduError(Exception):
    """Raised when a personalization script cannot be built (fail-closed)."""


def _hex(s: str) -> str:
    return s.encode("utf-8").hex().upper()


def ber_tlv(tag: str, value_hex: str) -> str:
    """Encode a single BER-TLV (tag + length + value). Value is a hex string."""
    if len(value_hex) % 2 != 0:
        raise ApduError(f"odd-length value for tag {tag}")
    length = len(value_hex) // 2
    if length < 0x80:
        len_hex = f"{length:02X}"
    elif length < 0x100:
        len_hex = f"81{length:02X}"
    elif length < 0x10000:
        len_hex = f"82{length:04X}"
    else:  # pragma: no cover - values are always small (tokens/hashes)
        raise ApduError("value too long for BER-TLV")
    return f"{tag}{len_hex}{value_hex}"


def _tlv_str(field: str, value: Any) -> str:
    tag = _TAG.get(field)
    if tag is None:  # pragma: no cover - defensive
        raise ApduError(f"no TLV tag mapping for field '{field}'")
    return ber_tlv(tag, _hex(str(value)))


def _store_data(aid: str, tlvs: List[str]) -> Dict[str, Any]:
    body = "".join(tlvs)
    # P1 = 0x80 (last block, BER-TLV), P2 = block number 0.
    apdu = f"{_INS['STORE_DATA']}8000{len(body)//2:02X}{body}"
    return {
        "phase": "personalize", "name": f"STORE DATA -> {aid}",
        "apdu": apdu, "aid": aid,
        "description": "Load personalization data objects (BER-TLV). Tokens/hashes only — "
                       "no clear PAN, PII or raw biometrics.",
    }


def _select(aid: str, what: str) -> Dict[str, Any]:
    return {
        "phase": "select", "name": f"SELECT {what}",
        "apdu": f"{_INS['SELECT']}{len(aid)//2:02X}{aid}", "aid": aid,
        "description": f"Select {what} by AID.",
    }


def _payment_tlvs(d: Mapping[str, Any]) -> List[str]:
    tlvs = [
        _tlv_str("cardId", d["cardId"]), _tlv_str("scheme", d["scheme"]),
        _tlv_str("network", d["network"]), _tlv_str("token", d["token"]),
        _tlv_str("bin", d["bin"]), _tlv_str("last4", d["last4"]),
        _tlv_str("currency", d["currency"]),
    ]
    if d.get("expiryMonth") and d.get("expiryYear"):
        tlvs.append(_tlv_str("expiry", f"{int(d['expiryYear']):04d}{int(d['expiryMonth']):02d}"))
    if d.get("emvKernelVersion"):
        tlvs.append(_tlv_str("emvKernelVersion", d["emvKernelVersion"]))
    return tlvs


def _put_key_steps(aid: str, hsm: Mapping[str, Any]) -> List[Dict[str, Any]]:
    steps = []
    for i, k in enumerate(hsm.get("keys", []), start=1):
        kcv = str(k.get("kcv", "")).strip()
        if not kcv:
            raise ApduError(f"payment HSM key '{k.get('purpose')}' has no KCV; refusing to emit PUT KEY")
        tlvs = [
            _tlv_str("keyReference", k["keyReference"]),
            _tlv_str("keyPurpose", k["purpose"]),
            ber_tlv(_TAG["kcv"], kcv if all(c in "0123456789ABCDEFabcdef" for c in kcv) else _hex(kcv)),
        ]
        body = "".join(tlvs)
        steps.append({
            "phase": "put-key", "name": f"PUT KEY [{k['purpose']}] -> {aid}",
            # P1 = 0x00 (new key), P2 = key version / slot index.
            "apdu": f"{_INS['PUT_KEY']}00{i:02X}{len(body)//2:02X}{body}", "aid": aid,
            "description": "Reference an HSM-resident EMV/card key by KCV. The bureau HSM "
                           "injects the actual key bytes under the SCP03 session; no key "
                           "material appears in this script.",
        })
    return steps


def _applet_data(applet: Mapping[str, Any]) -> Dict[str, Any]:
    at = applet["appletType"]
    key = _DATA_KEY.get(at)
    if key is None or key not in applet:
        raise ApduError(f"applet {applet.get('aid')} has no data for type '{at}'")
    return applet[key]


def _applet_tlvs(applet: Mapping[str, Any]) -> List[str]:
    at = applet["appletType"]
    d = _applet_data(applet)
    if at == "payment":
        return _payment_tlvs(d)
    if at == "kore_id":
        tlvs = [_tlv_str("koreId", d["koreId"]), _tlv_str("assuranceLevel", d["assuranceLevel"]),
                _tlv_str("issuer", d["issuer"])]
        if d.get("identityHash"):
            tlvs.append(ber_tlv(_TAG["identityHash"], d["identityHash"]))
        return tlvs
    if at == "medical_aid":
        tlvs = [_tlv_str("schemeName", d["schemeName"]), _tlv_str("planCode", d["planCode"]),
                _tlv_str("membershipToken", d["membershipToken"])]
        if d.get("dependentCode"):
            tlvs.append(_tlv_str("dependentCode", d["dependentCode"]))
        em = d.get("emergency") or {}
        if em.get("bloodType"):
            tlvs.append(_tlv_str("bloodType", em["bloodType"]))
        if em.get("allergiesHash"):
            tlvs.append(ber_tlv(_TAG["allergiesHash"], em["allergiesHash"]))
        if em.get("emergencyContactHash"):
            tlvs.append(ber_tlv(_TAG["emergencyContactHash"], em["emergencyContactHash"]))
        return tlvs
    if at == "passport":
        tlvs = [_tlv_str("ldsVersion", d["ldsVersion"]), _tlv_str("issuingState", d["issuingState"]),
                _tlv_str("documentNumberToken", d["documentNumberToken"]),
                ber_tlv(_TAG["sodHash"], d["sodHash"])]
        if d.get("mrzHash"):
            tlvs.append(ber_tlv(_TAG["mrzHash"], d["mrzHash"]))
        for dg in d.get("dataGroups", []):
            tlvs.append(ber_tlv(_TAG["dataGroupHash"], _hex(dg["dg"]) + dg["hash"]))
        return tlvs
    if at == "biometric":
        tlvs = []
        for t in d.get("templates", []):
            tlvs.append(_tlv_str("templateId", t["templateId"]))
            tlvs.append(_tlv_str("modality", t["modality"]))
            tlvs.append(_tlv_str("format", t["format"]))
            tlvs.append(ber_tlv(_TAG["templateHash"], t["templateHash"]))
        return tlvs
    if at == "esim":
        tlvs = [_tlv_str("eid", d["eid"])]
        for p in d.get("profiles", []):
            tlvs.append(_tlv_str("iccidToken", p["iccidToken"]))
            tlvs.append(_tlv_str("mno", p["mno"]))
            tlvs.append(_tlv_str("profileState", p["state"]))
            if p.get("activationCodeHash"):
                tlvs.append(ber_tlv(_TAG["activationCodeHash"], p["activationCodeHash"]))
        return tlvs
    raise ApduError(f"no TLV mapping for appletType '{at}'")  # pragma: no cover


def build_personalization_script(snapshot: Mapping[str, Any]) -> Dict[str, Any]:
    """Build the ordered GlobalPlatform personalization script for a chip snapshot."""
    chip_id = snapshot.get("chipId")
    if not chip_id:
        raise ApduError("snapshot has no chipId")
    applets = snapshot.get("applets") or []
    if not applets:
        raise ApduError("cannot personalize a chip with no applets")

    isd_aid = "A000000151000000"  # GlobalPlatform Issuer Security Domain default AID
    steps: List[Dict[str, Any]] = []

    # 1. Open an SCP03 secure channel to the Issuer Security Domain.
    steps.append(_select(isd_aid, "Issuer Security Domain (ISD)"))
    steps.append({
        "phase": "secure-channel", "name": "INITIALIZE UPDATE",
        "apdu": f"{_INS['INITIALIZE_UPDATE']}000008<host-challenge:8>", "aid": isd_aid,
        "description": "Begin an SCP03 mutual authentication (host challenge). "
                       "Session keys derive from the ISD static keys held in the bureau HSM.",
    })
    steps.append({
        "phase": "secure-channel", "name": "EXTERNAL AUTHENTICATE",
        "apdu": f"{_INS['EXTERNAL_AUTHENTICATE']}3300<host-cryptogram:8>+<C-MAC:8>", "aid": isd_aid,
        "description": "Complete SCP03; security level = C-DECRYPTION + C-MAC. All subsequent "
                       "APDUs are encrypted + MACed.",
    })

    # 2. Security Domains (per authority: payment/gov/mno/medical/biometric).
    for sd in snapshot.get("securityDomains") or []:
        steps.append({
            "phase": "install-sd", "name": f"INSTALL [SD {sd['sdId']}]",
            "apdu": f"{_INS['INSTALL']}0C00<install-for-install+sd:{sd['aid']}>", "aid": sd["aid"],
            "description": f"Instantiate the {sd['role']} Security Domain (AID {sd['aid']}). "
                           f"Its keys ({sd.get('keyReference') or 'HSM-referenced'}) are injected "
                           f"by the bureau HSM, never present in this script.",
        })

    # 3. Per applet: INSTALL (make selectable) -> SELECT -> PUT KEY (payment) -> STORE DATA.
    for applet in sorted(applets, key=lambda a: a["aid"]):
        aid = applet["aid"]
        at = applet["appletType"]
        steps.append({
            "phase": "install-applet", "name": f"INSTALL [{at}] {aid}",
            "apdu": f"{_INS['INSTALL']}0C00<install-for-install+make-selectable:{aid}>", "aid": aid,
            "description": f"Install and make the {at} applet selectable under SD "
                           f"'{applet['securityDomain']}'.",
        })
        steps.append(_select(aid, f"{at} applet"))
        if at == "payment":
            pay = _applet_data(applet)
            if pay.get("hsm"):
                steps.extend(_put_key_steps(aid, pay["hsm"]))
        steps.append(_store_data(aid, _applet_tlvs(applet)))

    # 4. Lock the card / OP_READY -> SECURED.
    steps.append({
        "phase": "finalize", "name": "SET STATUS (card = SECURED)",
        "apdu": f"{_INS['SET_STATUS']}80{'0F'}03<isd-aid>", "aid": isd_aid,
        "description": "Transition the card life-cycle to SECURED. Post-issuance changes then "
                       "require an authenticated SCP03 session.",
    })

    return {
        "chipId": chip_id,
        "standard": "GlobalPlatform 2.3 / ISO-7816-4 / BER-TLV",
        "secureChannel": "SCP03 (AES-128, C-DEC + C-MAC)",
        "keyInjection": "HSM-referenced (PUT KEY by KCV; no key material in script)",
        "stepCount": len(steps),
        "steps": steps,
        "notes": [
            "Placeholders in angle brackets (e.g. <host-challenge:8>) are filled by the "
            "bureau terminal / HSM at execution time.",
            "STORE DATA payloads contain only tokens and SHA-256 hashes.",
            "This document is inert data; executing it is a physical bureau operation.",
        ],
    }
