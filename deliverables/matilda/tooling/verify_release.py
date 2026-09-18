import csv
import hashlib
import io
import json
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

import pymupdf

import matilda_console as console


def main():
    base = Path(__file__).resolve().parents[1]
    release = json.loads((base / "latest_release.json").read_text())
    archive_path = Path(release["zip"])
    assert hashlib.sha256(archive_path.read_bytes()).hexdigest() == release["sha256"]
    console.verify_archive(archive_path)
    with zipfile.ZipFile(archive_path) as archive:
        request = json.loads(archive.read("templates/tenant_request.json"))
        allocation = request["requestedAllocation"]
        assert allocation["vaultA"] == {"amount": str(10 * 10**9), "currency": "EUR", "fundedBalance": None}
        assert allocation["vaultB"] == {"amount": None, "currency": "EUR", "fundedBalance": None}
        assert allocation["tokens"][0]["quantity"] == str(10 * 1000)
        assert allocation["tokens"][1]["quantity"] == str(5 * 1000)
        assert request["execute"] is False and request["provisioned"] is False
        banks = list(csv.DictReader(io.StringIO(archive.read("templates/bank_intake_31.csv").decode("utf-8-sig"))))
        assert len(banks) == 31 and len({row["slot"] for row in banks}) == 31
        assert all(row["status"] == "NOT_SUPPLIED" and not row["legal_bank_name"] for row in banks)
        pdf_names = [name for name in archive.namelist() if name.endswith(".pdf")]
        total_pages = 0
        for name in pdf_names:
            with pymupdf.open(stream=archive.read(name), filetype="pdf") as document:
                total_pages += len(document)
                for page in document:
                    assert "KORENATION" in page.get_text()
                    for word in page.get_text("words"):
                        assert page.rect.contains(pymupdf.Rect(word[:4])), (name, page.number)
                text = "".join(page.get_text() for page in document)
                assert "REQUESTED, NOT PROVISIONED" in text
                assert "-----BEGIN PRIVATE KEY-----" not in text
        with tempfile.TemporaryDirectory(prefix="matilda-package-check-") as temporary:
            archive.extractall(temporary)
            result = subprocess.run([sys.executable, "-m", "unittest", "discover", "-s", "tooling",
                                     "-p", "test_matilda.py", "-v"], cwd=temporary,
                                    capture_output=True, text=True, check=False)
            assert result.returncode == 0, result.stderr
            assert "Ran 10 tests" in result.stderr
    report = console.event("bundle.independent.validation", archive=archive_path.name, sha256=release["sha256"],
                           pdfCount=len(pdf_names), pageCount=total_pages, bankSlots=len(banks),
                           shippedTests="10 PASSED", inventoryAndHashes="PASS", EURAndTokenRequests="PASS",
                           allPageBounds="PASS", liveProvisioning=False, runtime=sys.version)
    archive_path.with_suffix(".verification.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()