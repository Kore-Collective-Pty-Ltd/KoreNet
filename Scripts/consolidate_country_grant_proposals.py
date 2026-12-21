#!/usr/bin/env python3
"""Validate and consolidate country proposal packs without creating financial evidence."""

from __future__ import annotations

import argparse
import base64
import hashlib
import io
import json
import os
import re
import stat
import sys
import unicodedata
import uuid
import zipfile
from dataclasses import dataclass
from datetime import date
from pathlib import Path, PurePosixPath
from typing import Any, BinaryIO, Iterable

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
from pypdf import PdfReader, PdfWriter
from pypdf.generic import (
    ArrayObject,
    ByteStringObject,
    DictionaryObject,
    IndirectObject,
)
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    LongTable,
    PageBreak,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

SCHEMA = "korenet.country-grant-proposal-collection/v1"
VALIDATION_SCHEMA = "korenet.country-proposal-consolidation-validation/v1"
PROVENANCE_LOCK_SCHEMA = "korenet.country-proposal-provenance-lock/v1"
SIGNATURE_SCHEMA = "korenet.country-proposal-manifest-signature/v1"
PROPOSAL_LABEL = "CONDITIONAL PROPOSAL - NO FUNDS COMMITTED OR DISBURSED"
TRUSTED_GENERATOR = {
    "id": "korenet.country-grant-proposal-generator",
    "schema": "korenet.country-grant-proposal-generator/v1",
    "version": "1.0.0",
}
TRUSTED_DOCUMENT_KINDS = frozenset(
    {
        "budget-proposal",
        "country-grant-proposal",
        "governance-proposal",
        "implementation-plan",
        "monitoring-evaluation-plan",
        "programme-design",
        "risk-register",
    }
)
MAX_ARCHIVE_BYTES = 64 * 1024 * 1024
MAX_TOTAL_ARCHIVE_BYTES = 512 * 1024 * 1024
MAX_ARCHIVE_MEMBERS = 128
MAX_ARCHIVE_UNCOMPRESSED_BYTES = 128 * 1024 * 1024
MAX_MEMBER_BYTES = 16 * 1024 * 1024
MAX_COMPRESSION_RATIO = 100
MAX_MANIFEST_BYTES = 4 * 1024 * 1024
MAX_PACKS = 250
MAX_DOCUMENTS_PER_PACK = 20
MAX_TOTAL_DOCUMENTS = 2_000
MAX_TOTAL_DOCUMENT_BYTES = 512 * 1024 * 1024
MAX_PDF_BYTES = 12 * 1024 * 1024
MAX_PDF_PAGES = 100
MAX_TOTAL_PAGES = 1_000
MAX_SIGNATURE_ARTIFACT_BYTES = 64 * 1024
MAX_PUBLIC_KEY_BYTES = 64 * 1024
COPY_CHUNK_BYTES = 64 * 1024
HEX_SHA256 = re.compile(r"^[0-9a-f]{64}$")
FORBIDDEN_CLAIMS = {
    "legacy vault identifier": re.compile(
        r"\b(?:vault|custody)\s+(?:id|identifier|reference)\s*[:#=]\s*[A-Z0-9]",
        re.IGNORECASE,
    ),
    "balance claim": re.compile(
        r"\b(?:available|current|opening|closing|ledger|vault|account)\s+balance"
        r"\s*[:=]\s*(?:USD|ZAR|EUR|GBP|[\$\u00a3\u20ac])?\s*[0-9]",
        re.IGNORECASE,
    ),
    "credential value": re.compile(
        r"\b(?:client[_ -]?secret|api[_ -]?key|password|bearer[_ -]?token|"
        r"private[_ -]?key)\s*[:=]\s*\S+",
        re.IGNORECASE,
    ),
    "UETR value": re.compile(
        r"\bUETR\s*[:#=\-]\s*[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-"
        r"[0-9a-f]{4}-[0-9a-f]{12}\b",
        re.IGNORECASE,
    ),
    "SWIFT confirmation claim": re.compile(
        r"\b(?:swift|mt\s*103)\b.{0,80}\b(?:confirm(?:ed|ation)|completed|settled|"
        r"credited|released|issued|sent|transmitted|validated|authenticated)\b"
    ),
    "proof claim": re.compile(
        r"\b(?:proof of funds|source of funds|funds availability)\b.{0,50}\b"
        r"(?:attached|provided|confirmed|verified|available|enclosed|validated)\b"
    ),
    "authority claim": re.compile(
        r"\b(?:we|korenet|korenation|issuer|proposer|applicant|entity|organisation|"
        r"organization)\b.{0,60}\b(?:authori[sz]ed|mandated|empowered|appointed|"
        r"licensed|approved)\b.{0,45}\b(?:act|represent|disburse|administer|issue|"
        r"sign|manage|control|receive)\b"
    ),
    "funded custody claim": re.compile(
        r"\b(?:funded vault|vault (?:is |has been )?funded|custod(?:y|ial).{0,35}"
        r"(?:confirmed|verified|funded)|assets? (?:are |is )?held in custody)\b"
    ),
    "award or disbursement claim": re.compile(
        r"\b(?:(?:grant funding|grant|funding|award|allocation|facility|finance)"
        r".{0,45}\b(?:approved|awarded|committed|secured|allocated|available|received|"
        r"released|disbursed)|funds?.{0,45}\b(?:committed|disbursed|released|"
        r"transferred|paid|available|received|secured|allocated))\b"
    ),
    "payment completion claim": re.compile(
        r"\b(?:payment|transfer|remittance|wire|settlement|beneficiary|account)"
        r".{0,60}\b(?:confirmed|completed|executed|settled|paid|released|credited|"
        r"processed|finali[sz]ed|received|successful)\b"
    ),
    "custody or asset holding claim": re.compile(
        r"\b(?:custody|custodian|custodial|vault|assets?|securities|funds?)"
        r".{0,60}\b(?:held|secured|safeguarded|deposited|verified|confirmed|funded|"
        r"under management|in custody)\b"
    ),
}
TOP_LEVEL_MANIFEST_FIELDS = frozenset(
    {
        "schema",
        "generatedBy",
        "generatedDate",
        "proposalStatus",
        "countryCount",
        "completePackCount",
        "documentsPerCountry",
        "fundsCommitted",
        "fundsDisbursed",
        "packs",
    }
)
PACK_FIELDS = frozenset(
    {
        "country",
        "iso2",
        "slug",
        "proposedGrantUsd",
        "calculatedLocalEquivalent",
        "archive",
        "archiveSha256",
        "documents",
    }
)
DOCUMENT_FIELDS = frozenset({"filename", "title", "kind", "sha256", "sizeBytes"})
ACTIVE_PDF_KEYS = frozenset(
    {
        "/AA",
        "/AcroForm",
        "/Annots",
        "/EmbeddedFiles",
        "/ImportData",
        "/JavaScript",
        "/JS",
        "/Launch",
        "/OpenAction",
        "/RichMedia",
        "/SubmitForm",
        "/XFA",
    }
)


