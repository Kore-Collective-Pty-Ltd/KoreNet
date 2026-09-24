from __future__ import annotations

import base64
import hashlib
import importlib.util
import io
import json
import os
import re
import stat
import sys
import zipfile
from pathlib import Path
from typing import Any

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from pypdf import PdfReader, PdfWriter
from pypdf.generic import ArrayObject, DictionaryObject, NameObject, TextStringObject
from reportlab.pdfgen import canvas

REPO = Path(__file__).resolve().parents[2]
SCRIPT = REPO / "Scripts" / "consolidate_country_grant_proposals.py"
REQUIREMENTS = REPO / "Scripts" / "requirements-country-proposal-consolidation.txt"
SPEC = importlib.util.spec_from_file_location("country_proposal_consolidator", SCRIPT)
assert SPEC and SPEC.loader
CONSOLIDATOR = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = CONSOLIDATOR
SPEC.loader.exec_module(CONSOLIDATOR)
TEST_PRIVATE_KEYS: dict[Path, Ed25519PrivateKey] = {}


def _sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _canonical_manifest_bytes(manifest: dict[str, Any]) -> bytes:
    return json.dumps(
        manifest,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        allow_nan=False,
    ).encode("utf-8")


def _sign_manifest(manifest_path: Path) -> None:
    private_key = TEST_PRIVATE_KEYS.setdefault(
        manifest_path.resolve(), Ed25519PrivateKey.generate()
    )
    public_key = private_key.public_key()
    public_key_path = manifest_path.parent / "trusted-public-key.pem"
    public_key_path.write_bytes(
        public_key.public_bytes(
            serialization.Encoding.PEM,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )
    )
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    canonical_bytes = _canonical_manifest_bytes(manifest)
    (manifest_path.parent / "manifest.sig.json").write_text(
        json.dumps(
            {
                "schema": CONSOLIDATOR.SIGNATURE_SCHEMA,
                "algorithm": "Ed25519",
                "manifestSha256": _sha256(canonical_bytes),
                "signatureBase64": base64.b64encode(
                    private_key.sign(canonical_bytes)
                ).decode("ascii"),
            },
            sort_keys=True,
        )
        + "\n",
        encoding="utf-8",
    )


