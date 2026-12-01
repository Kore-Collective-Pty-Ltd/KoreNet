import csv
import hashlib
import io
import json
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

import eib_console as console
import pymupdf


def main():
    base = Path(__file__).resolve().parents[1]
    release = json.loads((base / "latest_release.json").read_text())
    archive_path = Path(release["zip"])
    assert hashlib.sha256(archive_path.read_bytes()).hexdigest() == release["sha256"]
    console.verify_archive(archive_path)
    with zipfile.ZipFile(archive_path) as archive:
        request = json.loads(archive.read("templates/tenant_request.json"))
        assert request["applicationId"] == "TENANT-EIB"
        assert request["bankSlug"] == "eib"
        assert request["requestedOperator"]["upn"] == "EIB@korenet.cloud"
        assert request["execute"] is False and request["provisioned"] is False
        assert "realkore" in request["requestedStack"]["rails"]
        assert request["usettle"]["membership"] == "FOUNDING_MEMBER"
        banks = list(
            csv.DictReader(
                io.StringIO(
                    archive.read("templates/h2h_intake.csv").decode("utf-8-sig")
                )
            )
        )
        assert len(banks) == 20 and len({row["item"] for row in banks}) == 20
        assert all(
            row["status"] == "NOT_SUPPLIED" and not row["value"] for row in banks
        )
        passport_files = [
            n
            for n in archive.namelist()
            if n.startswith("credentials/korpassport/") and n.endswith(".json")
        ]
        assert len(passport_files) == 1
        passport = json.loads(archive.read(passport_files[0]))
        assert passport["entity_name"] == "Emirates Islamic Bank PJSC"
        assert passport["operator"] == "EIB@korenet.cloud"
        assert passport["status"] == "VALID_SANDBOX_BOOTSTRAP"
        assert passport["jwt"]["issuer"] == "https://auth.korenet.cloud"
        for needed in (
            "credentials/mtls/ca/korenet-sandbox-issuing-ca.crt",
            "credentials/mtls/client/eib_client.crt",
            "credentials/mtls/client/eib_client.key",
            "credentials/mtls/client/eib_client.pfx",
            "credentials/jwt/eib_sandbox.jwt",
            "credentials/jwt/jwks.json",
            "credentials/lick/lick_key.json",
            "credentials/korid.json",
            "rails/rails.production.yaml",
            "rails/rails.sandbox.yaml",
            "tenant/tenant.execute.parameters.json",
            "onboarding/ONBOARDING_LINKS.md",
            "onboarding/h2h-credential-capture.html",
            "scripts/mtls_probe.sh",
            "scripts/h2h_check.ps1",
        ):
            archive.read(needed)
        pdf_names = [name for name in archive.namelist() if name.endswith(".pdf")]
        assert len(pdf_names) == 17
        total_pages = 0
        for name in pdf_names:
            with pymupdf.open(stream=archive.read(name), filetype="pdf") as document:
                total_pages += len(document)
                for page in document:
                    assert "KORENATION" in page.get_text()
                    for word in page.get_text("words"):
                        assert page.rect.contains(pymupdf.Rect(word[:4])), (
                            name,
                            page.number,
                        )
                text = "".join(page.get_text() for page in document)
                assert "SANDBOX BOOTSTRAP" in text
                assert "-----BEGIN PRIVATE KEY-----" not in text
        with tempfile.TemporaryDirectory(prefix="eib-package-check-") as temporary:
            archive.extractall(temporary)
            result = subprocess.run(
                [
                    sys.executable,
                    "-m",
                    "unittest",
                    "discover",
                    "-s",
                    "tooling",
                    "-p",
                    "test_eib.py",
                    "-v",
                ],
                cwd=temporary,
                capture_output=True,
                text=True,
                check=False,
            )
            assert result.returncode == 0, result.stderr
            assert "Ran 10 tests" in result.stderr
    report = console.event(
        "bundle.independent.validation",
        archive=archive_path.name,
        sha256=release["sha256"],
        pdfCount=len(pdf_names),
        pageCount=total_pages,
        h2hCaptureItems=len(banks),
        shippedTests="10 PASSED",
        inventoryAndHashes="PASS",
        sandboxCredentials="GENERATED_AND_PINNED",
        productionCredentials="NOT_ISSUED",
        allPageBounds="PASS",
        liveProvisioning=False,
        runtime=sys.version,
    )
    archive_path.with_suffix(".verification.json").write_text(
        json.dumps(report, indent=2) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