class ProposalValidationError(ValueError):
    """Raised when an input or generated artifact fails closed validation."""


@dataclass(frozen=True)
class SourceDocument:
    country: str
    iso2: str
    slug: str
    filename: str
    title: str
    kind: str
    sha256: str
    data: bytes
    page_count: int


class DeterministicCanvas(canvas.Canvas):
    """ReportLab canvas with stable timestamps, IDs, and compression."""

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        kwargs["invariant"] = 1
        kwargs["pageCompression"] = 1
        super().__init__(*args, **kwargs)


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _sha256_file(path: Path, maximum_bytes: int, source: str) -> str:
    digest = hashlib.sha256()
    total = 0
    with path.open("rb") as input_file:
        while True:
            chunk = input_file.read(COPY_CHUNK_BYTES)
            if not chunk:
                break
            total += len(chunk)
            _require(total <= maximum_bytes, f"{source} exceeds the size limit")
            digest.update(chunk)
    return digest.hexdigest()


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ProposalValidationError(message)


def _require_string(value: Any, field: str) -> str:
    _require(
        isinstance(value, str) and bool(value.strip()), f"{field} must be a string"
    )
    return value


def _require_sha256(value: Any, field: str) -> str:
    digest = _require_string(value, field).lower()
    _require(bool(HEX_SHA256.fullmatch(digest)), f"{field} must be a SHA-256 digest")
    return digest


def _json_object_without_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        _require(key not in result, f"manifest contains duplicate key: {key}")
        result[key] = value
    return result


def _decode_manifest(manifest_bytes: bytes) -> dict[str, Any]:
    try:
        manifest = json.loads(
            manifest_bytes.decode("utf-8"),
            object_pairs_hook=_json_object_without_duplicates,
            parse_constant=lambda value: (_ for _ in ()).throw(
                ProposalValidationError(f"manifest contains invalid number: {value}")
            ),
        )
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ProposalValidationError(
            f"manifest is not valid UTF-8 JSON: {exc}"
        ) from exc
    _require(isinstance(manifest, dict), "manifest must be a JSON object")
    return manifest


def _canonical_manifest_bytes(manifest: dict[str, Any]) -> bytes:
    try:
        return json.dumps(
            manifest,
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
            allow_nan=False,
        ).encode("utf-8")
    except (TypeError, ValueError) as exc:
        raise ProposalValidationError(
            f"manifest cannot be canonicalized: {exc}"
        ) from exc


