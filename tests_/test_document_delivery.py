from pathlib import Path, PurePosixPath

import pytest
import yaml

from Scripts.document_delivery import publish_files
from Scripts.migrate_static_to_sharepoint import ALLOWED_ROOTS, destination_for


class SuccessfulSharePoint:
    def upload_file(self, path, doc_type, **kwargs):
        return {
            "success": True,
            "spUrl": f"https://4one7.sharepoint.com/sites/Docs/{Path(path).name}",
            "spItemId": "item-1",
            "folder": kwargs["sp_folder"],
        }


class FailedSharePoint:
    def upload_file(self, path, doc_type, **kwargs):
        return {"success": False, "spUrl": ""}


def test_publish_files_returns_source_linked_receipt(tmp_path: Path) -> None:
    document = tmp_path / "payroll.zip"
    document.write_bytes(b"verified")

    receipt = publish_files(
        [document],
        doc_type="pay_pack",
        sharepoint_folder="01 - Payment Packs/Payroll/2026-08-10",
        correlation_id="test-correlation",
        service=SuccessfulSharePoint(),
    )

    assert receipt.correlation_id == "test-correlation"
    assert receipt.docs_portal_url == "https://docs.korenet.cloud"
    assert receipt.documents[0].local_name == "payroll.zip"
    assert receipt.documents[0].sharepoint_url.startswith(
        "https://4one7.sharepoint.com/sites/Docs/"
    )
    assert len(receipt.documents[0].sha256) == 64


def test_publish_files_fails_closed_without_sharepoint_confirmation(
    tmp_path: Path,
) -> None:
    document = tmp_path / "payroll.zip"
    document.write_bytes(b"not-published")

    with pytest.raises(RuntimeError, match="did not confirm publication"):
        publish_files(
            [document],
            doc_type="pay_pack",
            sharepoint_folder="01 - Payment Packs/Payroll/2026-08-10",
            service=FailedSharePoint(),
        )


def test_payroll_artifacts_are_classified_for_sharepoint_migration() -> None:
    target = destination_for(
        PurePosixPath("artifacts/standard-bank-payroll-packs/Payroll_2026-08-10.zip")
    )

    assert target == (
        "06-Kore-Corpus/Artifacts/standard-bank-payroll-packs/Payroll_2026-08-10.zip"
    )


def test_generated_artifact_targets_exist_in_canonical_taxonomy() -> None:
    root = Path(__file__).resolve().parents[1]
    taxonomy_data = yaml.safe_load(
        (root / "korenet_portal/app/docvault/taxonomy.yaml").read_text(encoding="utf-8")
    )

    def folder_paths(nodes, prefix=""):
        paths = set()
        for node in nodes:
            path = f"{prefix}/{node['name']}" if prefix else node["name"]
            paths.add(path)
            paths.update(folder_paths(node.get("children", []), path))
        return paths

    canonical_paths = folder_paths(taxonomy_data["tree"])

    for destination_root in ALLOWED_ROOTS.values():
        assert destination_root in canonical_paths, destination_root

    for source in (
        "artifacts/standard-bank-payroll-packs/payroll.zip",
        "artifacts/reconciliation/result.json",
        "evidence/payroll/receipt.json",
    ):
        relative_path = PurePosixPath(source)
        target = destination_for(relative_path)
        assert target.startswith(f"{ALLOWED_ROOTS[relative_path.parts[0]]}/"), target
