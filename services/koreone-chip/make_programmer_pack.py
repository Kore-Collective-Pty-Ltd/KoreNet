"""Build the KoreOne chip programmer / card-bureau delivery pack (a ZIP).

Regenerates a deterministic, self-contained package the chip programmer / personalization
bureau needs to personalize a KoreOne multi-application secure element:

  * README.md                       — technical specification + bureau instructions
  * schema/koreone-chip.schema.json  — authoritative data-model contract
  * reference/apdu.py                — the BER-TLV / GlobalPlatform script encoder (source)
  * reference/TAG-REFERENCE.json     — BER-TLV tag map + GP/ISO-7816 instruction bytes
  * reference/openapi.json           — full HTTP API contract
  * samples/chip-snapshot.json       — a fully-populated 6-applet chip (tokens/hashes only)
  * samples/personalization-script.json — the ordered APDU script for that chip
  * samples/attestation.json         — HSM attestation + verification result (dev signer)
  * MANIFEST.json                    — SHA-256 of every file in the pack

Run from this directory:  python make_programmer_pack.py
No KoreNet state is changed; the sample uses the software-dev signer and dev tokenization.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

# Deterministic, offline, non-production posture for building the sample artifacts.
os.environ.setdefault("KORECHIP_REQUIRE_HSM", "false")
os.environ.setdefault("KORECHIP_REQUIRE_TOKENIZATION_KEY", "false")
os.environ.setdefault("KORECHIP_TOKENIZATION_KEY", "programmer-pack-sample-key-not-production")

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

from fastapi.testclient import TestClient  # noqa: E402

import app as app_module  # noqa: E402
from apdu import _INS, _TAG  # noqa: E402

VERSION = app_module.VERSION
client = TestClient(app_module.app)

EID = "89049032000012345678901234567890"
KORE_ID = "KORE-ID-ABC123DEF456"
CARD_ID = "KORE-CRD-BLACK0001"


def _tok(value: str, domain: str) -> str:
    return client.post("/api/v1/util/tokenize", json={"value": value, "domain": domain}).json()["token"]


def _hash(*parts: str) -> str:
    return client.post("/api/v1/util/hash", json={"parts": list(parts)}).json()["hash"]


def _ok(resp, ctx: str):
    if resp.status_code != 200:
        raise SystemExit(f"[{ctx}] HTTP {resp.status_code}: {resp.text}")
    return resp.json()


def build_sample_chip() -> str:
    """Provision + personalize a full six-applet chip and return its chipId."""
    chip = _ok(client.post("/api/v1/chips", json={
        "eid": EID, "kore_id": KORE_ID, "serial_number": "SN-0000000001",
        "manufacturer": "NXP", "hardware_profile": "JAVACARD_3_1",
        "identity_hash": _hash("Jane", "Doe", "1990-01-01")}), "provision")
    chip_id = chip["chip"]["chipId"]

    for sd_id, aid, role in [
        ("ISD", "A000000151000000", "issuer"),
        ("PAY_SD", "A000000003000000", "payment"),
        ("GOV_SD", "A000000247000000", "government"),
        ("MNO_SD", "A000000871000000", "mno"),
        ("MED_SD", "A000000627000000", "medical"),
        ("BIO_SD", "A000000727000000", "biometric"),
    ]:
        _ok(client.post(f"/api/v1/chips/{chip_id}/security-domains",
                        json={"sd_id": sd_id, "aid": aid, "role": role}), f"sd {sd_id}")

    refs = _ok(client.post("/api/v1/util/payment-key-references",
                           json={"card_id": CARD_ID}), "key-refs")["keys"]

    applets = [
        ("payment", "A0000000031010", "PAY_SD", {
            "cardId": CARD_ID, "scheme": "KOREONE-BLACK-VIRTUAL", "network": "visa",
            "token": _tok("4111111111111111", "pan"), "bin": "412345", "last4": "1111",
            "currency": "ZAR", "expiryMonth": 12, "expiryYear": 2030,
            "emvKernelVersion": "K8.6", "hsm": {"keys": refs}}),
        ("kore_id", "A0000005271001", "ISD", {
            "koreId": KORE_ID, "assuranceLevel": "LOA3", "issuer": "KoreID",
            "identityHash": _hash("Jane", "Doe", "1990"), "issuedAt": "2026-01-01T00:00:00Z",
            "expiresAt": "2036-01-01T00:00:00Z"}),
        ("passport", "A0000002471001", "GOV_SD", {
            "ldsVersion": "LDS1", "issuingState": "ZAF", "nationality": "ZAF",
            "documentType": "P", "documentNumberToken": _tok("A01234567", "passport"),
            "sodHash": _hash("SOD-blob"), "mrzHash": _hash("MRZ-line"),
            "dataGroups": [{"dg": "DG1", "hash": _hash("DG1-mrz")},
                           {"dg": "DG2", "hash": _hash("DG2-face")}],
            "chipAuthentication": True, "expiryDate": "2035-01-01"}),
        ("medical_aid", "A0000006271001", "MED_SD", {
            "schemeName": "KoreCare Health", "planCode": "EXECUTIVE",
            "membershipToken": _tok("MEM-99887766", "membership"), "dependentCode": "00",
            "beneficiaryHashes": [_hash("dependent-1"), _hash("dependent-2")],
            "emergency": {"bloodType": "O+", "organDonor": True,
                          "allergiesHash": _hash("penicillin"),
                          "emergencyContactHash": _hash("+27-000-0000")},
            "validFrom": "2026-01-01", "validTo": "2026-12-31"}),
        ("biometric", "A0000007271001", "BIO_SD", {
            "matchOnCard": True,
            "templates": [
                {"templateId": "face-1", "modality": "face", "format": "ISO_19794_5",
                 "templateHash": _hash("face-template"), "quality": 92},
                {"templateId": "finger-1", "modality": "fingerprint", "format": "ISO_19794_2",
                 "templateHash": _hash("finger-template"), "quality": 88}]}),
        ("esim", "A0000008271001", "MNO_SD", {
            "eid": EID, "sgpVersion": "SGP.22",
            "profiles": [{"iccidToken": _tok("8927100000000000001", "iccid"),
                          "profileType": "operational", "state": "enabled",
                          "mno": "KoreMobile", "mccMnc": "65501",
                          "activationCodeHash": _hash("LPA:1$smdp$code")}]}),
    ]
    for atype, aid, sd, data in applets:
        _ok(client.post(f"/api/v1/chips/{chip_id}/applets",
                        json={"applet_type": atype, "aid": aid, "security_domain": sd, "data": data}),
            f"install {atype}")
        _ok(client.post(f"/api/v1/chips/{chip_id}/applets/{aid}/personalize", json={"data": data}),
            f"personalize {atype}")

    _ok(client.post(f"/api/v1/chips/{chip_id}/activate", json={}), "activate")
    return chip_id


def _tag_reference() -> dict:
    return {
        "standard": "GlobalPlatform 2.3 / ISO-7816-4 / BER-TLV",
        "secureChannel": "SCP03 (AES-128, C-DECRYPTION + C-MAC)",
        "instructionBytes": {
            name: {"value": val, "note": _INS_NOTES.get(name, "")} for name, val in _INS.items()},
        "berTlvTags": {field: {"tag": tag, "group": _tag_group(tag)} for field, tag in _TAG.items()},
        "notes": [
            "STORE DATA payloads carry only tokens and SHA-256 hashes — never a clear PAN, "
            "raw PII or raw biometric sample.",
            "PUT KEY references an HSM-resident key by KCV; no key material is ever in the script.",
            "Tag values in the 0xDFxx range are KoreOne proprietary data objects.",
        ],
    }


_INS_NOTES = {
    "SELECT": "ISO 7816-4 SELECT by AID.",
    "INITIALIZE_UPDATE": "SCP03 mutual-auth start (host challenge).",
    "EXTERNAL_AUTHENTICATE": "SCP03 mutual-auth complete (host cryptogram + C-MAC).",
    "INSTALL": "GP INSTALL [for install (and make selectable)].",
    "LOAD": "GP LOAD (applet package load block).",
    "PUT_KEY": "GP PUT KEY — reference HSM key by KCV (no material in script).",
    "STORE_DATA": "GP STORE DATA — BER-TLV personalization objects.",
    "SET_STATUS": "GP SET STATUS — card life-cycle transition (-> SECURED).",
}


def _tag_group(tag: str) -> str:
    n = int(tag[2:], 16) if tag.startswith("DF") else -1
    for lo, hi, grp in [(0x01, 0x0F, "payment"), (0x10, 0x1F, "kore_id"), (0x20, 0x2F, "medical_aid"),
                        (0x30, 0x3F, "passport"), (0x40, 0x4F, "biometric"), (0x50, 0x5F, "esim"),
                        (0x60, 0x6F, "security")]:
        if lo <= n <= hi:
            return grp
    return "iso7816"


def main() -> None:
    dist = HERE / "dist"
    pack_name = f"koreone-chip-programmer-pack-v{VERSION}"
    pack = dist / pack_name
    if pack.exists():
        shutil.rmtree(pack)
    (pack / "schema").mkdir(parents=True)
    (pack / "reference").mkdir()
    (pack / "samples").mkdir()

    chip_id = build_sample_chip()
    snapshot = _ok(client.get(f"/api/v1/chips/{chip_id}"), "get chip")
    script = _ok(client.get(f"/api/v1/chips/{chip_id}/personalization-script"), "script")
    attest = _ok(client.post(f"/api/v1/chips/{chip_id}/attest", json={"lick_anchor": "LICK-SAMPLE-0001"}),
                 "attest")
    verify = _ok(client.post(f"/api/v1/chips/{chip_id}/verify", json={}), "verify")

    # static files
    shutil.copy2(HERE / "README.md", pack / "README.md")
    shutil.copy2(HERE / "schema" / "koreone-chip.schema.json", pack / "schema" / "koreone-chip.schema.json")
    shutil.copy2(HERE / "apdu.py", pack / "reference" / "apdu.py")

    # generated files
    (pack / "reference" / "TAG-REFERENCE.json").write_text(
        json.dumps(_tag_reference(), indent=2), encoding="utf-8")
    (pack / "reference" / "openapi.json").write_text(
        json.dumps(app_module.app.openapi(), indent=2), encoding="utf-8")
    (pack / "samples" / "chip-snapshot.json").write_text(json.dumps(snapshot, indent=2), encoding="utf-8")
    (pack / "samples" / "personalization-script.json").write_text(
        json.dumps(script, indent=2), encoding="utf-8")
    (pack / "samples" / "attestation.json").write_text(
        json.dumps({"attestation": attest.get("attestation"), "verification": verify}, indent=2),
        encoding="utf-8")

    # manifest (sha-256 of every file)
    manifest = {
        "pack": pack_name, "serviceVersion": VERSION,
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "standard": script.get("standard"), "secureChannel": script.get("secureChannel"),
        "sampleChipId": chip_id, "stepCount": script.get("stepCount"),
        "files": {},
    }
    for f in sorted(pack.rglob("*")):
        if f.is_file() and f.name != "MANIFEST.json":
            rel = f.relative_to(pack).as_posix()
            manifest["files"][rel] = {
                "sha256": hashlib.sha256(f.read_bytes()).hexdigest(), "bytes": f.stat().st_size}
    (pack / "MANIFEST.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    zip_path = dist / f"{pack_name}.zip"
    if zip_path.exists():
        zip_path.unlink()
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(pack.rglob("*")):
            if f.is_file():
                z.write(f, Path(pack_name) / f.relative_to(pack))

    print(f"chipId        = {chip_id}")
    print(f"applets       = {len(snapshot.get('applets', []))}")
    print(f"script steps  = {script.get('stepCount')}")
    print(f"attest mode   = {attest.get('attestation', {}).get('mode')}")
    print(f"verify valid  = {verify.get('valid')}")
    print(f"files         = {len(manifest['files'])}")
    print(f"ZIP           = {zip_path}  ({zip_path.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