def _verify_manifest_signature(
    manifest_bytes: bytes,
    signature_path: Path,
    trusted_public_key_path: Path,
    trusted_public_key_sha256: str,
) -> dict[str, str]:
    manifest = _decode_manifest(manifest_bytes)
    canonical_manifest = _canonical_manifest_bytes(manifest)
    _require(signature_path.is_file(), f"missing signature artifact: {signature_path}")
    _require(
        trusted_public_key_path.is_file(),
        f"missing trusted public key: {trusted_public_key_path}",
    )
    _require(
        signature_path.stat().st_size <= MAX_SIGNATURE_ARTIFACT_BYTES,
        "signature artifact exceeds the size limit",
    )
    _require(
        trusted_public_key_path.stat().st_size <= MAX_PUBLIC_KEY_BYTES,
        "trusted public key exceeds the size limit",
    )
    try:
        artifact = json.loads(signature_path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ProposalValidationError(f"invalid signature artifact: {exc}") from exc
    _require(isinstance(artifact, dict), "signature artifact must be a JSON object")
    _require(artifact.get("schema") == SIGNATURE_SCHEMA, "signature schema is invalid")
    _require(artifact.get("algorithm") == "Ed25519", "signature algorithm is invalid")
    manifest_sha256 = _sha256(canonical_manifest)
    _require(
        _require_sha256(artifact.get("manifestSha256"), "manifestSha256")
        == manifest_sha256,
        "signature artifact manifest hash mismatch",
    )
    try:
        public_key = serialization.load_pem_public_key(
            trusted_public_key_path.read_bytes()
        )
    except (OSError, ValueError, TypeError) as exc:
        raise ProposalValidationError(f"invalid trusted public key: {exc}") from exc
    _require(
        isinstance(public_key, Ed25519PublicKey),
        "trusted public key must be Ed25519",
    )
    public_key_der = public_key.public_bytes(
        serialization.Encoding.DER,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    fingerprint = _sha256(public_key_der)
    _require(
        _require_sha256(trusted_public_key_sha256, "trusted public key SHA-256")
        == fingerprint,
        "trusted public key fingerprint mismatch",
    )
    signature_text = _require_string(artifact.get("signatureBase64"), "signatureBase64")
    try:
        signature = base64.b64decode(signature_text, validate=True)
        _require(len(signature) == 64, "Ed25519 signature must be 64 bytes")
        public_key.verify(signature, canonical_manifest)
    except (ValueError, InvalidSignature) as exc:
        raise ProposalValidationError("manifest signature verification failed") from exc
    return {
        "schema": SIGNATURE_SCHEMA,
        "algorithm": "Ed25519",
        "manifestSha256": manifest_sha256,
        "trustedPublicKeySha256": fingerprint,
    }


def _relative_path(root: Path, value: Any, field: str) -> Path:
    text = _require_string(value, field)
    _require("\\" not in text, f"{field} must use portable forward slashes")
    _require(not re.match(r"^[A-Za-z]:", text), f"{field} must not contain a drive")
    relative = PurePosixPath(text)
    _require(not relative.is_absolute(), f"{field} must be relative")
    _require(not relative.drive, f"{field} must not contain a drive")
    _require(".." not in relative.parts, f"{field} escapes the source root")
    _require("\x00" not in text, f"{field} contains a null byte")
    resolved = (root / Path(*relative.parts)).resolve()
    _require(
        resolved.is_relative_to(root.resolve()), f"{field} escapes the source root"
    )
    return resolved


def _scan_forbidden_claims(text: str, source: str) -> None:
    normalized = "".join(
        character
        for character in unicodedata.normalize("NFKC", text).casefold()
        if unicodedata.category(character) != "Cf"
    )
    normalized = re.sub(r"[\u2010-\u2015_/-]+", " ", normalized)
    normalized = re.sub(r"[^\w\s.:=#\u00a3\u20ac$]", " ", normalized)
    normalized = re.sub(r"\s+", " ", normalized)
    normalized = re.sub(
        r"(?<!\w)(?:[a-z0-9]\s+){2,}[a-z0-9](?!\w)",
        lambda match: match.group(0).replace(" ", ""),
        normalized,
    )
    negative_patterns = (
        r"\bno\s+(?:payment confirmation|proof of funds|source of funds|funds "
        r"availability|custody evidence|authority evidence|swift confirmation|mt103|uetr)"
        r"(?:\s+artifact)?(?:\s+or\s+(?:payment confirmation|proof of funds|source "
        r"of funds|funds availability|custody evidence|authority evidence|swift "
        r"confirmation|mt103|uetr)(?:\s+artifact)?)*\s+(?:is|was|has been)?\s*"
        r"(?:attached|provided|confirmed|verified|available|enclosed|validated|created|included)\b",
        r"\bno\s+funds?\s+(?:are\s+|were\s+|have been\s+|has been\s+)?"
        r"(?:committed|disbursed|released|transferred|paid|received|allocated)"
        r"(?:\s+(?:or|and)\s+(?:committed|disbursed|released|transferred|paid|"
        r"received|allocated))*\b",
        r"\bfunds?\s+(?:committed|disbursed)\s+false\b",
        r"\b(?:funds?|payments?|awards?|grants?|custody|authority|balances?|uetr|"
        r"swift|mt103)\b.{0,50}\b(?:is|are|was|were|has been|have been)\s+not\s+"
        r"(?:committed|disbursed|released|transferred|paid|received|approved|awarded|"
        r"provided|confirmed|verified|available|included|stated|determined)\b",
        r"\b(?:custody readiness|readiness|funding|authority|balance)\s+cannot\s+be\s+"
        r"determined\b",
        r"\brecords?\s+no\s+(?:commitment|disbursement|custody arrangement|legal "
        r"mandate|completed implementation)(?:\s*,?\s*(?:or|and)?\s*(?:commitment|"
        r"disbursement|custody arrangement|legal mandate|completed implementation))*\b",
    )
    for pattern in negative_patterns:
        normalized = re.sub(pattern, " ", normalized)
    for description, pattern in FORBIDDEN_CLAIMS.items():
        if pattern.search(normalized):
            raise ProposalValidationError(f"{source} contains prohibited {description}")


def _require_allowed_fields(
    value: dict[str, Any], allowed: frozenset[str], source: str
) -> None:
    unsupported = sorted(set(value) - allowed)
    _require(not unsupported, f"{source} contains unsupported fields: {unsupported}")


def _validated_generated_date(value: Any) -> str:
    text = _require_string(value, "generatedDate")
    _require(
        bool(re.fullmatch(r"\d{4}-\d{2}-\d{2}", text)),
        "generatedDate must be a valid ISO calendar date in YYYY-MM-DD form",
    )
    try:
        return date.fromisoformat(text).isoformat()
    except ValueError as exc:
        raise ProposalValidationError(
            "generatedDate must be a valid ISO calendar date in YYYY-MM-DD form"
        ) from exc


def _reject_active_pdf_content(reader: PdfReader, source: str) -> None:
    visited: set[tuple[int, int] | int] = set()

    def inspect(value: Any) -> None:
        if isinstance(value, IndirectObject):
            identity = (value.idnum, value.generation)
            if identity in visited:
                return
            visited.add(identity)
            inspect(value.get_object())
            return
        identity = id(value)
        if identity in visited:
            return
        visited.add(identity)
        if isinstance(value, DictionaryObject):
            for key, child in value.items():
                key_text = str(key)
                _require(
                    key_text not in ACTIVE_PDF_KEYS,
                    f"{source} contains active PDF content: {key_text}",
                )
                _require(
                    str(child) not in {"/JavaScript", "/Launch", "/SubmitForm"},
                    f"{source} contains an active PDF action",
                )
                inspect(child)
        elif isinstance(value, ArrayObject):
            for child in value:
                inspect(child)

    inspect(reader.trailer)


def _pdf_text(data: bytes, source: str) -> tuple[str, int]:
    _require(len(data) <= MAX_PDF_BYTES, f"{source} exceeds the PDF size limit")
    try:
        reader = PdfReader(io.BytesIO(data), strict=True)
    except Exception as exc:
        raise ProposalValidationError(f"{source} is not a readable PDF: {exc}") from exc
    page_count = len(reader.pages)
    _require(page_count > 0, f"{source} has no pages")
    _require(page_count <= MAX_PDF_PAGES, f"{source} exceeds the PDF page limit")
    _reject_active_pdf_content(reader, source)
    page_text: list[str] = []
    for page_number, page in enumerate(reader.pages, start=1):
        text = page.extract_text() or ""
        _require(text.strip(), f"{source} page {page_number} has no extractable text")
        page_text.append(text)
    metadata_text = "\n".join(str(value) for value in (reader.metadata or {}).values())
    return "\n".join(page_text + [metadata_text]), page_count


def _validate_manifest(manifest: dict[str, Any]) -> list[dict[str, Any]]:
    _require_allowed_fields(manifest, TOP_LEVEL_MANIFEST_FIELDS, "manifest")
    _require(manifest.get("schema") == SCHEMA, f"schema must be {SCHEMA}")
    _require(
        manifest.get("generatedBy") == TRUSTED_GENERATOR,
        "generatedBy must identify the exact trusted proposal generator",
    )
    _require(
        manifest.get("proposalStatus") == PROPOSAL_LABEL,
        f"proposalStatus must be {PROPOSAL_LABEL}",
    )
    _require(manifest.get("fundsCommitted") is False, "fundsCommitted must be false")
    _require(manifest.get("fundsDisbursed") is False, "fundsDisbursed must be false")
    manifest["generatedDate"] = _validated_generated_date(manifest.get("generatedDate"))
    packs = manifest.get("packs")
    _require(isinstance(packs, list) and bool(packs), "packs must be a non-empty list")
    _require(len(packs) <= MAX_PACKS, "packs exceeds the pack limit")
    _require(
        manifest.get("countryCount") == len(packs), "countryCount does not match packs"
    )
    _require(
        manifest.get("completePackCount") == len(packs),
        "completePackCount does not match packs",
    )
    documents_per_country = manifest.get("documentsPerCountry")
    _require(
        isinstance(documents_per_country, int) and documents_per_country > 0,
        "documentsPerCountry must be a positive integer",
    )
    _require(
        documents_per_country <= MAX_DOCUMENTS_PER_PACK,
        "documentsPerCountry exceeds the per-pack document limit",
    )
    _require(
        len(packs) * documents_per_country <= MAX_TOTAL_DOCUMENTS,
        "manifest exceeds the total document limit",
    )

    countries: set[str] = set()
    iso2_codes: set[str] = set()
    slugs: set[str] = set()
    for pack_number, pack in enumerate(packs, start=1):
        _require(isinstance(pack, dict), f"packs[{pack_number}] must be an object")
        _require_allowed_fields(pack, PACK_FIELDS, f"packs[{pack_number}]")
        country = _require_string(pack.get("country"), f"packs[{pack_number}].country")
        iso2 = _require_string(pack.get("iso2"), f"packs[{pack_number}].iso2")
        slug = _require_string(pack.get("slug"), f"packs[{pack_number}].slug")
        for field_name, field_value in (
            ("country", country),
            ("iso2", iso2),
            ("slug", slug),
            ("proposedGrantUsd", pack.get("proposedGrantUsd", "")),
            (
                "calculatedLocalEquivalent",
                pack.get("calculatedLocalEquivalent", ""),
            ),
        ):
            if field_value:
                _scan_forbidden_claims(str(field_value), f"{slug}.{field_name}")
        _require(
            len(iso2) == 2 and iso2.isalpha(), f"{country} iso2 must have two letters"
        )
        _require(country not in countries, f"duplicate country: {country}")
        _require(iso2 not in iso2_codes, f"duplicate iso2: {iso2}")
        _require(slug not in slugs, f"duplicate slug: {slug}")
        countries.add(country)
        iso2_codes.add(iso2)
        slugs.add(slug)
        _require_sha256(pack.get("archiveSha256"), f"{slug}.archiveSha256")
        documents = pack.get("documents")
        _require(
            isinstance(documents, list) and len(documents) == documents_per_country,
            f"{slug} must contain {documents_per_country} documents",
        )
        _require(
            len(documents) <= MAX_DOCUMENTS_PER_PACK,
            f"{slug} exceeds the per-pack document limit",
        )
        filenames: set[str] = set()
        for document_number, document in enumerate(documents, start=1):
            _require(
                isinstance(document, dict),
                f"{slug}.documents[{document_number}] must be an object",
            )
            _require_allowed_fields(
                document,
                DOCUMENT_FIELDS,
                f"{slug}.documents[{document_number}]",
            )
            filename = _require_string(
                document.get("filename"),
                f"{slug}.documents[{document_number}].filename",
            )
            _require(
                Path(filename).name == filename, f"{slug}/{filename} must be a basename"
            )
            _require(
                filename.lower().endswith(".pdf"), f"{slug}/{filename} must be a PDF"
            )
            _require(
                filename not in filenames, f"duplicate document in {slug}: {filename}"
            )
            filenames.add(filename)
            title = _require_string(document.get("title"), f"{slug}/{filename}.title")
            _scan_forbidden_claims(title, f"{slug}/{filename}.title")
            kind = _require_string(document.get("kind"), f"{slug}/{filename}.kind")
            _require(
                kind in TRUSTED_DOCUMENT_KINDS,
                f"{slug}/{filename}.kind is not trusted",
            )
            _require_sha256(document.get("sha256"), f"{slug}/{filename}.sha256")
            _require(
                isinstance(document.get("sizeBytes"), int)
                and document["sizeBytes"] > 0,
                f"{slug}/{filename}.sizeBytes must be positive",
            )
    return packs


def _validated_zip_members(
    archive: zipfile.ZipFile,
    archive_size: int,
    expected_paths: set[str],
    source: str,
) -> dict[str, zipfile.ZipInfo]:
    members = archive.infolist()
    _require(len(members) <= MAX_ARCHIVE_MEMBERS, f"{source} has too many members")
    total_uncompressed = 0
    found: dict[str, zipfile.ZipInfo] = {}
    seen: set[str] = set()
    for info in members:
        name = info.filename
        _require(name not in seen, f"{source} contains duplicate member: {name}")
        seen.add(name)
        _require("\\" not in name, f"{source} member must use forward slashes: {name}")
        member_path = PurePosixPath(name)
        _require(not member_path.is_absolute(), f"{source} has absolute member: {name}")
        _require(not member_path.drive, f"{source} member contains a drive: {name}")
        _require(".." not in member_path.parts, f"{source} member escapes: {name}")
        _require("\x00" not in name, f"{source} member contains a null byte")
        mode = info.external_attr >> 16
        _require(not stat.S_ISLNK(mode), f"{source} contains symlink member: {name}")
        _require(
            not (info.flag_bits & 0x1), f"{source} contains encrypted member: {name}"
        )
        _require(
            info.compress_type in {zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED},
            f"{source} uses an unsupported compression method: {name}",
        )
        if info.is_dir():
            continue
        _require(info.file_size <= MAX_MEMBER_BYTES, f"{source}/{name} is too large")
        compressed_size = max(info.compress_size, 1)
        _require(
            info.file_size / compressed_size <= MAX_COMPRESSION_RATIO,
            f"{source}/{name} exceeds the compression ratio limit",
        )
        total_uncompressed += info.file_size
        _require(
            total_uncompressed <= MAX_ARCHIVE_UNCOMPRESSED_BYTES,
            f"{source} exceeds the uncompressed size limit",
        )
        found[name] = info
    _require(
        total_uncompressed / max(archive_size, 1) <= MAX_COMPRESSION_RATIO,
        f"{source} exceeds the total compression ratio limit",
    )
    _require(
        set(found) == expected_paths, f"{source} members do not match the manifest"
    )
    return found


def _read_bounded_member(
    archive: zipfile.ZipFile, info: zipfile.ZipInfo, source: str
) -> bytes:
    output = io.BytesIO()
    total = 0
    with archive.open(info, "r") as member:
        while True:
            chunk = member.read(COPY_CHUNK_BYTES)
            if not chunk:
                break
            total += len(chunk)
            _require(total <= MAX_MEMBER_BYTES, f"{source} exceeds the member limit")
            _require(total <= info.file_size, f"{source} expanded beyond declared size")
            output.write(chunk)
    _require(total == info.file_size, f"{source} size differs from ZIP metadata")
    return output.getvalue()


def load_validated_documents(
    source_root: Path,
    manifest_relative_path: Path,
    signature_path: Path,
    trusted_public_key_path: Path,
    trusted_public_key_sha256: str,
) -> tuple[dict[str, Any], str, list[SourceDocument], dict[str, Any]]:
    _require(source_root.is_dir(), f"missing source root: {source_root}")
    source_root = source_root.resolve()
    manifest_portable = manifest_relative_path.as_posix()
    manifest_path = _relative_path(source_root, manifest_portable, "manifest")
    _require(not manifest_path.is_symlink(), "manifest must not be a symlink")
    _require(manifest_path.is_file(), f"missing manifest: {manifest_portable}")
    _require(
        manifest_path.stat().st_size <= MAX_MANIFEST_BYTES,
        "manifest exceeds the size limit",
    )
    manifest_bytes = manifest_path.read_bytes()
    signature_verification = _verify_manifest_signature(
        manifest_bytes,
        signature_path,
        trusted_public_key_path,
        trusted_public_key_sha256,
    )
    manifest = _decode_manifest(manifest_bytes)
    packs = _validate_manifest(manifest)
    documents: list[SourceDocument] = []
    locked_archives: list[dict[str, Any]] = []
    total_archive_bytes = 0
    total_document_bytes = 0

    for pack in packs:
        slug = pack["slug"]
        archive_relative = _require_string(pack.get("archive"), f"{slug}.archive")
        archive_path = _relative_path(source_root, archive_relative, f"{slug}.archive")
        _require(
            not archive_path.is_symlink(),
            f"archive must not be a symlink: {archive_relative}",
        )
        _require(archive_path.is_file(), f"missing archive: {archive_relative}")
        archive_size = archive_path.stat().st_size
        _require(
            archive_size <= MAX_ARCHIVE_BYTES,
            f"archive is too large: {archive_relative}",
        )
        total_archive_bytes += archive_size
        _require(
            total_archive_bytes <= MAX_TOTAL_ARCHIVE_BYTES,
            "archives exceed the total archive size limit",
        )
        archive_sha256 = _sha256_file(archive_path, MAX_ARCHIVE_BYTES, archive_relative)
        _require(
            archive_sha256 == pack["archiveSha256"].lower(),
            f"archive hash mismatch: {archive_relative}",
        )
        locked_archives.append(
            {
                "path": PurePosixPath(archive_relative).as_posix(),
                "sha256": archive_sha256,
            }
        )
        try:
            archive = zipfile.ZipFile(archive_path)
        except zipfile.BadZipFile as exc:
            raise ProposalValidationError(
                f"invalid archive: {archive_relative}"
            ) from exc
        with archive:
            expected_paths = {
                f"{slug}/{document['filename']}" for document in pack["documents"]
            }
            members = _validated_zip_members(
                archive, archive_size, expected_paths, archive_relative
            )
            for document in pack["documents"]:
                filename = document["filename"]
                member_name = f"{slug}/{filename}"
                source = f"{slug}/{filename}"
                data = _read_bounded_member(archive, members[member_name], source)
                total_document_bytes += len(data)
                _require(
                    total_document_bytes <= MAX_TOTAL_DOCUMENT_BYTES,
                    "source documents exceed the total byte limit",
                )
                _require(len(data) == document["sizeBytes"], f"size mismatch: {source}")
                expected_sha = document["sha256"].lower()
                _require(_sha256(data) == expected_sha, f"hash mismatch: {source}")
                text, page_count = _pdf_text(data, source)
                _scan_forbidden_claims(text, source)
                documents.append(
                    SourceDocument(
                        country=pack["country"],
                        iso2=pack["iso2"].upper(),
                        slug=slug,
                        filename=filename,
                        title=document["title"],
                        kind=document["kind"],
                        sha256=expected_sha,
                        data=data,
                        page_count=page_count,
                    )
                )
    _require(
        sum(document.page_count for document in documents) <= MAX_TOTAL_PAGES,
        "source PDFs exceed the total page limit",
    )
    provenance_lock = {
        "schema": PROVENANCE_LOCK_SCHEMA,
        "generator": TRUSTED_GENERATOR,
        "manifest": {
            "path": PurePosixPath(manifest_portable).as_posix(),
            "sha256": _sha256(manifest_bytes),
            "canonicalSha256": signature_verification["manifestSha256"],
        },
        "signatureVerification": signature_verification,
        "archives": locked_archives,
    }
    return manifest, _sha256(manifest_bytes), documents, provenance_lock


def _styles() -> dict[str, ParagraphStyle]:
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "ProposalTitle",
            parent=base["Title"],
            fontName="Helvetica-Bold",
            fontSize=19,
            leading=23,
            textColor=colors.HexColor("#15324B"),
            spaceAfter=8 * mm,
        ),
        "heading": ParagraphStyle(
            "ProposalHeading",
            parent=base["Heading2"],
            fontName="Helvetica-Bold",
            fontSize=12,
            leading=15,
            textColor=colors.HexColor("#15324B"),
            spaceAfter=3 * mm,
        ),
        "body": ParagraphStyle(
            "ProposalBody", parent=base["BodyText"], fontSize=9, leading=13
        ),
        "label": ParagraphStyle(
            "ProposalLabel",
            parent=base["BodyText"],
            fontName="Helvetica-Bold",
            fontSize=11,
            leading=15,
            textColor=colors.HexColor("#8A2D22"),
            borderColor=colors.HexColor("#8A2D22"),
            borderWidth=1,
            borderPadding=8,
            alignment=1,
            spaceAfter=8 * mm,
        ),
        "cell": ParagraphStyle(
            "ProposalCell", parent=base["BodyText"], fontSize=6.5, leading=8
        ),
        "cell_header": ParagraphStyle(
            "ProposalCellHeader",
            parent=base["BodyText"],
            fontName="Helvetica-Bold",
            fontSize=6.5,
            leading=8,
            textColor=colors.white,
        ),
    }


