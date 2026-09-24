"""Click CLI for the Quantum Sovereign Global System Launcher."""

from __future__ import annotations

import asyncio
import sys

import click
import structlog

structlog.configure(
    processors=[
        structlog.stdlib.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.dev.ConsoleRenderer(),
    ]
)

logger = structlog.get_logger()


@click.group()
@click.version_option(version="7.7.7", prog_name="quantum-sovereign-launcher")
def main():
    """Quantum Sovereign Global System Launcher — full sovereign stack orchestrator."""
    pass


@main.command()
@click.option("--config", "-c", default=None, help="Path to boot-sequence.yaml")
def validate(config):
    """Validate prerequisites and boot sequence without launching."""
    from pathlib import Path

    from .config import load_boot_sequence, validate_boot_sequence
    from .prerequisites import run_preflight

    click.echo("╔══════════════════════════════════════════════════════════════╗")
    click.echo("║  QUANTUM SOVEREIGN GLOBAL SYSTEM LAUNCHER — PREFLIGHT      ║")
    click.echo("╚══════════════════════════════════════════════════════════════╝")
    click.echo()

    path = Path(config) if config else None
    seq = load_boot_sequence(path)

    # Validate config
    warnings = validate_boot_sequence(seq)
    for w in warnings:
        click.echo(f"  ⚠ {w}")

    click.echo(
        f"  ✓ Boot sequence loaded: {len(seq.layers)} layers, "
        f"{sum(len(l.services) for l in seq.layers)} services"
    )

    # Run preflight
    result = asyncio.run(run_preflight(seq))

    for err in result.errors:
        click.echo(f"  ✗ {err}")
    for warn in result.warnings:
        click.echo(f"  ⚠ {warn}")

    if result.passed:
        click.echo()
        click.echo("  ✓ PREFLIGHT PASSED — sovereign stack ready for launch")
        sys.exit(0)
    else:
        click.echo()
        click.echo("  ✗ PREFLIGHT FAILED — resolve errors above before launching")
        sys.exit(1)


@main.command()
@click.option("--config", "-c", default=None, help="Path to boot-sequence.yaml")
@click.option(
    "--dry-run", is_flag=True, help="Simulate launch without scaling services"
)
@click.option(
    "--layer", "-l", type=int, default=None, help="Launch up to this layer only"
)
def launch(config, dry_run, layer):
    """Launch the full sovereign stack in dependency order."""
    from pathlib import Path

    from .config import load_boot_sequence
    from .events import EventPublisher
    from .orchestrator import SovereignOrchestrator

    click.echo("╔══════════════════════════════════════════════════════════════╗")
    click.echo("║  QUANTUM SOVEREIGN GLOBAL SYSTEM LAUNCHER — GENESIS        ║")
    click.echo("╚══════════════════════════════════════════════════════════════╝")
    click.echo()

    path = Path(config) if config else None
    seq = load_boot_sequence(path)

    if layer is not None:
        seq.layers = [l for l in seq.layers if l.layer <= layer]
        click.echo(f"  ▶ Launching layers 0-{layer} ({len(seq.layers)} layers)")
    else:
        click.echo(f"  ▶ Launching full sovereign stack ({len(seq.layers)} layers)")

    if dry_run:
        click.echo("  ⚡ DRY RUN MODE — no services will be scaled")

    click.echo()

    events = EventPublisher()
    orchestrator = SovereignOrchestrator(
        boot_sequence=seq,
        event_publisher=events,
        dry_run=dry_run,
    )

    state = asyncio.run(orchestrator.launch())

    # Print summary
    click.echo()
    click.echo(
        f"  {'✓' if state.phase == 'healthy' else '✗'} Launch {state.phase.upper()}"
    )
    click.echo(f"  Services: {state.healthy_services}/{state.total_services} healthy")
    click.echo(f"  Readiness: {state.readiness_pct:.1f}%")
    click.echo(f"  Correlation: {state.correlation_id}")

    for layer_state in state.layers:
        healthy = sum(1 for s in layer_state.services if s.status == "healthy")
        total = len(layer_state.services)
        icon = "✓" if layer_state.status == "healthy" else "✗"
        click.echo(
            f"    {icon} Layer {layer_state.definition.layer}: {layer_state.definition.name} [{healthy}/{total}]"
        )

    sys.exit(0 if state.phase == "healthy" else 1)


@main.command()
@click.option("--config", "-c", default=None, help="Path to boot-sequence.yaml")
def status(config):
    """Show current fleet health status."""
    from pathlib import Path

    from .config import load_boot_sequence
    from .fleet_status import FleetStatus

    click.echo("╔══════════════════════════════════════════════════════════════╗")
    click.echo("║  QUANTUM SOVEREIGN GLOBAL SYSTEM — FLEET STATUS            ║")
    click.echo("╚══════════════════════════════════════════════════════════════╝")
    click.echo()

    path = Path(config) if config else None
    seq = load_boot_sequence(path)
    fleet = FleetStatus(seq)
    summary = asyncio.run(fleet.refresh())

    fleet_summary = fleet.get_summary()
    click.echo(f"  Fleet Readiness: {fleet_summary['readiness_pct']}%")
    click.echo(
        f"  Services: {fleet_summary['healthy_services']}/{fleet_summary['total_services']}"
    )
    click.echo()

    for layer in fleet_summary["layers"]:
        icon = (
            "✓"
            if layer["healthy"] == layer["total"]
            else "◐" if layer["healthy"] > 0 else "✗"
        )
        click.echo(
            f"    {icon} Layer {layer['layer']}: {layer['name']} [{layer['healthy']}/{layer['total']}]"
        )


@main.command()
@click.option("--config", "-c", default=None, help="Path to boot-sequence.yaml")
@click.option(
    "--layer", "-l", type=int, required=True, help="Layer number to roll back"
)
@click.option(
    "--dry-run", is_flag=True, help="Report the rollback plan without scaling services"
)
def rollback(config, layer, dry_run):
    """Roll back a specific layer (scale its services to 0)."""
    from pathlib import Path

    from .config import load_boot_sequence
    from .models import LayerState, ServiceState, ServiceStatus
    from .rollback import rollback_layer

    click.echo(f"  ⚠ Rolling back Layer {layer}...")

    path = Path(config) if config else None
    seq = load_boot_sequence(path)

    layer_def = next((ld for ld in seq.layers if ld.layer == layer), None)
    if layer_def is None:
        available = ", ".join(str(ld.layer) for ld in seq.layers) or "none"
        click.echo(
            f"  ✗ Layer {layer} not found in boot sequence (defined: {available})"
        )
        sys.exit(1)

    layer_state = LayerState(definition=layer_def)
    layer_state.services = [ServiceState(entry=svc) for svc in layer_def.services]
    total = len(layer_state.services)

    if dry_run:
        click.echo("  ⚡ DRY RUN MODE — no services will be scaled")
        for svc_state in layer_state.services:
            svc = svc_state.entry
            click.echo(f"    ✓ would scale {svc.namespace}/{svc.k8s_name} to 0")
        click.echo(
            f"  ✓ Layer {layer} ({layer_def.name}): "
            f"{total} service(s) would be scaled to 0"
        )
        sys.exit(0)

    asyncio.run(rollback_layer(layer_state, force=True))

    rolled = sum(
        1 for s in layer_state.services if s.status == ServiceStatus.ROLLED_BACK
    )
    click.echo(
        f"  ✓ Layer {layer} ({layer_def.name}) rolled back: "
        f"{rolled}/{total} service(s) scaled to 0"
    )
    sys.exit(0 if rolled == total else 1)


if __name__ == "__main__":
    main()
