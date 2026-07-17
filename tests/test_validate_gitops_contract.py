from __future__ import annotations

from pathlib import Path

import yaml

from Scripts.validate_gitops_contract import validate_contract


def _write_contract(tmp_path: Path, *, revision: str = "a" * 40, tag: str = "77.7.39") -> tuple[Path, Path]:
    chart_root = Path("Infrastructure/helm/korenet-umbrella")
    values = tmp_path / chart_root / "charts" / "kore-aegis" / "values.yaml"
    values.parent.mkdir(parents=True)
    values.write_text(yaml.safe_dump({"image": {"tag": "old"}}), encoding="utf-8")
    application_set = tmp_path / "deploy" / "korenet-prod" / "gitops" / "argocd-appset-multicluster.yaml"
    application_set.parent.mkdir(parents=True)
    application_set.write_text(
        yaml.safe_dump(
            {
                "spec": {
                    "template": {
                        "spec": {
                            "source": {
                                "path": chart_root.as_posix(),
                                "targetRevision": revision,
                                "helm": {"parameters": [{"name": "kore-aegis.image.tag", "value": tag}]},
                            }
                        }
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    return application_set, chart_root


def test_accepts_pinned_revision_and_resolving_immutable_override(tmp_path: Path) -> None:
    application_set, chart_root = _write_contract(tmp_path)
    assert all(finding.status == "PASS" for finding in validate_contract(application_set, chart_root))


def test_rejects_branch_revision(tmp_path: Path) -> None:
    application_set, chart_root = _write_contract(tmp_path, revision="main")
    findings = validate_contract(application_set, chart_root)
    assert any(finding.control == "gitops.pinned-revision" and finding.status == "FAIL" for finding in findings)


def test_rejects_floating_override_tag(tmp_path: Path) -> None:
    application_set, chart_root = _write_contract(tmp_path, tag="latest")
    findings = validate_contract(application_set, chart_root)
    assert any(finding.control == "gitops.immutable-image-tag" and finding.status == "FAIL" for finding in findings)