def _footer(pdf_canvas: canvas.Canvas, document: SimpleDocTemplate) -> None:
    pdf_canvas.saveState()
    pdf_canvas.setStrokeColor(colors.HexColor("#AAB7C1"))
    pdf_canvas.line(18 * mm, 13 * mm, A4[0] - 18 * mm, 13 * mm)
    pdf_canvas.setFont("Helvetica-Bold", 6.5)
    pdf_canvas.setFillColor(colors.HexColor("#8A2D22"))
    pdf_canvas.drawString(18 * mm, 8.5 * mm, PROPOSAL_LABEL)
    pdf_canvas.setFillColor(colors.HexColor("#4D5963"))
    pdf_canvas.drawRightString(
        A4[0] - 18 * mm, 8.5 * mm, f"Generated page {document.page}"
    )
    pdf_canvas.restoreState()


def _generated_pages(manifest: dict[str, Any]) -> bytes:
    output = io.BytesIO()
    styles = _styles()
    document = SimpleDocTemplate(
        output,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm,
        title="Country Proposal Pack Consolidation Controls",
        author="KoreNet",
        subject=PROPOSAL_LABEL,
    )
    story: list[Any] = [
        Paragraph("Country Proposal Pack Consolidation", styles["title"]),
        Paragraph(PROPOSAL_LABEL, styles["label"]),
        Paragraph(
            "This document consolidates the proposal PDFs listed by the validated collection "
            "manifest. It records no commitment, disbursement, custody arrangement, legal "
            "mandate, or completed implementation.",
            styles["body"],
        ),
        Spacer(1, 5 * mm),
        Table(
            [
                ["Manifest schema", manifest["schema"]],
                ["Manifest date", manifest["generatedDate"]],
                ["Countries", str(manifest["countryCount"])],
                ["Complete packs", str(manifest["completePackCount"])],
                ["Documents per country", str(manifest["documentsPerCountry"])],
                ["Funds committed", str(manifest["fundsCommitted"]).lower()],
                ["Funds disbursed", str(manifest["fundsDisbursed"]).lower()],
            ],
            colWidths=[48 * mm, 115 * mm],
            style=TableStyle(
                [
                    ("BACKGROUND", (0, 0), (0, -1), colors.HexColor("#DDE5EA")),
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#AAB7C1")),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("LEFTPADDING", (0, 0), (-1, -1), 5),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 5),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ]
            ),
        ),
        PageBreak(),
    ]

    story.extend(
        [
            Paragraph("Evidence Gaps", styles["title"]),
            Paragraph(PROPOSAL_LABEL, styles["label"]),
            Paragraph(
                "The collection manifest provides no evidence register entries. No evidence has "
                "been inferred or added by this consolidation.",
                styles["body"],
            ),
            Spacer(1, 3 * mm),
            Paragraph(
                "AFRE / AFRA-Aid: not included. The manifest supplies no legal status, sponsor, "
                "operating body, programme mandate, custody arrangement, implementation approval, "
                "or supporting evidence for that concept.",
                styles["body"],
            ),
            PageBreak(),
            Paragraph("Country Custody-Readiness Matrix", styles["title"]),
            Paragraph(PROPOSAL_LABEL, styles["label"]),
            Paragraph(
                "Readiness is not determined by the manifest. Rows report only manifest fields "
                "and explicitly identify the evidence gap.",
                styles["body"],
            ),
            Spacer(1, 3 * mm),
        ]
    )
    headers = [
        "Country",
        "ISO2",
        "Manifest documents",
        "Committed",
        "Disbursed",
        "Custody evidence",
        "Readiness",
    ]
    rows = [[Paragraph(header, styles["cell_header"]) for header in headers]]
    for pack in manifest["packs"]:
        rows.append(
            [
                Paragraph(pack["country"], styles["cell"]),
                Paragraph(pack["iso2"].upper(), styles["cell"]),
                Paragraph(str(len(pack["documents"])), styles["cell"]),
                Paragraph(str(manifest["fundsCommitted"]).lower(), styles["cell"]),
                Paragraph(str(manifest["fundsDisbursed"]).lower(), styles["cell"]),
                Paragraph("Not stated", styles["cell"]),
                Paragraph("Not determined", styles["cell"]),
            ]
        )
    matrix = LongTable(
        rows,
        repeatRows=1,
        colWidths=[39 * mm, 12 * mm, 25 * mm, 20 * mm, 20 * mm, 27 * mm, 27 * mm],
    )
    matrix.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#15324B")),
                ("GRID", (0, 0), (-1, -1), 0.25, colors.HexColor("#AAB7C1")),
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                (
                    "ROWBACKGROUNDS",
                    (0, 1),
                    (-1, -1),
                    [colors.white, colors.HexColor("#F1F4F6")],
                ),
                ("LEFTPADDING", (0, 0), (-1, -1), 3),
                ("RIGHTPADDING", (0, 0), (-1, -1), 3),
                ("TOPPADDING", (0, 0), (-1, -1), 3),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
            ]
        )
    )
    story.append(matrix)
    document.build(
        story,
        onFirstPage=_footer,
        onLaterPages=_footer,
        canvasmaker=DeterministicCanvas,
    )
    return output.getvalue()


