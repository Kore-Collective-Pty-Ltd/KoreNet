"""KoreOne chip domain — event-sourced multi-application secure element.

A ``Chip`` aggregate is the fold of an immutable event stream. It models a
GlobalPlatform card carrying isolated ISO/IEC 7816 applets:

  * ``payment``     — KoreOne Black card (aligns with korecard-issuing: network
    token / BIN / last-4 only, never the clear PAN) + HSM-resident EMV keys.
  * ``medical_aid`` — health-scheme membership (tokenized number, hashed dependents).
  * ``kore_id``     — KoreID sovereign identity credential (reference + identity hash).
  * ``passport``    — ICAO Doc 9303 ePassport (data-group hashes + SOD hash).
  * ``biometric``   — CBEFF templates (ISO/IEC 19794), match-on-card preferred.
  * ``esim``        — GSMA eUICC profiles (tokenized ICCID, optional biometric gating).

Lifecycle:  PROVISIONING -> ACTIVE <-> SUSPENDED -> REVOKED | TERMINATED.
Applet state:  INSTALLED -> SELECTABLE -> PERSONALIZED, plus BLOCKED / LOCKED.

Fail-closed: every invalid value or transition RAISES ``ChipError``. No raw PII,
no clear PAN, no raw biometric samples ever enter an event.
"""

from __future__ import annotations

import enum
import re
import secrets
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Mapping, Optional, Tuple

__all__ = [
    "ChipError", "ChipStatus", "AppletState", "AppletType",
    "validate_applet", "DomainEvent",
    "ChipProvisioned", "SecurityDomainAdded", "AppletInstalled", "AppletPersonalized",
    "AppletBlocked", "AppletUnblocked", "PaymentKeyBound", "AccessControlSet",
    "ChipActivated", "ChipSuspended", "ChipResumed", "ChipRevoked", "ChipTerminated",
    "ChipAttested", "EsimProfileEnabled", "EsimProfileDisabled", "Chip",
]

SOURCE = "koreone-chip"
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
_AID = re.compile(r"^[0-9A-F]{10,32}$")
_CHIP_ID = re.compile(r"^(?:KORE-)?CHIP-[0-9A-F]{16}$")
_KORE_ID = re.compile(r"^KORE-ID-[0-9A-Z]{12}$")
_CARD_ID = re.compile(r"^(?:KORE-)?CRD-[0-9A-Za-z]{4,24}$")
_EID = re.compile(r"^[0-9]{32}$")
_ISO3 = re.compile(r"^[A-Z]{3}$")


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _iso(dt: datetime) -> str:
    return dt.isoformat()


class ChipError(Exception):
    """Raised on any invalid chip / applet transition or value (fail-closed)."""


class ChipStatus(str, enum.Enum):
    PROVISIONING = "provisioning"
    ACTIVE = "active"
    SUSPENDED = "suspended"
    REVOKED = "revoked"
    TERMINATED = "terminated"


class AppletState(str, enum.Enum):
    INSTALLED = "installed"
    SELECTABLE = "selectable"
    PERSONALIZED = "personalized"
    BLOCKED = "blocked"
    LOCKED = "locked"


class AppletType(str, enum.Enum):
    PAYMENT = "payment"
    MEDICAL_AID = "medical_aid"
    KORE_ID = "kore_id"
    PASSPORT = "passport"
    BIOMETRIC = "biometric"
    ESIM = "esim"


def new_chip_id() -> str:
    return f"CHIP-{secrets.token_hex(8).upper()}"


# --------------------------------------------------------------------------- applet validation

def _require(cond: bool, msg: str) -> None:
    if not cond:
        raise ChipError(msg)


def _sha256(v: Any, name: str) -> str:
    s = str(v or "").strip().lower()
    _require(bool(_SHA256.match(s)), f"{name} must be a 64-char lowercase-hex SHA-256")
    return s


def _opt_sha256(v: Any, name: str) -> Optional[str]:
    if v is None or str(v).strip() == "":
        return None
    return _sha256(v, name)


