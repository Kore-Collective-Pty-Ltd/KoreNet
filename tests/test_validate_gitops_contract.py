from __future__ import annotations

from pathlib import Path

import yaml

from Scripts.validate_gitops_contract import validate_contract, validate_hydrated_images

REPO_ROOT = Path(__file__).resolve().parents[1]
RETIRED_CLUSTER_NAMES = {
    "aks-southafricanorth",
    "akskorenetcentral",
    "akskorenetnorth",
    "akskorenetsouth",
    "akskorenet-westcentralus",
}


def _write_contract(
    tmp_path: Path, *, revision: str = "a" * 40, tag: str = "77.7.39"
) -> tuple[Path, Path]:
    chart_root = Path("Infrastructure/helm/korenet-umbrella")
    values = tmp_path / chart_root / "charts" / "kore-aegis" / "values.yaml"
    values.parent.mkdir(parents=True)
    values.write_text(yaml.safe_dump({"image": {"tag": "old"}}), encoding="utf-8")
    application_set = (
        tmp_path
        / "deploy"
        / "korenet-prod"
        / "gitops"
        / "argocd-appset-multicluster.yaml"
    )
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
                                "helm": {
                                    "parameters": [
                                        {"name": "kore-aegis.image.tag", "value": tag}
                                    ]
                                },
                            }
                        }
                    }
                }
            }
        ),
        encoding="utf-8",
    )
    return application_set, chart_root


def test_accepts_pinned_revision_and_resolving_immutable_override(
    tmp_path: Path,
) -> None:
    application_set, chart_root = _write_contract(tmp_path)
    assert all(
        finding.status == "PASS"
        for finding in validate_contract(application_set, chart_root)
    )


def test_rejects_branch_revision(tmp_path: Path) -> None:
    application_set, chart_root = _write_contract(tmp_path, revision="main")
    findings = validate_contract(application_set, chart_root)
    assert any(
        finding.control == "gitops.pinned-revision" and finding.status == "FAIL"
        for finding in findings
    )


def test_rejects_floating_override_tag(tmp_path: Path) -> None:
    application_set, chart_root = _write_contract(tmp_path, tag="latest")
    findings = validate_contract(application_set, chart_root)
    assert any(
        finding.control == "gitops.immutable-image-tag" and finding.status == "FAIL"
        for finding in findings
    )


def test_subchart_condition_override_may_resolve_in_umbrella_values(
    tmp_path: Path,
) -> None:
    chart_root = Path("Infrastructure/helm/korenet-umbrella")
    subchart_values = (
        tmp_path / chart_root / "charts" / "banking-module" / "values.yaml"
    )
    subchart_values.parent.mkdir(parents=True)
    subchart_values.write_text(
        yaml.safe_dump({"image": {"tag": "old"}}), encoding="utf-8"
    )
    umbrella_values = tmp_path / chart_root / "values.yaml"
    umbrella_values.write_text(
        yaml.safe_dump({"banking-module": {"enabled": False}}), encoding="utf-8"
    )
    application_set = (
        tmp_path
        / "deploy"
        / "korenet-prod"
        / "gitops"
        / "argocd-appset-multicluster.yaml"
    )
    application_set.parent.mkdir(parents=True)
    application_set.write_text(
        yaml.safe_dump(
            {
                "spec": {
                    "template": {
                        "spec": {
                            "source": {
                                "path": chart_root.as_posix(),
                                "targetRevision": "a" * 40,
                                "helm": {
                                    "parameters": [
                                        {
                                            "name": "banking-module.enabled",
                                            "value": "false",
                                        }
                                    ]
                                },
                            }
                        }
                    }
                }
            }
        ),
        encoding="utf-8",
    )

    findings = validate_contract(application_set, chart_root)

    assert {
        "control": "gitops.override-resolves",
        "status": "PASS",
        "detail": "banking-module.enabled",
    } in [
        {"control": finding.control, "status": finding.status, "detail": finding.detail}
        for finding in findings
    ]


def test_umbrella_only_overrides_preserve_fail_closed_policy(tmp_path: Path) -> None:
    application_set, chart_root = _write_contract(tmp_path)
    umbrella_values = tmp_path / chart_root / "values.yaml"
    umbrella_values.write_text(
        yaml.safe_dump(
            {
                "migrationRunnerCron": {
                    "schedule": "0 2 * * *",
                    "image": {
                        "tag": "77.7.39",
                        "repository": "korenetsacr.azurecr.io/korenet/migration-runner",
                    },
                }
            }
        ),
        encoding="utf-8",
    )
    assert not (tmp_path / chart_root / "charts" / "migrationRunnerCron").exists()
    manifest = yaml.safe_load(application_set.read_text(encoding="utf-8"))
    helm = manifest["spec"]["template"]["spec"]["source"]["helm"]
    helm["parameters"] = [
        {"name": "migrationRunnerCron.schedule", "value": "0 0 * * *"},
        {"name": "migrationRunnerCron.image.tag", "value": "77.7.40"},
        {
            "name": "migrationRunnerCron.image.repository",
            "value": "korenetsacr.azurecr.io/korenet/migration-runner",
        },
    ]
    application_set.write_text(yaml.safe_dump(manifest), encoding="utf-8")
    assert all(
        finding.status == "PASS"
        for finding in validate_contract(application_set, chart_root)
    )

    # A missing key must still fail, and root-level image policy must still run.
    helm["parameters"].extend(
        [
            {"name": "migrationRunnerCron.unknown.path", "value": "anything"},
            {"name": "migrationRunnerCron.image.tag", "value": "latest"},
            {
                "name": "migrationRunnerCron.image.repository",
                "value": "korenetsaacr.azurecr.io/retired",
            },
        ]
    )
    application_set.write_text(yaml.safe_dump(manifest), encoding="utf-8")
    failures = {
        finding.control: finding.detail
        for finding in validate_contract(application_set, chart_root)
        if finding.status == "FAIL"
    }
    assert failures == {
        "gitops.override-resolves": "migrationRunnerCron.unknown.path: values key not found",
        "gitops.immutable-image-tag": "migrationRunnerCron.image.tag='latest'",
        "gitops.registry": "migrationRunnerCron.image.repository='korenetsaacr.azurecr.io/retired'",
    }