def _stable_pdf_date(generated_date: str) -> str:
    validated_date = _validated_generated_date(generated_date)
    return f"D:{validated_date.replace('-', '')}000000+00'00'"


def _merged_pdf_bytes(
    manifest: dict[str, Any],
    documents: Iterable[SourceDocument],
    generated_pages: bytes,
) -> bytes:
    writer = PdfWriter()
    writer.append(PdfReader(io.BytesIO(generated_pages), strict=True))
    for document in documents:
        writer.append(PdfReader(io.BytesIO(document.data), strict=True))
    pdf_date = _stable_pdf_date(manifest["generatedDate"])
    writer.add_metadata(
        {
            "/Title": "Country Proposal Pack Consolidation",
            "/Author": "KoreNet",
            "/Subject": PROPOSAL_LABEL,
            "/CreationDate": pdf_date,
            "/ModDate": pdf_date,
        }
    )
    # pypdf >= 7 draws file identifiers from secrets.token_bytes; derive them
    # from the unidentified document bytes so identical inputs stay byte-identical.
    unidentified = io.BytesIO()
    writer.write(unidentified)
    identifier = ByteStringObject(hashlib.sha256(unidentified.getvalue()).digest()[:16])
    writer._ID = ArrayObject((identifier, identifier))
    output = io.BytesIO()
    writer.write(output)
    return output.getvalue()