def _validate_payment(d: Mapping[str, Any]) -> Dict[str, Any]:
    card_id = str(d.get("cardId", "")).strip()
    _require(bool(_CARD_ID.match(card_id)), "payment.cardId must match CRD-<4-24 alnum> (legacy KORE-CRD- accepted)")
    scheme = str(d.get("scheme", "")).strip()
    _require(scheme in ("KOREONE-BLACK-VIRTUAL", "KOREONE-BLACK-PHYSICAL", "KOREONE-CLASSIC"),
             "payment.scheme invalid")
    network = str(d.get("network", "")).strip().lower()
    _require(network in ("visa", "mastercard", "korenet"), "payment.network invalid")
    token = str(d.get("token", "")).strip()
    _require(len(token) >= 32, "payment.token (network token) must be >= 32 chars; PAN is never stored")
    bin_ = str(d.get("bin", "")).strip()
    _require(bin_.isdigit() and 6 <= len(bin_) <= 8, "payment.bin must be 6-8 digits")
    last4 = str(d.get("last4", "")).strip()
    _require(last4.isdigit() and len(last4) == 4, "payment.last4 must be 4 digits")
    currency = str(d.get("currency", "")).strip().upper()
    _require(bool(re.match(r"^[A-Z]{3}$", currency)), "payment.currency must be ISO-4217 alpha-3")
    out: Dict[str, Any] = {
        "cardId": card_id, "scheme": scheme, "network": network, "token": token,
        "bin": bin_, "last4": last4, "currency": currency,
    }
    if d.get("expiryMonth") is not None:
        m = int(d["expiryMonth"])
        _require(1 <= m <= 12, "payment.expiryMonth 1-12")
        out["expiryMonth"] = m
    if d.get("expiryYear") is not None:
        y = int(d["expiryYear"])
        _require(2024 <= y <= 2099, "payment.expiryYear 2024-2099")
        out["expiryYear"] = y
    if d.get("emvKernelVersion"):
        out["emvKernelVersion"] = str(d["emvKernelVersion"])[:16]
    # HSM key references, if already bound at install time (also settable later).
    if d.get("hsm"):
        out["hsm"] = _validate_payment_hsm(d["hsm"])
    return out


def _validate_payment_hsm(d: Mapping[str, Any]) -> Dict[str, Any]:
    keys = d.get("keys")
    _require(isinstance(keys, list) and len(keys) >= 1, "payment.hsm.keys must be a non-empty list")
    out_keys = []
    for k in keys:
        ref = str(k.get("keyReference", "")).strip()
        _require(bool(ref), "payment.hsm.keys[].keyReference required")
        purpose = str(k.get("purpose", "")).strip()
        _require(bool(purpose), "payment.hsm.keys[].purpose required")
        out_keys.append({
            "keyReference": ref, "purpose": purpose,
            "algorithm": str(k.get("algorithm", "")).strip(),
            "keyType": str(k.get("keyType", "")).strip(),
            "kcv": str(k.get("kcv", "")).strip().upper(),
            "mode": str(k.get("mode", "")).strip() or "hsm",
        })
    return {"keys": out_keys}


def _validate_medical(d: Mapping[str, Any]) -> Dict[str, Any]:
    scheme_name = str(d.get("schemeName", "")).strip()
    _require(bool(scheme_name), "medicalAid.schemeName required")
    plan_code = str(d.get("planCode", "")).strip()
    _require(bool(plan_code), "medicalAid.planCode required")
    membership = str(d.get("membershipToken", "")).strip()
    _require(len(membership) >= 16, "medicalAid.membershipToken must be a token (>=16 chars), not a raw number")
    out: Dict[str, Any] = {
        "schemeName": scheme_name[:64], "planCode": plan_code[:32], "membershipToken": membership,
    }
    if d.get("dependentCode"):
        out["dependentCode"] = str(d["dependentCode"])[:8]
    bens = d.get("beneficiaryHashes") or []
    _require(isinstance(bens, list), "medicalAid.beneficiaryHashes must be a list")
    out["beneficiaryHashes"] = [_sha256(b, "beneficiaryHash") for b in bens]
    em = d.get("emergency")
    if em:
        eo: Dict[str, Any] = {}
        if em.get("bloodType"):
            _require(em["bloodType"] in ("A+","A-","B+","B-","AB+","AB-","O+","O-","UNKNOWN"),
                     "medicalAid.emergency.bloodType invalid")
            eo["bloodType"] = em["bloodType"]
        if em.get("organDonor") is not None:
            eo["organDonor"] = bool(em["organDonor"])
        ah = _opt_sha256(em.get("allergiesHash"), "allergiesHash")
        if ah:
            eo["allergiesHash"] = ah
        ch = _opt_sha256(em.get("emergencyContactHash"), "emergencyContactHash")
        if ch:
            eo["emergencyContactHash"] = ch
        out["emergency"] = eo
    for k in ("validFrom", "validTo"):
        if d.get(k):
            out[k] = str(d[k])
    return out


def _validate_kore_id(d: Mapping[str, Any]) -> Dict[str, Any]:
    kore_id = str(d.get("koreId", "")).strip()
    _require(bool(_KORE_ID.match(kore_id)), "koreIdentity.koreId must match KORE-ID-<12 alnum>")
    loa = str(d.get("assuranceLevel", "")).strip().upper()
    _require(loa in ("LOA1", "LOA2", "LOA3"), "koreIdentity.assuranceLevel must be LOA1/LOA2/LOA3")
    issuer = str(d.get("issuer", "")).strip()
    _require(bool(issuer), "koreIdentity.issuer required")
    out: Dict[str, Any] = {"koreId": kore_id, "assuranceLevel": loa, "issuer": issuer[:64]}
    ih = _opt_sha256(d.get("identityHash"), "identityHash")
    if ih:
        out["identityHash"] = ih
    for k in ("issuedAt", "expiresAt"):
        if d.get(k):
            out[k] = str(d[k])
    if d.get("revocationRef"):
        out["revocationRef"] = str(d["revocationRef"])[:128]
    return out


