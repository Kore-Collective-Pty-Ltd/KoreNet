"""Automatic rollback — scale-to-zero a failed layer's services."""

from __future__ import annotations

import structlog

from .models import LayerState, LayerStatus, ServiceState, ServiceStatus

logger = structlog.get_logger()


async def rollback_layer(layer_state: LayerState, *, force: bool = False) -> None:
    """Roll back all services in a failed layer by scaling to 0.

    In dry-run or when kubernetes client is unavailable, this logs
    the rollback intent without taking action.

    ``force=True`` rolls back every service in the layer regardless of its
    current status. This is used by the deliberate ``rollback`` CLI command,
    where the operator is taking a healthy, running layer down. The automatic
    failure path leaves ``force=False`` so only services that were still
    ``STARTING`` or already ``FAILED`` are scaled to 0.
    """
    layer_state.status = LayerStatus.ROLLED_BACK

    for svc_state in layer_state.services:
        if force or svc_state.status in (ServiceStatus.STARTING, ServiceStatus.FAILED):
            await _rollback_service(svc_state)


async def _rollback_service(svc_state: ServiceState) -> None:
    """Scale a single service deployment to 0 replicas."""
    svc = svc_state.entry

    try:
        from kubernetes import client as k8s_client
        from kubernetes import config as k8s_config

        try:
            k8s_config.load_incluster_config()
        except k8s_config.ConfigException:
            k8s_config.load_kube_config()

        apps_v1 = k8s_client.AppsV1Api()
        body = {"spec": {"replicas": 0}}
        apps_v1.patch_namespaced_deployment(
            name=svc.k8s_name,
            namespace=svc.namespace,
            body=body,
        )
        svc_state.status = ServiceStatus.ROLLED_BACK
        logger.info("service_rolled_back", service=svc.name, namespace=svc.namespace)

    except ImportError:
        logger.warning("kubernetes_client_unavailable", service=svc.name)
        svc_state.status = ServiceStatus.ROLLED_BACK

    except Exception as e:
        logger.error("rollback_failed", service=svc.name, error=str(e))