def _atomic_publish(payloads: list[tuple[Path, bytes]]) -> None:
    transaction = uuid.uuid4().hex
    temporary_paths: list[tuple[Path, Path]] = []
    backups: list[tuple[Path, Path]] = []
    published: list[Path] = []
    try:
        for target, data in payloads:
            target.parent.mkdir(parents=True, exist_ok=True)
            temporary = target.with_name(f".{target.name}.{transaction}.tmp")
            temporary_paths.append((target, temporary))
            with temporary.open("xb") as output_file:
                output_file.write(data)
                output_file.flush()
                os.fsync(output_file.fileno())
        for target, _ in temporary_paths:
            if target.exists():
                backup = target.with_name(f".{target.name}.{transaction}.bak")
                os.replace(target, backup)
                backups.append((target, backup))
        for target, temporary in temporary_paths:
            os.replace(temporary, target)
            published.append(target)
        for _, backup in backups:
            backup.unlink(missing_ok=True)
    except Exception as publication_error:
        restoration_failures: list[str] = []
        backed_up_targets = {target for target, _ in backups}
        for target in reversed(published):
            if target not in backed_up_targets:
                target.unlink(missing_ok=True)
        for target, backup in reversed(backups):
            if backup.exists():
                try:
                    os.replace(backup, target)
                except OSError as restoration_error:
                    restoration_failures.append(
                        f"{target} retained at {backup}: {restoration_error}"
                    )
        if restoration_failures:
            raise OSError(
                "publication failed and rollback was incomplete; prior outputs remain "
                "in retained backups: " + "; ".join(restoration_failures)
            ) from publication_error
        raise
    finally:
        for _, temporary in temporary_paths:
            temporary.unlink(missing_ok=True)


