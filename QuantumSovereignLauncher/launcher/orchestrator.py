"""Main boot sequencer — orchestrates layer-by-layer sovereign stack launch."""

from __future__ import annotations

import asyncio
import uuid
from datetime import datetime, timezone
from typing import Optional

import httpx
import structlog

from .config import load_boot_sequence
from .events import EventPublisher
from .health import check_service_health
from .models import (
    BootSequence,
    LaunchEvent,
    LaunchPhase,
    LaunchState,
    LayerDefinition,
    LayerState,
    LayerStatus,
    ServiceEntry,
    ServiceState,
    ServiceStatus,
)
from .prerequisites import PreflightResult, run_preflight
from .rollback import rollback_layer

logger = structlog.get_logger()


class SovereignOrchestrator:
    """Layer-by-layer sovereign stack orchestrator with health gates."""

    def __init__(
        self,
        boot_sequence: Optional[BootSequence] = None,
        event_publisher: Optional[EventPublisher] = None,
        dry_run: bool = False,
    ):
        self.boot_sequence = boot_sequence or load_boot_sequence()
        self.events = event_publisher
        self.dry_run = dry_run
        self.state = LaunchState(
            correlation_id=str(uuid.uuid4()),
            total_services=sum(
                len(layer.services) for layer in self.boot_sequence.layers
            ),
        )

    async def launch(self) -> LaunchState:
        """Execute full sovereign stack launch sequence."""
        self.state.phase = LaunchPhase.PREFLIGHT
        self.state.started_at = datetime.now(timezone.utc)
        await self._emit("launch.started", severity="HIGH", detail={"dry_run": self.dry_run})

        logger.info(
            "sovereign_launch_initiated",
            correlation_id=self.state.correlation_id,
            total_layers=len(self.boot_sequence.layers),
            total_services=self.state.total_services,
            dry_run=self.dry_run,
        )

        # Preflight checks
        preflight = await run_preflight(self.boot_sequence)
        if not preflight.passed:
            self.state.phase = LaunchPhase.FAILED
            await self._emit("preflight.failed", severity="CRITICAL", detail={"errors": preflight.errors})
            logger.error("preflight_failed", errors=preflight.errors)
            return self.state

        self.state.phase = LaunchPhase.LAUNCHING

        # Boot layer by layer
        async with httpx.AsyncClient(timeout=15.0) as client:
            for layer_def in self.boot_sequence.layers:
                layer_state = LayerState(definition=layer_def)
                layer_state.services = [ServiceState(entry=svc) for svc in layer_def.services]
                self.state.layers.append(layer_state)

                success = await self._launch_layer(layer_state, client)
                if not success:
                    self.state.phase = LaunchPhase.FAILED
                    await self._emit(
                        "launch.failed",
                        severity="CRITICAL",
                        layer=layer_def.layer,
                        detail={"failed_layer": layer_def.name},
                    )
                    return self.state

        self.state.phase = LaunchPhase.HEALTHY
        self.state.completed_at = datetime.now(timezone.utc)
        await self._emit("launch.completed", severity="HIGH", detail={
            "readiness_pct": self.state.readiness_pct,
            "duration_s": (self.state.completed_at - self.state.started_at).total_seconds(),
        })

        logger.info(
            "sovereign_launch_complete",
            correlation_id=self.state.correlation_id,
            readiness_pct=self.state.readiness_pct,
        )
        return self.state

    async def _launch_layer(self, layer_state: LayerState, client: httpx.AsyncClient) -> bool:
        """Launch all services in a layer and wait for health gate."""
        layer_def = layer_state.definition
        layer_state.status = LayerStatus.IN_PROGRESS
        layer_state.started_at = datetime.now(timezone.utc)

        await self._emit("layer.starting", layer=layer_def.layer, detail={"name": layer_def.name})
        logger.info("layer_starting", layer=layer_def.layer, name=layer_def.name, services=len(layer_def.services))

        if self.dry_run:
            for svc_state in layer_state.services:
                svc_state.status = ServiceStatus.HEALTHY
                self.state.healthy_services += 1
            layer_state.status = LayerStatus.HEALTHY
            layer_state.completed_at = datetime.now(timezone.utc)
            return True

        # Scale up services in parallel within the layer
        if layer_def.parallel:
            tasks = [self._start_and_wait(svc_state, client, layer_def.gate_timeout_seconds) for svc_state in layer_state.services]
            results = await asyncio.gather(*tasks, return_exceptions=True)
        else:
            results = []
            for svc_state in layer_state.services:
                result = await self._start_and_wait(svc_state, client, layer_def.gate_timeout_seconds)
                results.append(result)

        # Evaluate layer health
        critical_failures = [
            svc_state for svc_state in layer_state.services
            if svc_state.status == ServiceStatus.FAILED and svc_state.entry.critical
        ]

        if critical_failures:
            layer_state.status = LayerStatus.FAILED
            failed_names = [s.entry.name for s in critical_failures]
            logger.error("layer_failed", layer=layer_def.layer, failed=failed_names)
            await self._emit("layer.failed", severity="CRITICAL", layer=layer_def.layer, detail={"failed": failed_names})

            # Rollback this layer
            await rollback_layer(layer_state)
            return False

        layer_state.status = LayerStatus.HEALTHY
        layer_state.completed_at = datetime.now(timezone.utc)
        await self._emit("layer.healthy", layer=layer_def.layer, detail={"name": layer_def.name})
        logger.info("layer_healthy", layer=layer_def.layer, name=layer_def.name)
        return True

    async def _start_and_wait(
        self,
        svc_state: ServiceState,
        client: httpx.AsyncClient,
        timeout_seconds: int,
    ) -> bool:
        """Start a service and wait for it to become healthy."""
        svc = svc_state.entry
        svc_state.status = ServiceStatus.STARTING
        svc_state.started_at = datetime.now(timezone.utc)

        # Poll health until timeout
        deadline = asyncio.get_event_loop().time() + timeout_seconds
        poll_interval = 5.0

        while asyncio.get_event_loop().time() < deadline:
            svc_state.attempts += 1
            result = await check_service_health(svc, client)
            svc_state.health = result

            if result.healthy:
                svc_state.status = ServiceStatus.HEALTHY
                svc_state.healthy_at = datetime.now(timezone.utc)
                self.state.healthy_services += 1
                logger.info("service_healthy", service=svc.name, namespace=svc.namespace, latency_ms=result.latency_ms)
                return True

            await asyncio.sleep(poll_interval)

        # Timeout
        svc_state.status = ServiceStatus.FAILED
        logger.warning("service_timeout", service=svc.name, namespace=svc.namespace, timeout_s=timeout_seconds)
        return False

    async def _emit(self, event_type: str, severity: str = "INFO", layer: Optional[int] = None, detail: Optional[dict] = None):
        """Emit a launch lifecycle event."""
        if self.events:
            event = LaunchEvent(
                correlation_id=self.state.correlation_id,
                event_type=event_type,
                severity=severity,
                layer=layer,
                detail=detail or {},
            )
            await self.events.publish(event)