def _validate_passport(d: Mapping[str, Any]) -> Dict[str, Any]:
    lds = str(d.get("ldsVersion", "")).strip().upper()
    _require(lds in ("LDS1", "LDS2"), "passport.ldsVersion must be LDS1/LDS2")
    state = str(d.get("issuingState", "")).strip().upper()
    _require(bool(_ISO3.match(state)), "passport.issuingState must be ISO-3166 alpha-3")
    doc_token = str(d.get("documentNumberToken", "")).strip()
    _require(len(doc_token) >= 16, "passport.documentNumberToken must be a token (>=16 chars)")
    sod_hash = _sha256(d.get("sodHash"), "passport.sodHash")
    dgs = d.get("dataGroups") or []
    _require(isinstance(dgs, list) and len(dgs) >= 1, "passport.dataGroups must be a non-empty list")
    out_dgs = []
    for dg in dgs:
        tag = str(dg.get("dg", "")).strip().upper()
        _require(bool(re.match(r"^DG(1[0-6]|[1-9])$", tag)), f"passport.dataGroups[].dg invalid: {tag}")
        entry = {"dg": tag, "hash": _sha256(dg.get("hash"), f"{tag}.hash")}
        if dg.get("biometricRef"):
            entry["biometricRef"] = str(dg["biometricRef"])
        out_dgs.append(entry)
    out: Dict[str, Any] = {
        "ldsVersion": lds, "issuingState": state, "documentNumberToken": doc_token,
        "sodHash": sod_hash, "dataGroups": out_dgs,
    }
    if d.get("nationality"):
        nat = str(d["nationality"]).strip().upper()
        _require(bool(_ISO3.match(nat)), "passport.nationality must be ISO-3166 alpha-3")
        out["nationality"] = nat
    if d.get("documentType"):
        _require(d["documentType"] in ("P", "ID", "V"), "passport.documentType must be P/ID/V")
        out["documentType"] = d["documentType"]
    mh = _opt_sha256(d.get("mrzHash"), "passport.mrzHash")
    if mh:
        out["mrzHash"] = mh
    if d.get("expiryDate"):
        out["expiryDate"] = str(d["expiryDate"])
    if d.get("chipAuthentication") is not None:
        out["chipAuthentication"] = bool(d["chipAuthentication"])
    return out


def _validate_biometric(d: Mapping[str, Any]) -> Dict[str, Any]:
    _require(d.get("matchOnCard") is not None, "biometrics.matchOnCard required")
    templates = d.get("templates") or []
    _require(isinstance(templates, list) and len(templates) >= 1,
             "biometrics.templates must be a non-empty list")
    out_t = []
    seen = set()
    for t in templates:
        tid = str(t.get("templateId", "")).strip()
        _require(bool(tid), "biometrics.templates[].templateId required")
        _require(tid not in seen, f"duplicate biometric templateId {tid}")
        seen.add(tid)
        modality = str(t.get("modality", "")).strip().lower()
        _require(modality in ("face", "fingerprint", "iris", "voice", "palm"),
                 f"biometric modality invalid: {modality}")
        fmt = str(t.get("format", "")).strip().upper()
        _require(fmt in ("ISO_19794_2", "ISO_19794_4", "ISO_19794_5", "ISO_19794_6", "CBEFF"),
                 f"biometric format invalid: {fmt}")
        entry: Dict[str, Any] = {
            "templateId": tid[:64], "modality": modality, "format": fmt,
            "templateHash": _sha256(t.get("templateHash"), "templateHash"),
            "capturedAt": str(t.get("capturedAt") or _iso(utcnow())),
        }
        if t.get("cbeffHeader"):
            entry["cbeffHeader"] = str(t["cbeffHeader"])
        if t.get("quality") is not None:
            q = int(t["quality"])
            _require(0 <= q <= 100, "biometric quality 0-100")
            entry["quality"] = q
        out_t.append(entry)
    return {"matchOnCard": bool(d["matchOnCard"]), "templates": out_t}


