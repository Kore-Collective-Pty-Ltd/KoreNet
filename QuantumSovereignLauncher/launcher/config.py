"""Boot sequence YAML configuration loader."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

import yaml

from .models import BootSequence, LayerDefinition, ServiceEntry


DEFAULT_BOOT_SEQUENCE_PATH = Path(__file__).parent.parent / "boot-sequence.yaml"


def load_boot_sequence(path: Optional[Path] = None) -> BootSequence:
    """Load and validate boot sequence from YAML file."""
    config_path = path or DEFAULT_BOOT_SEQUENCE_PATH
    if not config_path.exists():
        raise FileNotFoundError(f"Boot sequence config not found: {config_path}")

    with open(config_path, "r") as f:
        raw = yaml.safe_load(f)

    layers: list[LayerDefinition] = []
    for layer_raw in raw.get("layers", []):
        services = [ServiceEntry(**svc) for svc in layer_raw.pop("services", [])]
        layer = LayerDefinition(**layer_raw, services=services)
        layers.append(layer)

    return BootSequence(
        version=raw.get("version", "7.7.7"),
        name=raw.get("name", "QuantumSovereignLauncher"),
        layers=layers,
        pnr_preflight_url=raw.get("pnr_preflight_url", ""),
        servicebus_topic=raw.get("servicebus_topic", "korenet-infrastructure-errors"),
    )


def validate_boot_sequence(seq: BootSequence) -> list[str]:
    """Validate boot sequence for consistency. Returns list of warnings."""
    warnings: list[str] = []

    seen_services: set[str] = set()
    for layer in seq.layers:
        if not layer.services:
            warnings.append(f"Layer {layer.layer} ({layer.name}) has no services")
        for svc in layer.services:
            key = f"{svc.namespace}/{svc.k8s_name}"
            if key in seen_services:
                warnings.append(f"Duplicate service: {key} in layer {layer.layer}")
            seen_services.add(key)

    return warnings