def _trust_arguments(manifest_path: Path) -> tuple[Path, Path, str]:
    public_key_path = manifest_path.parent / "trusted-public-key.pem"
    public_key = serialization.load_pem_public_key(public_key_path.read_bytes())
    assert isinstance(public_key, CONSOLIDATOR.Ed25519PublicKey)
    public_key_der = public_key.public_bytes(
        serialization.Encoding.DER,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    return (
        manifest_path.parent / "manifest.sig.json",
        public_key_path,
        _sha256(public_key_der),
    )


def test_detached_manifest_signature_binds_exact_bytes_and_trusted_key(
    tmp_path: Path,
) -> None:
    manifest_bytes = b'{"schema":"test"}\n'
    canonical_bytes = _canonical_manifest_bytes(json.loads(manifest_bytes))
    private_key = Ed25519PrivateKey.generate()
    public_key = private_key.public_key()
    public_key_path = tmp_path / "trusted-public-key.pem"
    public_key_path.write_bytes(
        public_key.public_bytes(
            serialization.Encoding.PEM,
            serialization.PublicFormat.SubjectPublicKeyInfo,
        )
    )
    public_key_der = public_key.public_bytes(
        serialization.Encoding.DER,
        serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    signature_path = tmp_path / "manifest.sig.json"
    signature_path.write_text(
        json.dumps(
            {
                "schema": CONSOLIDATOR.SIGNATURE_SCHEMA,
                "algorithm": "Ed25519",
                    "manifestSha256": _sha256(canonical_bytes),
                    "signatureBase64": base64.b64encode(
                        private_key.sign(canonical_bytes)
                ).decode("ascii"),
            }
        ),
        encoding="utf-8",
    )

    verified = CONSOLIDATOR._verify_manifest_signature(
        manifest_bytes, signature_path, public_key_path, _sha256(public_key_der)
    )
    assert verified["manifestSha256"] == _sha256(canonical_bytes)
    with pytest.raises(
        CONSOLIDATOR.ProposalValidationError, match="manifest hash mismatch"
    ):
        CONSOLIDATOR._verify_manifest_signature(
            b'{"schema":"tampered"}\n',
            signature_path,
            public_key_path,
            _sha256(public_key_der),
        )
    with pytest.raises(
        CONSOLIDATOR.ProposalValidationError, match="fingerprint mismatch"
    ):
        CONSOLIDATOR._verify_manifest_signature(
            manifest_bytes, signature_path, public_key_path, "0" * 64
        )


def _pdf(text: str, pages: int = 1) -> bytes:
    output = io.BytesIO()
    pdf = canvas.Canvas(output, invariant=1, pageCompression=1)
    pdf.setTitle("Trusted country proposal fixture")
    for page_number in range(pages):
        if page_number:
            pdf.showPage()
        pdf.drawString(72, 760, text)
    pdf.save()
    return output.getvalue()


def _zip_bytes(members: list[tuple[zipfile.ZipInfo | str, bytes]]) -> bytes:
    output = io.BytesIO()
    with zipfile.ZipFile(output, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for member, data in members:
            if isinstance(member, str):
                info = zipfile.ZipInfo(member, date_time=(1980, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                info.external_attr = 0o100644 << 16
            else:
                info = member
            archive.writestr(info, data)
    return output.getvalue()


def _collection(root: Path, entries: list[tuple[str, str, str]]) -> Path:
    archives = root / "archives"
    archives.mkdir(parents=True)
    packs = []
    for index, (country, iso2, text) in enumerate(entries, start=1):
        slug = country.lower().replace(" ", "-")
        filename = "00_Proposal.pdf"
        pdf_data = _pdf(text)
        archive_data = _zip_bytes([(f"{slug}/{filename}", pdf_data)])
        archive_name = f"archives/{slug}.zip"
        (root / archive_name).write_bytes(archive_data)
        packs.append(
            {
                "country": country,
                "iso2": iso2,
                "slug": slug,
                "proposedGrantUsd": str(index),
                "calculatedLocalEquivalent": str(index),
                "archive": archive_name,
                "archiveSha256": _sha256(archive_data),
                "documents": [
                    {
                        "filename": filename,
                        "title": f"{country} proposal fixture",
                        "kind": "country-grant-proposal",
                        "sha256": _sha256(pdf_data),
                        "sizeBytes": len(pdf_data),
                    }
                ],
            }
        )
    manifest = {
        "schema": CONSOLIDATOR.SCHEMA,
        "generatedBy": CONSOLIDATOR.TRUSTED_GENERATOR,
        "generatedDate": "2026-08-13",
        "proposalStatus": CONSOLIDATOR.PROPOSAL_LABEL,
        "countryCount": len(packs),
        "completePackCount": len(packs),
        "documentsPerCountry": 1,
        "fundsCommitted": False,
        "fundsDisbursed": False,
        "packs": packs,
    }
    manifest_path = root / "collection-manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    _sign_manifest(manifest_path)
    return manifest_path


def _manifest(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def _write_manifest(path: Path, manifest: dict[str, Any]) -> None:
    path.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    if path.resolve() in TEST_PRIVATE_KEYS:
        _sign_manifest(path)


def _replace_archive(
    manifest_path: Path,
    members: list[tuple[zipfile.ZipInfo | str, bytes]],
    document_data: bytes | None = None,
) -> None:
    manifest = _manifest(manifest_path)
    pack = manifest["packs"][0]
    archive_data = _zip_bytes(members)
    (manifest_path.parent / pack["archive"]).write_bytes(archive_data)
    pack["archiveSha256"] = _sha256(archive_data)
    if document_data is not None:
        pack["documents"][0]["sha256"] = _sha256(document_data)
        pack["documents"][0]["sizeBytes"] = len(document_data)
    _write_manifest(manifest_path, manifest)


def _paths(root: Path) -> tuple[Path, Path, Path]:
    return (
        root / "result.pdf",
        root / "result.validation.json",
        root / "result.lock.json",
    )


def _consolidate(manifest_path: Path, output_root: Path) -> dict[str, Any]:
    output, validation, lock = _paths(output_root)
    signature, public_key, public_key_sha256 = _trust_arguments(manifest_path)
    return CONSOLIDATOR.consolidate(
        manifest_path.parent,
        Path(manifest_path.name),
        signature,
        public_key,
        public_key_sha256,
        output,
        validation,
        lock,
    )


def _text(path: Path) -> str:
    return "\n".join(page.extract_text() or "" for page in PdfReader(path).pages)


def _active_pdf(key: str) -> bytes:
    writer = PdfWriter()
    writer.append(PdfReader(io.BytesIO(_pdf("SAFE SOURCE PROPOSAL")), strict=True))
    if key == "/Annots":
        writer.pages[0][NameObject(key)] = ArrayObject([DictionaryObject()])
    else:
        writer._root_object[NameObject(key)] = (
            TextStringObject("active") if key == "/JS" else DictionaryObject()
        )
    output = io.BytesIO()
    writer.write(output)
    return output.getvalue()


def test_exact_dependency_pinning() -> None:
    lines = REQUIREMENTS.read_text(encoding="utf-8").splitlines()
    assert lines == [
        "cryptography==46.0.7",
        "pypdf==6.0.0",
        "reportlab==4.4.3",
    ]
    assert all(re.fullmatch(r"[A-Za-z0-9_.-]+==\d+\.\d+\.\d+", line) for line in lines)


def test_manifest_order_hashes_and_provenance_are_deterministic(tmp_path: Path) -> None:
    manifest = _collection(
        tmp_path / "source",
        [("Zulu", "ZZ", "SOURCE-FIRST"), ("Alpha", "AA", "SOURCE-SECOND")],
    )
    first = _consolidate(manifest, tmp_path / "first")
    second = _consolidate(manifest, tmp_path / "second")

    first_pdf, first_validation, first_lock = _paths(tmp_path / "first")
    second_pdf, _, second_lock = _paths(tmp_path / "second")
    output_text = _text(first_pdf)
    assert output_text.index("SOURCE-FIRST") < output_text.index("SOURCE-SECOND")
    assert [item["country"] for item in first["source"]["documents"]] == [
        "Zulu",
        "Alpha",
    ]
    assert first["output"]["sha256"] == second["output"]["sha256"]
    assert first_pdf.read_bytes() == second_pdf.read_bytes()
    assert first_lock.read_bytes() == second_lock.read_bytes()
    assert json.loads(first_validation.read_text())["output"]["sha256"] == _sha256(
        first_pdf.read_bytes()
    )


def test_validation_and_lock_contain_only_relative_paths(tmp_path: Path) -> None:
    manifest = _collection(
        tmp_path / "external-source", [("Alpha", "AA", "SAFE SOURCE")]
    )
    result = _consolidate(manifest, tmp_path / "published")
    _, _, lock_path = _paths(tmp_path / "published")
    lock = json.loads(lock_path.read_text(encoding="utf-8"))
    paths = [
        result["manifest"]["path"],
        result["output"]["path"],
        result["provenanceLock"]["path"],
        lock["manifest"]["path"],
        *(item["path"] for item in lock["archives"]),
        *(item["path"] for item in lock["documents"]),
    ]
    assert all(not Path(value).is_absolute() for value in paths)
    assert all(not re.match(r"^[A-Za-z]:", value) for value in paths)


def test_external_source_absent_in_clean_checkout_fails_without_outputs(
    tmp_path: Path,
) -> None:
    output, validation, lock = _paths(tmp_path / "published")
    with pytest.raises(
        CONSOLIDATOR.ProposalValidationError, match="missing source root"
    ):
        CONSOLIDATOR.consolidate(
            tmp_path / "not-present",
            Path("collection-manifest.json"),
            tmp_path / "missing.sig.json",
            tmp_path / "missing.pem",
            "0" * 64,
            output,
            validation,
            lock,
        )
    assert not any(path.exists() for path in (output, validation, lock))


@pytest.mark.parametrize(
    "manifest_path", [Path("../outside.json"), Path("C:/outside.json")]
)
def test_manifest_path_escape_and_absolute_drive_fail_closed(
    tmp_path: Path, manifest_path: Path
) -> None:
    source = tmp_path / "source"
    source.mkdir()
    with pytest.raises(CONSOLIDATOR.ProposalValidationError):
        CONSOLIDATOR.load_validated_documents(
            source,
            manifest_path,
            tmp_path / "missing.sig.json",
            tmp_path / "missing.pem",
            "0" * 64,
        )


def test_archive_path_escape_and_symlink_fail_closed(tmp_path: Path) -> None:
    manifest_path = _collection(tmp_path / "escape-source", [("Alpha", "AA", "SAFE")])
    pdf_data = _pdf("SAFE")
    _replace_archive(manifest_path, [("../alpha/00_Proposal.pdf", pdf_data)], pdf_data)
    with pytest.raises(CONSOLIDATOR.ProposalValidationError, match="member escapes"):
        _consolidate(manifest_path, tmp_path / "escape-output")

    symlink_manifest = _collection(
        tmp_path / "symlink-source", [("Alpha", "AA", "SAFE")]
    )
    symlink = zipfile.ZipInfo("alpha/00_Proposal.pdf", date_time=(1980, 1, 1, 0, 0, 0))
    symlink.compress_type = zipfile.ZIP_STORED
    symlink.external_attr = (stat.S_IFLNK | 0o777) << 16
    _replace_archive(symlink_manifest, [(symlink, b"target")], b"target")
    with pytest.raises(CONSOLIDATOR.ProposalValidationError, match="symlink member"):
        _consolidate(symlink_manifest, tmp_path / "symlink-output")


def test_tampered_archive_and_document_hashes_fail_closed(tmp_path: Path) -> None:
    manifest_path = _collection(tmp_path / "archive-source", [("Alpha", "AA", "SAFE")])
    manifest = _manifest(manifest_path)
    archive = manifest_path.parent / manifest["packs"][0]["archive"]
    archive.write_bytes(archive.read_bytes() + b"tampered")
    with pytest.raises(
        CONSOLIDATOR.ProposalValidationError, match="archive hash mismatch"
    ):
        _consolidate(manifest_path, tmp_path / "archive-output")

    document_manifest = _collection(
        tmp_path / "document-source", [("Alpha", "AA", "SAFE")]
    )
    manifest = _manifest(document_manifest)
    manifest["packs"][0]["documents"][0]["sha256"] = "0" * 64
    _write_manifest(document_manifest, manifest)
    with pytest.raises(CONSOLIDATOR.ProposalValidationError, match="hash mismatch"):
        _consolidate(document_manifest, tmp_path / "document-output")


def test_zip_ratio_and_member_count_limits_fail_closed(tmp_path: Path) -> None:
    ratio_manifest = _collection(tmp_path / "ratio-source", [("Alpha", "AA", "SAFE")])
    inflated = b"A" * (1024 * 1024)
    _replace_archive(ratio_manifest, [("alpha/00_Proposal.pdf", inflated)], inflated)
    with pytest.raises(CONSOLIDATOR.ProposalValidationError, match="compression ratio"):
        _consolidate(ratio_manifest, tmp_path / "ratio-output")

    count_manifest = _collection(tmp_path / "count-source", [("Alpha", "AA", "SAFE")])
    pdf_data = _pdf("SAFE")
    members: list[tuple[zipfile.ZipInfo | str, bytes]] = [
        ("alpha/00_Proposal.pdf", pdf_data)
    ]
    members.extend((f"alpha/extra-{index}.txt", b"x") for index in range(128))
    _replace_archive(count_manifest, members, pdf_data)
    with pytest.raises(CONSOLIDATOR.ProposalValidationError, match="too many members"):
        _consolidate(count_manifest, tmp_path / "count-output")


@pytest.mark.parametrize(
    "active_key",
    ["/JS", "/OpenAction", "/AA", "/Launch", "/EmbeddedFiles", "/AcroForm", "/Annots"],
)
def test_active_pdf_content_fails_closed(tmp_path: Path, active_key: str) -> None:
    manifest_path = _collection(
        tmp_path / active_key.strip("/"), [("Alpha", "AA", "SAFE")]
    )
    active_pdf = _active_pdf(active_key)
    _replace_archive(manifest_path, [("alpha/00_Proposal.pdf", active_pdf)], active_pdf)
    with pytest.raises(
        CONSOLIDATOR.ProposalValidationError, match="active PDF content"
    ):
        _consolidate(manifest_path, tmp_path / f"blocked-{active_key.strip('/')}")


def test_pdf_file_page_and_text_limits_fail_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    size_manifest = _collection(tmp_path / "size-source", [("Alpha", "AA", "SAFE")])
    monkeypatch.setattr(CONSOLIDATOR, "MAX_PDF_BYTES", 10)
    with pytest.raises(CONSOLIDATOR.ProposalValidationError, match="PDF size limit"):
        _consolidate(size_manifest, tmp_path / "size-output")

    monkeypatch.setattr(CONSOLIDATOR, "MAX_PDF_BYTES", 12 * 1024 * 1024)
    page_manifest = _collection(tmp_path / "page-source", [("Alpha", "AA", "SAFE")])
    two_pages = _pdf("SAFE", pages=2)
    _replace_archive(page_manifest, [("alpha/00_Proposal.pdf", two_pages)], two_pages)
    monkeypatch.setattr(CONSOLIDATOR, "MAX_PDF_PAGES", 1)
    with pytest.raises(CONSOLIDATOR.ProposalValidationError, match="PDF page limit"):
        _consolidate(page_manifest, tmp_path / "page-output")

    monkeypatch.setattr(CONSOLIDATOR, "MAX_PDF_PAGES", 100)
    raster_manifest = _collection(tmp_path / "raster-source", [("Alpha", "AA", "SAFE")])
    blank_pdf = _pdf("")
    _replace_archive(raster_manifest, [("alpha/00_Proposal.pdf", blank_pdf)], blank_pdf)
    with pytest.raises(
        CONSOLIDATOR.ProposalValidationError, match="no extractable text"
    ):
        _consolidate(raster_manifest, tmp_path / "raster-output")


@pytest.mark.parametrize(
    "claim",
    [
        "SWIFT rail confirms the transfer settled",
        "Proof–of–funds has been validated",
        "KoreNet was empowered to administer funds",
        "Assets are held in custody",
        "Grant funding has been awarded",
        "Funds have been released",
    ],
)
def test_normalized_paraphrase_claims_fail_closed(tmp_path: Path, claim: str) -> None:
    manifest = _collection(tmp_path / "source", [("Alpha", "AA", claim)])
    with pytest.raises(CONSOLIDATOR.ProposalValidationError, match="prohibited"):
        _consolidate(manifest, tmp_path / "blocked")


def test_negative_disclaimer_and_evidence_gap_only_output(tmp_path: Path) -> None:
    manifest = _collection(
        tmp_path / "source",
        [
            (
                "Alpha",
                "AA",
                "No payment confirmation or proof-of-funds artifact is provided.",
            )
        ],
    )
    result = _consolidate(manifest, tmp_path / "published")
    output, _, _ = _paths(tmp_path / "published")
    text = _text(output)
    assert "Evidence Gaps" in text
    assert "AFRE / AFRA-Aid: not included" in text
    assert "Conditional AFRE / AFRA-Aid Concept Annex" not in text
    assert result["annexes"]["afreAfraAidConceptIncluded"] is False
    assert result["secondaryDefenses"]


def test_untrusted_generator_and_document_kind_fail_closed(tmp_path: Path) -> None:
    generator_manifest = _collection(
        tmp_path / "generator-source", [("Alpha", "AA", "SAFE")]
    )
    manifest = _manifest(generator_manifest)
    manifest["generatedBy"]["id"] = "untrusted.generator"
    _write_manifest(generator_manifest, manifest)
    with pytest.raises(
        CONSOLIDATOR.ProposalValidationError, match="trusted proposal generator"
    ):
        _consolidate(generator_manifest, tmp_path / "generator-output")

    kind_manifest = _collection(tmp_path / "kind-source", [("Alpha", "AA", "SAFE")])
    manifest = _manifest(kind_manifest)
    manifest["packs"][0]["documents"][0]["kind"] = "bank-confirmation"
    _write_manifest(kind_manifest, manifest)
    with pytest.raises(
        CONSOLIDATOR.ProposalValidationError, match="kind is not trusted"
    ):
        _consolidate(kind_manifest, tmp_path / "kind-output")


def test_atomic_cleanup_when_publication_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    manifest = _collection(tmp_path / "source", [("Alpha", "AA", "SAFE")])
    output_root = tmp_path / "published"

    def fail_fsync(_: int) -> None:
        raise OSError("injected publication failure")

    monkeypatch.setattr(os, "fsync", fail_fsync)
    with pytest.raises(OSError, match="injected publication failure"):
        _consolidate(manifest, output_root)
    output, validation, lock = _paths(output_root)
    assert not any(path.exists() for path in (output, validation, lock))
    assert not list(output_root.glob(".*.tmp"))