def _validate_esim(d: Mapping[str, Any]) -> Dict[str, Any]:
    eid = str(d.get("eid", "")).strip()
    _require(bool(_EID.match(eid)), "euicc.eid must be 32 decimal digits")
    profiles = d.get("profiles") or []
    _require(isinstance(profiles, list) and len(profiles) >= 1, "euicc.profiles must be a non-empty list")
    out_p = []
    enabled = 0
    for p in profiles:
        iccid = str(p.get("iccidToken", "")).strip()
        _require(len(iccid) >= 16, "euicc.profiles[].iccidToken must be a token (>=16 chars)")
        ptype = str(p.get("profileType", "")).strip().lower()
        _require(ptype in ("provisioning", "operational", "test"), "euicc profileType invalid")
        state = str(p.get("state", "")).strip().lower()
        _require(state in ("disabled", "enabled", "deleted"), "euicc profile state invalid")
        if state == "enabled" and ptype == "operational":
            enabled += 1
        mno = str(p.get("mno", "")).strip()
        _require(bool(mno), "euicc.profiles[].mno required")
        entry: Dict[str, Any] = {
            "iccidToken": iccid, "profileType": ptype, "state": state, "mno": mno[:64],
        }
        if p.get("mccMnc"):
            mm = str(p["mccMnc"]).strip()
            _require(mm.isdigit() and 5 <= len(mm) <= 6, "euicc mccMnc must be 5-6 digits")
            entry["mccMnc"] = mm
        ach = _opt_sha256(p.get("activationCodeHash"), "activationCodeHash")
        if ach:
            entry["activationCodeHash"] = ach
        entry["installedAt"] = str(p.get("installedAt") or _iso(utcnow()))
        out_p.append(entry)
    _require(enabled <= 1, "at most one operational eSIM profile may be enabled")
    out: Dict[str, Any] = {"eid": eid, "profiles": out_p}
    if d.get("sgpVersion"):
        _require(d["sgpVersion"] in ("SGP.22", "SGP.02", "SGP.32"), "euicc.sgpVersion invalid")
        out["sgpVersion"] = d["sgpVersion"]
    bb = d.get("bioBinding")
    if bb:
        bo = {"required": bool(bb.get("required", False))}
        if bb.get("biometricTemplateId"):
            bo["biometricTemplateId"] = str(bb["biometricTemplateId"])
        out["bioBinding"] = bo
    return out


_VALIDATORS = {
    AppletType.PAYMENT: ("payment", _validate_payment),
    AppletType.MEDICAL_AID: ("medicalAid", _validate_medical),
    AppletType.KORE_ID: ("koreIdentity", _validate_kore_id),
    AppletType.PASSPORT: ("passport", _validate_passport),
    AppletType.BIOMETRIC: ("biometrics", _validate_biometric),
    AppletType.ESIM: ("euicc", _validate_esim),
}


def validate_applet(applet_type: str, data: Mapping[str, Any]) -> Tuple[str, Dict[str, Any]]:
    """Validate & normalize an applet payload. Returns (dataKey, normalizedData)."""
    try:
        at = AppletType(applet_type)
    except ValueError:
        raise ChipError(f"unknown appletType '{applet_type}'")
    key, fn = _VALIDATORS[at]
    return key, fn(data or {})


# --------------------------------------------------------------------------- events

@dataclass(frozen=True)
class DomainEvent:
    aggregate_id: str
    correlation_id: str
    event_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    occurred_at: datetime = field(default_factory=utcnow)

    @property
    def event_type(self) -> str:
        name = type(self).__name__
        snake = "".join(("_" + c.lower()) if c.isupper() else c for c in name).lstrip("_")
        return f"korenet.chip.{snake}.v1"

    def envelope(self) -> Dict[str, Any]:
        payload = {k: v for k, v in self.__dict__.items()
                   if k not in {"aggregate_id", "correlation_id", "event_id", "occurred_at"}}
        return {
            "$schema": "https://schemas.korenet.cloud/envelope/v1.json",
            "eventId": self.event_id, "eventType": self.event_type,
            "aggregateId": self.aggregate_id, "correlationId": self.correlation_id,
            "occurredAt": self.occurred_at.isoformat(), "source": SOURCE,
            "payload": payload,
        }


@dataclass(frozen=True)
class ChipProvisioned(DomainEvent):
    eid: str = ""
    serial_number: str = ""
    manufacturer: str = ""
    hardware_profile: str = "JAVACARD_3_1"
    kore_id: str = ""
    identity_hash: str = ""


@dataclass(frozen=True)
class SecurityDomainAdded(DomainEvent):
    sd_id: str = ""
    aid: str = ""
    role: str = ""
    key_reference: str = ""


@dataclass(frozen=True)
class AppletInstalled(DomainEvent):
    aid: str = ""
    applet_type: str = ""
    security_domain: str = ""
    data_key: str = ""
    data: Dict[str, Any] = field(default_factory=dict)
    auth: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class AppletPersonalized(DomainEvent):
    aid: str = ""
    data_key: str = ""
    data: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class AppletBlocked(DomainEvent):
    aid: str = ""
    reason: str = ""


@dataclass(frozen=True)
class AppletUnblocked(DomainEvent):
    aid: str = ""


@dataclass(frozen=True)
class PaymentKeyBound(DomainEvent):
    aid: str = ""
    hsm: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class AccessControlSet(DomainEvent):
    policy: Dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class ChipActivated(DomainEvent):
    pass


@dataclass(frozen=True)
class ChipSuspended(DomainEvent):
    reason: str = ""


@dataclass(frozen=True)
class ChipResumed(DomainEvent):
    pass