def test_hydrated_images_reject_legacy_registry_repository_and_tag(
    tmp_path: Path,
) -> None:
    values_file = tmp_path / "values.yaml"
    values_file.write_text(
        yaml.safe_dump(
            {
                "global": {
                    "services": {
                        "chartedImages": {
                            "legacy": {
                                "image": "korenetsaacr.azurecr.io/umbrella/api:prod"
                            }
                        }
                    }
                }
            }
        ),
        encoding="utf-8",
    )

    failed_controls = {
        finding.control
        for finding in validate_hydrated_images(values_file)
        if finding.status == "FAIL"
    }

    assert failed_controls == {
        "gitops.hydrated-registry",
        "gitops.retired-image-repository",
        "gitops.hydrated-image-reference",
    }


def test_production_hydrated_images_pass_policy() -> None:
    values_file = (
        REPO_ROOT / "deploy/korenet-prod/charts/korenet-umbrella/values.hydrated.yaml"
    )
    assert all(
        finding.status == "PASS" for finding in validate_hydrated_images(values_file)
    )


def test_application_set_targets_only_in_cluster_akskoreneet() -> None:
    application_set_path = (
        REPO_ROOT / "deploy/korenet-prod/gitops/argocd-appset-multicluster.yaml"
    )
    application_set = yaml.safe_load(application_set_path.read_text(encoding="utf-8"))

    elements = application_set["spec"]["generators"][0]["list"]["elements"]
    assert elements == [
        {
            "cluster": "akskoreneet",
            "region": "eastus",
            "class": "m",
            "server": "https://kubernetes.default.svc",
            "clusterOverlay": "akskoreneet-eastus",
        }
    ]
    application_set_text = application_set_path.read_text(encoding="utf-8")
    assert all(
        cluster_name not in application_set_text
        for cluster_name in RETIRED_CLUSTER_NAMES
    )


def test_argocd_bootstrap_has_no_retired_cluster_registration() -> None:
    workflow_path = REPO_ROOT / ".github/workflows/argocd-bootstrap.yml"
    workflow_text = workflow_path.read_text(encoding="utf-8")
    workflow = yaml.safe_load(workflow_text)

    inputs = workflow[True]["workflow_dispatch"]["inputs"]
    assert inputs["cluster_target"]["options"] == ["akskoreneet"]
    step_names = [
        step.get("name") for step in workflow["jobs"]["bootstrap-argocd"]["steps"]
    ]
    assert "Register remote AKS clusters with ArgoCD" not in step_names
    assert "REMOTE_CLUSTERS" not in workflow_text
    assert "argocd cluster add" not in workflow_text
    assert all(
        cluster_name not in workflow_text for cluster_name in RETIRED_CLUSTER_NAMES
    )


def test_umbrella_template_overrides_without_subchart(tmp_path: Path) -> None:
    app, root = _write_contract(tmp_path)
    values = {"migrationRunnerCron": {"image": {"tag": "v1"}, "schedule": "0 2 * * *"}}
    (tmp_path / root / "values.yaml").write_text(
        yaml.safe_dump(values), encoding="utf-8"
    )
    spec = yaml.safe_load(app.read_text(encoding="utf-8"))
    helm = spec["spec"]["template"]["spec"]["source"]["helm"]
    helm["parameters"] = [
        {"name": "migrationRunnerCron.image.tag", "value": "v2"},
        {"name": "migrationRunnerCron.schedule", "value": "0 3 * * *"},
    ]
    app.write_text(yaml.safe_dump(spec), encoding="utf-8")
    assert all(f.status == "PASS" for f in validate_contract(app, root))

    for key, value, control in [
        ("migrationRunnerCron.image.tag", "latest", "gitops.immutable-image-tag"),
        ("migrationRunnerCron.schedul", "x", "gitops.override-resolves"),
        ("unknown.schedule", "x", "gitops.override-resolves"),
    ]:
        helm["parameters"] = [{"name": key, "value": value}]
        app.write_text(yaml.safe_dump(spec), encoding="utf-8")
        assert any(
            f.control == control and f.status == "FAIL"
            for f in validate_contract(app, root)
        )