def consolidate(
    source_root: Path,
    manifest_relative_path: Path,
    signature_path: Path,
    trusted_public_key_path: Path,
    trusted_public_key_sha256: str,
    output_path: Path,
    validation_path: Path,
    provenance_lock_path: Path,
) -> dict[str, Any]:
    source_root_resolved = source_root.resolve()
    for path, label in (
        (output_path, "output"),
        (validation_path, "validation output"),
        (provenance_lock_path, "provenance lock"),
    ):
        _require(
            not path.resolve().is_relative_to(source_root_resolved),
            f"{label} must be outside the immutable source root",
        )
    _require(
        len(
            {
                output_path.resolve(),
                validation_path.resolve(),
                provenance_lock_path.resolve(),
            }
        )
        == 3,
        "output, validation, and provenance lock paths must differ",
    )
    manifest, manifest_sha256, documents, provenance_lock = load_validated_documents(
        source_root,
        manifest_relative_path,
        signature_path,
        trusted_public_key_path,
        trusted_public_key_sha256,
    )
    provenance_lock["documents"] = [
        {
            "path": f"{document.slug}/{document.filename}",
            "sha256": document.sha256,
            "kind": document.kind,
        }
        for document in documents
    ]
    generated_pages = _generated_pages(manifest)
    generated_text, generated_page_count = _pdf_text(
        generated_pages, "generated annexes"
    )
    _scan_forbidden_claims(generated_text, "generated annexes")
    _require(
        PROPOSAL_LABEL in generated_text, "generated pages are missing proposal label"
    )

    output_data = _merged_pdf_bytes(manifest, documents, generated_pages)
    output_text, output_page_count = _pdf_text(output_data, output_path.name)
    _scan_forbidden_claims(output_text, output_path.name)
    _require(PROPOSAL_LABEL in output_text, "output is missing proposal label")
    expected_pages = (
        sum(document.page_count for document in documents) + generated_page_count
    )
    _require(
        output_page_count == expected_pages, "output page count does not match inputs"
    )

    correlation_id = str(uuid.uuid5(uuid.NAMESPACE_URL, manifest_sha256))
    provenance_bytes = (
        json.dumps(provenance_lock, indent=2, ensure_ascii=True).encode("utf-8") + b"\n"
    )
    result = {
        "schema": VALIDATION_SCHEMA,
        "eventType": "country.proposal.consolidation.validated",
        "correlationId": correlation_id,
        "causationId": manifest_sha256,
        "timestampUtc": f"{manifest['generatedDate']}T00:00:00Z",
        "status": "PASS_PROPOSAL_ONLY",
        "proposalStatus": PROPOSAL_LABEL,
        "manifest": {
            "path": manifest_relative_path.as_posix(),
            "sha256": manifest_sha256,
            "countryCount": len(manifest["packs"]),
            "documentCount": len(documents),
        },
        "source": {
            "pageCount": sum(document.page_count for document in documents),
            "documents": [
                {
                    "country": document.country,
                    "iso2": document.iso2,
                    "slug": document.slug,
                    "filename": document.filename,
                    "title": document.title,
                    "kind": document.kind,
                    "sha256": document.sha256,
                    "pageCount": document.page_count,
                }
                for document in documents
            ],
        },
        "annexes": {
            "afreAfraAidConceptIncluded": False,
            "evidenceGapSectionIncluded": True,
            "custodyReadinessMatrixIncluded": True,
            "generatedPageCount": generated_page_count,
        },
        "provenanceLock": {
            "path": provenance_lock_path.name,
            "sha256": _sha256(provenance_bytes),
        },
        "output": {
            "path": output_path.name,
            "sha256": _sha256(output_data),
            "sizeBytes": len(output_data),
            "pageCount": output_page_count,
        },
        "evidenceGaps": [
            "The manifest contains no evidence register entries.",
            "Country custody readiness cannot be determined from manifest facts.",
            "AFRE / AFRA-Aid has no supporting evidence in the manifest and is not included.",
        ],
        "secondaryDefenses": [
            "Normalized semantic prohibited-claim patterns are applied after trusted-template, "
            "hash, archive, and PDF structural validation; text scanning is not treated as OCR."
        ],
    }
    validation_bytes = (
        json.dumps(result, indent=2, ensure_ascii=True).encode("utf-8") + b"\n"
    )
    _atomic_publish(
        [
            (output_path, output_data),
            (validation_path, validation_bytes),
            (provenance_lock_path, provenance_bytes),
        ]
    )
    return result


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Validate and consolidate proposal-only country PDF packs."
    )
    parser.add_argument("source_root", type=Path)
    parser.add_argument(
        "manifest", type=Path, help="Manifest path relative to source_root"
    )
    parser.add_argument("output", type=Path)
    parser.add_argument(
        "--manifest-signature",
        required=True,
        type=Path,
        help="Detached Ed25519 signature artifact for the canonical manifest",
    )
    parser.add_argument(
        "--trusted-public-key",
        required=True,
        type=Path,
        help="Explicitly trusted Ed25519 public key in PEM form",
    )
    parser.add_argument(
        "--trusted-public-key-sha256",
        required=True,
        help="Expected SHA-256 of the public key SubjectPublicKeyInfo DER bytes",
    )
    parser.add_argument(
        "--validation-output",
        type=Path,
        help="Validation JSON path (default: <output>.validation.json)",
    )
    parser.add_argument("--provenance-lock", type=Path)
    return parser


def main() -> int:
    args = _parser().parse_args()
    validation_path = args.validation_output or args.output.with_suffix(
        ".validation.json"
    )
    provenance_lock_path = args.provenance_lock or args.output.with_suffix(
        ".provenance-lock.json"
    )
    try:
        result = consolidate(
            args.source_root,
            args.manifest,
            args.manifest_signature,
            args.trusted_public_key,
            args.trusted_public_key_sha256,
            args.output,
            validation_path,
            provenance_lock_path,
        )
    except (OSError, ProposalValidationError) as exc:
        print(
            json.dumps(
                {
                    "eventType": "country.proposal.consolidation.rejected",
                    "status": "FAIL_CLOSED",
                    "proposalStatus": PROPOSAL_LABEL,
                    "error": str(exc),
                },
                ensure_ascii=True,
            ),
            file=sys.stderr,
        )
        return 1
    print(json.dumps(result, indent=2, ensure_ascii=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
