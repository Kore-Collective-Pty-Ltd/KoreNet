"""Contract test for the KRPT trigger-registry config path chain (gap G-P0-020).

The live symptom (triggersConfigured=0) was misdiagnosed as a repository path
mismatch. The repository is correct, so the risk now is that someone "fixes" it
into the broken shape. This test pins every link of the chain:

    SENTINEL_CONFIG_PATH  ->  dirname(...)/krpt  ==  krpt volumeMount path
    krpt volumeMount      ->  configMap korenet-krpt-yaml
    sentinel volumeMount  ->  configMap korenet-sentinel-yaml == SENTINEL_CONFIG_PATH
    SentinelConfigLoader  ->  Path.Combine(dirname(base), "krpt", "triggers.yaml")

for BOTH the Helm chart and the raw services/sentinel-krpt-api/k8s.yaml manifest.
"""

from __future__ import annotations

import posixpath
import re
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
CHART = ROOT / "Infrastructure/helm/korenet-umbrella/charts/sentinel-krpt-api"
CHART_VALUES = CHART / "values.yaml"
CHART_DEPLOYMENT = CHART / "templates/deployment.yaml"
RAW_MANIFEST = ROOT / "services/sentinel-krpt-api/k8s.yaml"
CONFIG_LOADER = (
    ROOT
    / "services/sentinel-krpt-api/src/Sentinel.Krpt.Api/Config/SentinelConfigLoader.cs"
)

KRPT_CONFIGMAP = "korenet-krpt-yaml"
SENTINEL_CONFIGMAP = "korenet-sentinel-yaml"

_ACTION_ONLY = re.compile(r"^\s*\{\{-?.*-?\}\}\s*$")
_INLINE_ACTION = re.compile(r"\{\{-?.*?-?\}\}")


def _render_template(text: str) -> dict:
    """Load a Helm template as YAML by dropping control actions.

    Directive-only lines are removed; inline actions collapse to a placeholder
    scalar. Every literal key the contract cares about (env, volumeMounts,
    volumes) is static in this template, so the structure survives intact.
    """
    lines = [
        _INLINE_ACTION.sub("helmvalue", line)
        for line in text.splitlines()
        if not _ACTION_ONLY.match(line)
    ]
    return yaml.safe_load("\n".join(lines))


def _container(deployment: dict) -> dict:
    containers = deployment["spec"]["template"]["spec"]["containers"]
    assert len(containers) == 1, "expected a single sentinel-krpt-api container"
    return containers[0]


def _mount_path_for_configmap(deployment: dict, container: dict, configmap: str) -> str:
    volumes = deployment["spec"]["template"]["spec"]["volumes"]
    names = [
        volume["name"]
        for volume in volumes
        if (volume.get("configMap") or {}).get("name") == configmap
    ]
    assert len(names) == 1, f"expected exactly one volume backed by {configmap}"
    mounts = [
        mount["mountPath"]
        for mount in container["volumeMounts"]
        if mount["name"] == names[0]
    ]
    assert len(mounts) == 1, f"expected exactly one volumeMount for volume {names[0]}"
    return mounts[0]


def _env_value(container: dict, name: str) -> str:
    entries = [item for item in container["env"] if item.get("name") == name]
    assert len(entries) == 1, f"expected exactly one {name} env entry"
    return entries[0]["value"]


def _assert_path_chain(deployment: dict, container: dict, source: str) -> None:
    config_path = _env_value(container, "SENTINEL_CONFIG_PATH")
    sentinel_mount = _mount_path_for_configmap(
        deployment, container, SENTINEL_CONFIGMAP
    )
    krpt_mount = _mount_path_for_configmap(deployment, container, KRPT_CONFIGMAP)

    assert config_path == sentinel_mount, (
        f"{source}: SENTINEL_CONFIG_PATH={config_path} must equal the "
        f"{SENTINEL_CONFIGMAP} mountPath={sentinel_mount}"
    )
    derived = posixpath.join(posixpath.dirname(config_path), "krpt")
    assert derived == krpt_mount, (
        f"{source}: SentinelConfigLoader resolves KRPT triggers under {derived} "
        f"(dirname of SENTINEL_CONFIG_PATH={config_path}) but {KRPT_CONFIGMAP} is "
        f"mounted at {krpt_mount}; the trigger registry would load empty"
    )