@dataclass(frozen=True)
class ChipRevoked(DomainEvent):
    reason: str = ""


@dataclass(frozen=True)
class ChipTerminated(DomainEvent):
    reason: str = ""
    runbook_id: str = ""


@dataclass(frozen=True)
class ChipAttested(DomainEvent):
    lick_anchor: str = ""
    algorithm: str = ""
    signature: str = ""
    certificate_chain_ref: str = ""
    payload_hash: str = ""
    signed_at: str = ""
    mode: str = ""


@dataclass(frozen=True)
class EsimProfileEnabled(DomainEvent):
    aid: str = ""
    iccid_token: str = ""


@dataclass(frozen=True)
class EsimProfileDisabled(DomainEvent):
    aid: str = ""
    iccid_token: str = ""


# --------------------------------------------------------------------------- Chip aggregate

@dataclass
class Chip:
    aggregate_id: str
    status: ChipStatus = ChipStatus.PROVISIONING
    eid: str = ""
    serial_number: str = ""
    manufacturer: str = ""
    hardware_profile: str = "JAVACARD_3_1"
    kore_id: str = ""
    identity_hash: str = ""
    security_domains: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    applets: Dict[str, Dict[str, Any]] = field(default_factory=dict)
    access_control: Dict[str, Any] = field(default_factory=dict)
    attestation: Optional[Dict[str, Any]] = None
    version: int = 0

    _HW = ("JAVACARD_3_1", "JAVACARD_3_0_5", "GP_2_3", "OTHER")

    # -- construction ------------------------------------------------------
    @classmethod
    def provision(cls, *, eid: str, kore_id: str, correlation_id: str,
                  serial_number: str = "", manufacturer: str = "",
                  hardware_profile: str = "JAVACARD_3_1", identity_hash: str = "",
                  aggregate_id: Optional[str] = None) -> "Tuple[Chip, ChipProvisioned]":
        _require(bool(_EID.match(str(eid).strip())), "eid must be 32 decimal digits")
        _require(bool(_KORE_ID.match(str(kore_id).strip())), "koreId must match KORE-ID-<12 alnum>")
        if hardware_profile not in cls._HW:
            raise ChipError(f"invalid hardwareProfile: {hardware_profile!r} (allowed: {cls._HW})")
        ih = ""
        if identity_hash:
            ih = _sha256(identity_hash, "identityHash")
        agg_id = aggregate_id or new_chip_id()
        _require(bool(_CHIP_ID.match(agg_id)), "chipId must match CHIP-<16 hex upper> (legacy KORE-CHIP- accepted)")
        evt = ChipProvisioned(
            aggregate_id=agg_id, correlation_id=correlation_id, eid=str(eid).strip(),
            serial_number=str(serial_number)[:64], manufacturer=str(manufacturer)[:64],
            hardware_profile=hardware_profile, kore_id=str(kore_id).strip(), identity_hash=ih)
        chip = cls(aggregate_id=agg_id)
        chip.apply(evt)
        return chip, evt

    @classmethod
    def rehydrate(cls, aggregate_id: str, events: List[DomainEvent]) -> "Chip":
        chip = cls(aggregate_id=aggregate_id)
        for e in events:
            chip.apply(e)
        return chip

    # -- guards ------------------------------------------------------------
    def _not_terminal(self) -> None:
        if self.status in (ChipStatus.REVOKED, ChipStatus.TERMINATED):
            raise ChipError(f"chip is {self.status.value} (terminal); no further changes allowed")

    def _applet_or_raise(self, aid: str) -> Dict[str, Any]:
        a = self.applets.get(aid)
        if a is None:
            raise ChipError(f"no applet with aid {aid}")
        return a

    # -- commands ----------------------------------------------------------
    def add_security_domain(self, *, sd_id: str, aid: str, role: str,
                            key_reference: str = "", correlation_id: str) -> SecurityDomainAdded:
        self._not_terminal()
        _require(bool(sd_id), "sdId required")
        _require(bool(_AID.match(str(aid).strip().upper())), "security domain aid must be 5-16 hex bytes")
        _require(role in ("issuer", "payment", "government", "mno", "medical", "biometric"),
                 "security domain role invalid")
        _require(sd_id not in self.security_domains, f"security domain {sd_id} already exists")
        evt = SecurityDomainAdded(aggregate_id=self.aggregate_id, correlation_id=correlation_id,
                                  sd_id=sd_id, aid=str(aid).strip().upper(), role=role,
                                  key_reference=key_reference)
        self.apply(evt)
        return evt

    def install_applet(self, *, applet_type: str, aid: str, security_domain: str,
                       data: Mapping[str, Any], auth: Optional[Mapping[str, Any]] = None,
                       correlation_id: str) -> AppletInstalled:
        self._not_terminal()
        aid_u = str(aid).strip().upper()
        _require(bool(_AID.match(aid_u)), "applet aid must be 5-16 hex bytes")
        _require(aid_u not in self.applets, f"applet {aid_u} already installed")
        _require(security_domain in self.security_domains,
                 f"security domain {security_domain} not found; add it first")
        data_key, normalized = validate_applet(applet_type, data)
        # eSIM eid must equal the chip eid.
        if applet_type == AppletType.ESIM.value and normalized.get("eid") != self.eid:
            raise ChipError("esim.eid must equal the chip eid")
        auth_norm = self._validate_auth(auth or {})
        evt = AppletInstalled(aggregate_id=self.aggregate_id, correlation_id=correlation_id,
                              aid=aid_u, applet_type=applet_type, security_domain=security_domain,
                              data_key=data_key, data=normalized, auth=auth_norm)
        self.apply(evt)
        return evt

    def personalize_applet(self, *, aid: str, data: Mapping[str, Any],
                          correlation_id: str) -> AppletPersonalized:
        self._not_terminal()
        a = self._applet_or_raise(aid)
        if a["state"] in (AppletState.BLOCKED.value, AppletState.LOCKED.value):
            raise ChipError(f"cannot personalize a {a['state']} applet")
        data_key, normalized = validate_applet(a["appletType"], data)
        evt = AppletPersonalized(aggregate_id=self.aggregate_id, correlation_id=correlation_id,
                                 aid=aid, data_key=data_key, data=normalized)
        self.apply(evt)
        return evt

    def block_applet(self, *, aid: str, reason: str, correlation_id: str) -> AppletBlocked:
        self._applet_or_raise(aid)
        evt = AppletBlocked(aggregate_id=self.aggregate_id, correlation_id=correlation_id,
                            aid=aid, reason=reason)
        self.apply(evt)
        return evt

    def unblock_applet(self, *, aid: str, correlation_id: str) -> AppletUnblocked:
        a = self._applet_or_raise(aid)
        if a["state"] != AppletState.BLOCKED.value:
            raise ChipError("only a BLOCKED applet can be unblocked")
        evt = AppletUnblocked(aggregate_id=self.aggregate_id, correlation_id=correlation_id, aid=aid)
        self.apply(evt)
        return evt

    def bind_payment_keys(self, *, aid: str, hsm: Mapping[str, Any],
                         correlation_id: str) -> PaymentKeyBound:
        self._not_terminal()
        a = self._applet_or_raise(aid)
        _require(a["appletType"] == AppletType.PAYMENT.value, "HSM keys bind only to a payment applet")
        norm = _validate_payment_hsm(hsm)
        evt = PaymentKeyBound(aggregate_id=self.aggregate_id, correlation_id=correlation_id,
                              aid=aid, hsm=norm)
        self.apply(evt)
        return evt

    def set_access_control(self, *, policy: Mapping[str, Any], correlation_id: str) -> AccessControlSet:
        self._not_terminal()
        norm = self._validate_access_control(policy)
        evt = AccessControlSet(aggregate_id=self.aggregate_id, correlation_id=correlation_id, policy=norm)
        self.apply(evt)
        return evt

    def activate(self, *, correlation_id: str) -> ChipActivated:
        if self.status not in (ChipStatus.PROVISIONING, ChipStatus.SUSPENDED):
            raise ChipError(f"can only activate a PROVISIONING/SUSPENDED chip (status={self.status.value})")
        _require(bool(self.applets), "cannot activate a chip with no applets")
        evt = ChipActivated(aggregate_id=self.aggregate_id, correlation_id=correlation_id)
        self.apply(evt)
        return evt

    def suspend(self, *, reason: str, correlation_id: str) -> ChipSuspended:
        if self.status != ChipStatus.ACTIVE:
            raise ChipError("only an ACTIVE chip can be suspended")
        evt = ChipSuspended(aggregate_id=self.aggregate_id, correlation_id=correlation_id, reason=reason)
        self.apply(evt)
        return evt

    def resume(self, *, correlation_id: str) -> ChipResumed:
        if self.status != ChipStatus.SUSPENDED:
            raise ChipError("only a SUSPENDED chip can be resumed")
        evt = ChipResumed(aggregate_id=self.aggregate_id, correlation_id=correlation_id)
        self.apply(evt)
        return evt

    def revoke(self, *, reason: str, correlation_id: str) -> ChipRevoked:
        if self.status in (ChipStatus.REVOKED, ChipStatus.TERMINATED):
            raise ChipError(f"chip already {self.status.value}")
        evt = ChipRevoked(aggregate_id=self.aggregate_id, correlation_id=correlation_id, reason=reason)
        self.apply(evt)
        return evt

    def terminate(self, *, reason: str, runbook_id: str, correlation_id: str) -> ChipTerminated:
        if self.status == ChipStatus.TERMINATED:
            raise ChipError("chip already terminated")
        evt = ChipTerminated(aggregate_id=self.aggregate_id, correlation_id=correlation_id,
                             reason=reason, runbook_id=runbook_id)
        self.apply(evt)
        return evt

    def attest(self, *, lick_anchor: str, algorithm: str, signature: str, payload_hash: str,
               mode: str, certificate_chain_ref: str = "", correlation_id: str) -> ChipAttested:
        _require(bool(signature), "attestation signature required")
        _require(bool(_SHA256.match(payload_hash)), "attestation payloadHash must be a SHA-256 hex")
        evt = ChipAttested(aggregate_id=self.aggregate_id, correlation_id=correlation_id,
                           lick_anchor=lick_anchor, algorithm=algorithm, signature=signature,
                           certificate_chain_ref=certificate_chain_ref, payload_hash=payload_hash,
                           signed_at=_iso(utcnow()), mode=mode)
        self.apply(evt)
        return evt

    def enable_esim(self, *, aid: str, iccid_token: str, correlation_id: str) -> EsimProfileEnabled:
        self._not_terminal()
        a = self._applet_or_raise(aid)
        _require(a["appletType"] == AppletType.ESIM.value, "not an esim applet")
        profile = self._esim_profile(a, iccid_token)
        # biometric-gated eSIM: the bound template must be enrolled on-chip.
        bb = a["data"].get("bioBinding") or {}
        if bb.get("required"):
            tmpl = bb.get("biometricTemplateId")
            if not self._biometric_template_present(tmpl):
                raise ChipError("BIO eSIM enable blocked: bound biometric template not enrolled on-chip")
        if profile["profileType"] == "operational":
            for p in a["data"]["profiles"]:
                if p is not profile and p["state"] == "enabled" and p["profileType"] == "operational":
                    raise ChipError("another operational eSIM profile is already enabled")
        evt = EsimProfileEnabled(aggregate_id=self.aggregate_id, correlation_id=correlation_id,
                                 aid=aid, iccid_token=iccid_token)
        self.apply(evt)
        return evt

    def disable_esim(self, *, aid: str, iccid_token: str, correlation_id: str) -> EsimProfileDisabled:
        self._not_terminal()
        a = self._applet_or_raise(aid)
        _require(a["appletType"] == AppletType.ESIM.value, "not an esim applet")
        self._esim_profile(a, iccid_token)
        evt = EsimProfileDisabled(aggregate_id=self.aggregate_id, correlation_id=correlation_id,
                                  aid=aid, iccid_token=iccid_token)
        self.apply(evt)
        return evt

    # -- validation helpers ------------------------------------------------
    @staticmethod
    def _validate_auth(auth: Mapping[str, Any]) -> Dict[str, Any]:
        if not auth:
            return {}
        methods = auth.get("methods") or []
        _require(isinstance(methods, list), "auth.methods must be a list")
        for m in methods:
            _require(m in ("pin", "biometric", "otp", "none"), f"auth method invalid: {m}")
        combine = auth.get("combine", "any")
        _require(combine in ("any", "all"), "auth.combine must be 'any' or 'all'")
        return {"methods": list(methods), "combine": combine}

    @staticmethod
    def _validate_access_control(p: Mapping[str, Any]) -> Dict[str, Any]:
        out: Dict[str, Any] = {}
        if p.get("globalPinPolicy"):
            _require(p["globalPinPolicy"] in ("required", "optional", "disabled"),
                     "globalPinPolicy invalid")
            out["globalPinPolicy"] = p["globalPinPolicy"]
        if p.get("biometricPolicy"):
            _require(p["biometricPolicy"] in ("required", "optional", "disabled"),
                     "biometricPolicy invalid")
            out["biometricPolicy"] = p["biometricPolicy"]
        if p.get("maxPinRetries") is not None:
            r = int(p["maxPinRetries"])
            _require(1 <= r <= 10, "maxPinRetries 1-10")
            out["maxPinRetries"] = r
        if p.get("lockOnRetryExceeded") is not None:
            out["lockOnRetryExceeded"] = bool(p["lockOnRetryExceeded"])
        return out

    @staticmethod
    def _esim_profile(applet: Mapping[str, Any], iccid_token: str) -> Dict[str, Any]:
        for p in applet["data"]["profiles"]:
            if p["iccidToken"] == iccid_token:
                if p["state"] == "deleted":
                    raise ChipError("cannot operate on a deleted eSIM profile")
                return p
        raise ChipError(f"no eSIM profile with iccidToken {iccid_token}")

    def _biometric_template_present(self, template_id: Optional[str]) -> bool:
        if not template_id:
            return False
        for a in self.applets.values():
            if a["appletType"] == AppletType.BIOMETRIC.value and a["state"] == AppletState.PERSONALIZED.value:
                for t in a["data"].get("templates", []):
                    if t["templateId"] == template_id:
                        return True
        return False

    # -- application (event fold) -----------------------------------------
    def apply(self, evt: DomainEvent) -> None:
        handler = getattr(self, f"_apply_{type(evt).__name__}", None)
        if handler is None:
            raise ChipError(f"no apply handler for {type(evt).__name__}")
        handler(evt)
        self.version += 1

    def _apply_ChipProvisioned(self, e: ChipProvisioned) -> None:
        self.status = ChipStatus.PROVISIONING
        self.eid = e.eid
        self.serial_number = e.serial_number
        self.manufacturer = e.manufacturer
        self.hardware_profile = e.hardware_profile
        self.kore_id = e.kore_id
        self.identity_hash = e.identity_hash

    def _apply_SecurityDomainAdded(self, e: SecurityDomainAdded) -> None:
        self.security_domains[e.sd_id] = {
            "sdId": e.sd_id, "aid": e.aid, "role": e.role,
            **({"keyReference": e.key_reference} if e.key_reference else {}),
        }

    def _apply_AppletInstalled(self, e: AppletInstalled) -> None:
        self.applets[e.aid] = {
            "aid": e.aid, "appletType": e.applet_type, "securityDomain": e.security_domain,
            "state": AppletState.INSTALLED.value, "dataKey": e.data_key,
            "data": dict(e.data), "auth": dict(e.auth),
        }

    def _apply_AppletPersonalized(self, e: AppletPersonalized) -> None:
        a = self.applets[e.aid]
        a["data"] = dict(e.data)
        a["dataKey"] = e.data_key
        a["state"] = AppletState.PERSONALIZED.value

    def _apply_AppletBlocked(self, e: AppletBlocked) -> None:
        self.applets[e.aid]["state"] = AppletState.BLOCKED.value

    def _apply_AppletUnblocked(self, e: AppletUnblocked) -> None:
        self.applets[e.aid]["state"] = AppletState.PERSONALIZED.value

    def _apply_PaymentKeyBound(self, e: PaymentKeyBound) -> None:
        self.applets[e.aid]["data"]["hsm"] = dict(e.hsm)

    def _apply_AccessControlSet(self, e: AccessControlSet) -> None:
        self.access_control = dict(e.policy)

    def _apply_ChipActivated(self, e: ChipActivated) -> None:
        self.status = ChipStatus.ACTIVE

    def _apply_ChipSuspended(self, e: ChipSuspended) -> None:
        self.status = ChipStatus.SUSPENDED

    def _apply_ChipResumed(self, e: ChipResumed) -> None:
        self.status = ChipStatus.ACTIVE

    def _apply_ChipRevoked(self, e: ChipRevoked) -> None:
        self.status = ChipStatus.REVOKED

    def _apply_ChipTerminated(self, e: ChipTerminated) -> None:
        self.status = ChipStatus.TERMINATED

    def _apply_ChipAttested(self, e: ChipAttested) -> None:
        self.attestation = {
            "lickAnchor": e.lick_anchor, "algorithm": e.algorithm, "signature": e.signature,
            "certificateChainRef": e.certificate_chain_ref, "payloadHash": e.payload_hash,
            "signedAt": e.signed_at, "mode": e.mode,
        }

    def _apply_EsimProfileEnabled(self, e: EsimProfileEnabled) -> None:
        for a in self.applets.values():
            if a["aid"] == e.aid:
                for p in a["data"]["profiles"]:
                    if p["iccidToken"] == e.iccid_token:
                        p["state"] = "enabled"

    def _apply_EsimProfileDisabled(self, e: EsimProfileDisabled) -> None:
        for a in self.applets.values():
            if a["aid"] == e.aid:
                for p in a["data"]["profiles"]:
                    if p["iccidToken"] == e.iccid_token:
                        p["state"] = "disabled"

    # -- projections -------------------------------------------------------
    def cardholder_ref(self) -> Dict[str, Any]:
        ref: Dict[str, Any] = {"koreId": self.kore_id}
        if self.identity_hash:
            ref["identityHash"] = self.identity_hash
        return ref

    def applet_list(self) -> List[Dict[str, Any]]:
        out = []
        for a in self.applets.values():
            out.append({
                "appletType": a["appletType"], "aid": a["aid"],
                "securityDomain": a["securityDomain"], "state": a["state"],
                **({"auth": a["auth"]} if a["auth"] else {}),
                a["dataKey"]: a["data"],
            })
        return out

    def canonical_payload(self) -> Dict[str, Any]:
        """Deterministic container used as the attestation-signing input.

        Excludes the attestation block itself (a signature cannot sign itself).
        """
        return {
            "version": 1, "chipId": self.aggregate_id, "eid": self.eid,
            "serialNumber": self.serial_number, "manufacturer": self.manufacturer,
            "hardwareProfile": self.hardware_profile, "status": self.status.value,
            "cardholderRef": self.cardholder_ref(),
            "securityDomains": [self.security_domains[k] for k in sorted(self.security_domains)],
            "applets": sorted(self.applet_list(), key=lambda a: a["aid"]),
            "accessControl": self.access_control or None,
        }

    def snapshot(self) -> Dict[str, Any]:
        snap = self.canonical_payload()
        snap["attestation"] = self.attestation
        snap["version_seq"] = self.version
        return snap