def _helm_deployment() -> tuple[dict, dict]:
    values = yaml.safe_load(CHART_VALUES.read_text(encoding="utf-8"))
    deployment = _render_template(CHART_DEPLOYMENT.read_text(encoding="utf-8"))
    container = _container(deployment)
    # The chart renders .Values.env ahead of its literal env entries.
    container["env"] = list(values.get("env") or []) + list(container.get("env") or [])
    for key in ("volumeMounts", "volumes"):
        extra = values.get(key) or []
        target = deployment["spec"]["template"]["spec"] if key == "volumes" else container
        target[key] = list(target.get(key) or []) + list(extra)
    return deployment, container


def _raw_deployment() -> tuple[dict, dict]:
    docs = [
        doc
        for doc in yaml.safe_load_all(RAW_MANIFEST.read_text(encoding="utf-8"))
        if doc and doc.get("kind") == "Deployment"
    ]
    assert len(docs) == 1, "expected exactly one Deployment in k8s.yaml"
    return docs[0], _container(docs[0])


def test_helm_chart_krpt_path_chain_is_consistent():
    deployment, container = _helm_deployment()
    _assert_path_chain(deployment, container, "helm chart sentinel-krpt-api")


def test_raw_manifest_krpt_path_chain_is_consistent():
    deployment, container = _raw_deployment()
    _assert_path_chain(deployment, container, "services/sentinel-krpt-api/k8s.yaml")


def test_helm_and_raw_manifest_agree_on_the_same_paths():
    _, helm_container = _helm_deployment()
    _, raw_container = _raw_deployment()
    assert _env_value(helm_container, "SENTINEL_CONFIG_PATH") == _env_value(
        raw_container, "SENTINEL_CONFIG_PATH"
    )


def test_no_values_key_declares_an_unconsumed_mount_path():
    """A dead values key that looks authoritative is what caused the misdiagnosis."""
    values = yaml.safe_load(CHART_VALUES.read_text(encoding="utf-8"))
    template = CHART_DEPLOYMENT.read_text(encoding="utf-8")

    declared: list[tuple[str, str]] = []

    def walk(node, trail: str) -> None:
        if isinstance(node, dict):
            for key, value in node.items():
                if key == "mountPath" and isinstance(value, str):
                    declared.append((trail or "<root>", value))
                walk(value, f"{trail}.{key}" if trail else str(key))
        elif isinstance(node, list):
            for index, value in enumerate(node):
                walk(value, f"{trail}[{index}]")

    walk(values, "")

    consumed = {
        mount["mountPath"]
        for mount in _container(_render_template(template))["volumeMounts"]
    }
    # Values keys are only reachable if the template actually renders them.
    rendered_value_keys = {
        key for key in ("volumeMounts", "volumes") if f".Values.{key}" in template
    }

    for trail, mount_path in declared:
        root_key = trail.split(".", 1)[0].split("[", 1)[0]
        assert root_key in rendered_value_keys or mount_path in consumed, (
            f"values.yaml declares mountPath {mount_path} under '{trail}', but the "
            "deployment template never consumes it — a reader would believe this is "
            "the live mount path when it is inert"
        )


def test_config_loader_derives_krpt_path_from_the_sentinel_parent():
    source = CONFIG_LOADER.read_text(encoding="utf-8")
    assert re.search(
        r'Path\.Combine\(\s*Path\.GetDirectoryName\(_configBasePath\)[^;]*?"krpt"\s*,\s*"triggers\.yaml"\s*\)',
        source,
        re.DOTALL,
    ), (
        "SentinelConfigLoader must resolve KRPT triggers as "
        '<dirname(SENTINEL_CONFIG_PATH)>/krpt/triggers.yaml; the deployment mounts '
        "korenet-krpt-yaml at exactly that path"
    )


def test_live_mode_refuses_to_run_with_an_empty_trigger_registry():
    source = CONFIG_LOADER.read_text(encoding="utf-8")
    assert 'config.KrptTriggers.Krpt.Triggers.Count == 0' in source, (
        "LIVE mode must reject an empty KRPT trigger registry"
    )
    assert "krptPath" in source.split("public void Validate", 1)[1], (
        "the LIVE-mode failure must name the exact path it searched so the failure "
        "is diagnosable rather than silent"
    )
