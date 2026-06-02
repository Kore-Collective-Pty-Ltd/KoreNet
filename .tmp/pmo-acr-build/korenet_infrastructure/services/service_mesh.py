"""
Service Mesh & Discovery — Round 9 Feature 8.

Service registry, health-based routing, circuit-breaking mesh,
service-to-service mTLS simulation, and topology visualization.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional


class ServiceStatus(Enum):
    REGISTERED = "REGISTERED"
    HEALTHY = "HEALTHY"
    DEGRADED = "DEGRADED"
    UNHEALTHY = "UNHEALTHY"
    DEREGISTERED = "DEREGISTERED"


class MeshProtocol(Enum):
    HTTP = "HTTP"
    GRPC = "GRPC"
    TCP = "TCP"
    WEBSOCKET = "WEBSOCKET"


class CircuitState(Enum):
    CLOSED = "CLOSED"
    OPEN = "OPEN"
    HALF_OPEN = "HALF_OPEN"


@dataclass
class MeshService:
    service_id: str
    name: str
    version: str = "1.0.0"
    host: str = "localhost"
    port: int = 8000
    protocol: MeshProtocol = MeshProtocol.HTTP
    status: ServiceStatus = ServiceStatus.REGISTERED
    tags: List[str] = field(default_factory=list)
    metadata: Dict[str, str] = field(default_factory=dict)
    health_endpoint: str = "/health"
    instances: int = 1
    total_requests: int = 0
    total_errors: int = 0
    avg_latency_ms: float = 0.0
    registered_at: str = ""
    last_heartbeat: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "service_id": self.service_id,
            "name": self.name,
            "version": self.version,
            "host": self.host,
            "port": self.port,
            "protocol": self.protocol.value,
            "status": self.status.value,
            "tags": self.tags,
            "metadata": self.metadata,
            "health_endpoint": self.health_endpoint,
            "instances": self.instances,
            "total_requests": self.total_requests,
            "total_errors": self.total_errors,
            "avg_latency_ms": self.avg_latency_ms,
            "registered_at": self.registered_at,
            "last_heartbeat": self.last_heartbeat,
        }


@dataclass
class ServiceRoute:
    route_id: str
    source_service: str
    destination_service: str
    circuit_state: CircuitState = CircuitState.CLOSED
    total_calls: int = 0
    failed_calls: int = 0
    timeout_ms: int = 5000
    retry_count: int = 3
    mtls_enabled: bool = True
    created_at: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "route_id": self.route_id,
            "source_service": self.source_service,
            "destination_service": self.destination_service,
            "circuit_state": self.circuit_state.value,
            "total_calls": self.total_calls,
            "failed_calls": self.failed_calls,
            "timeout_ms": self.timeout_ms,
            "retry_count": self.retry_count,
            "mtls_enabled": self.mtls_enabled,
            "created_at": self.created_at,
        }


@dataclass
class ServiceCall:
    call_id: str
    source_service: str
    destination_service: str
    route_id: str = ""
    success: bool = True
    latency_ms: float = 0.0
    status_code: int = 200
    timestamp: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "call_id": self.call_id,
            "source_service": self.source_service,
            "destination_service": self.destination_service,
            "route_id": self.route_id,
            "success": self.success,
            "latency_ms": self.latency_ms,
            "status_code": self.status_code,
            "timestamp": self.timestamp,
        }


class ServiceMeshManager:
    """Manages service registry, health routing, and mesh topology."""

    def __init__(self) -> None:
        self._services: Dict[str, MeshService] = {}
        self._routes: Dict[str, ServiceRoute] = {}
        self._calls: List[ServiceCall] = []
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def register_service(
        self,
        name: str,
        version: str = "1.0.0",
        host: str = "localhost",
        port: int = 8000,
        protocol: str = "HTTP",
        tags: Optional[List[str]] = None,
        metadata: Optional[Dict[str, str]] = None,
        instances: int = 1,
    ) -> MeshService:
        sid = f"SVC-{uuid.uuid4().hex[:10]}"
        now = datetime.now(timezone.utc).isoformat()
        service = MeshService(
            service_id=sid,
            name=name,
            version=version,
            host=host,
            port=port,
            protocol=MeshProtocol(protocol),
            status=ServiceStatus.HEALTHY,
            tags=tags or [],
            metadata=metadata or {},
            instances=instances,
            registered_at=now,
            last_heartbeat=now,
        )
        self._services[sid] = service
        return service

    def deregister_service(self, service_id: str) -> MeshService:
        if service_id not in self._services:
            raise ValueError(f"Service {service_id} not found")
        service = self._services[service_id]
        service.status = ServiceStatus.DEREGISTERED
        return service

    def heartbeat(self, service_id: str) -> MeshService:
        if service_id not in self._services:
            raise ValueError(f"Service {service_id} not found")
        service = self._services[service_id]
        service.last_heartbeat = datetime.now(timezone.utc).isoformat()
        if service.status == ServiceStatus.DEREGISTERED:
            pass
        else:
            error_rate = service.total_errors / max(service.total_requests, 1)
            if error_rate > 0.5:
                service.status = ServiceStatus.UNHEALTHY
            elif error_rate > 0.2:
                service.status = ServiceStatus.DEGRADED
            else:
                service.status = ServiceStatus.HEALTHY
        return service

    def create_route(
        self,
        source_service: str,
        destination_service: str,
        timeout_ms: int = 5000,
        retry_count: int = 3,
        mtls_enabled: bool = True,
    ) -> ServiceRoute:
        rid = f"MRT-{uuid.uuid4().hex[:10]}"
        now = datetime.now(timezone.utc).isoformat()
        route = ServiceRoute(
            route_id=rid,
            source_service=source_service,
            destination_service=destination_service,
            timeout_ms=timeout_ms,
            retry_count=retry_count,
            mtls_enabled=mtls_enabled,
            created_at=now,
        )
        self._routes[rid] = route
        return route

    def remove_route(self, route_id: str) -> ServiceRoute:
        if route_id not in self._routes:
            raise ValueError(f"Route {route_id} not found")
        return self._routes.pop(route_id)

    def invoke_service(
        self,
        source_service: str,
        destination_service: str,
    ) -> ServiceCall:
        cid = f"SCL-{uuid.uuid4().hex[:10]}"
        now = datetime.now(timezone.utc).isoformat()

        matched_route: Optional[ServiceRoute] = None
        for route in self._routes.values():
            if route.source_service == source_service and route.destination_service == destination_service:
                matched_route = route
                break

        if matched_route and matched_route.circuit_state == CircuitState.OPEN:
            call = ServiceCall(
                call_id=cid,
                source_service=source_service,
                destination_service=destination_service,
                route_id=matched_route.route_id,
                success=False,
                latency_ms=0.0,
                status_code=503,
                timestamp=now,
            )
            self._calls.append(call)
            return call

        dest_service: Optional[MeshService] = None
        for svc in self._services.values():
            if (svc.name == destination_service or svc.service_id == destination_service) and svc.status in (ServiceStatus.HEALTHY, ServiceStatus.DEGRADED):
                dest_service = svc
                break

        latency = round(25.0, 2)  # production: measure actual latency
        success = True  # production: real service call result
        status_code = 200

        if dest_service:
            dest_service.total_requests += 1
            if not success:
                dest_service.total_errors += 1
            dest_service.avg_latency_ms = (
                dest_service.avg_latency_ms * (dest_service.total_requests - 1) + latency
            ) / dest_service.total_requests

        if matched_route:
            matched_route.total_calls += 1
            if not success:
                matched_route.failed_calls += 1
                fail_rate = matched_route.failed_calls / matched_route.total_calls
                if fail_rate > 0.5 and matched_route.total_calls >= 5:
                    matched_route.circuit_state = CircuitState.OPEN

        call = ServiceCall(
            call_id=cid,
            source_service=source_service,
            destination_service=destination_service,
            route_id=matched_route.route_id if matched_route else "",
            success=success,
            latency_ms=latency,
            status_code=status_code,
            timestamp=now,
        )
        self._calls.append(call)
        return call

    def reset_circuit(self, route_id: str) -> ServiceRoute:
        if route_id not in self._routes:
            raise ValueError(f"Route {route_id} not found")
        route = self._routes[route_id]
        route.circuit_state = CircuitState.CLOSED
        route.failed_calls = 0
        return route

    def discover_service(self, name: str) -> List[MeshService]:
        return [
            s for s in self._services.values()
            if s.name == name and s.status in (ServiceStatus.HEALTHY, ServiceStatus.DEGRADED)
        ]

    def get_service(self, service_id: str) -> MeshService:
        if service_id not in self._services:
            raise ValueError(f"Service {service_id} not found")
        return self._services[service_id]

    def get_route(self, route_id: str) -> ServiceRoute:
        if route_id not in self._routes:
            raise ValueError(f"Route {route_id} not found")
        return self._routes[route_id]

    def list_services(self, status: Optional[str] = None, tag: Optional[str] = None) -> List[MeshService]:
        services = list(self._services.values())
        if status:
            services = [s for s in services if s.status.value == status]
        if tag:
            services = [s for s in services if tag in s.tags]
        return services

    def list_routes(self) -> List[ServiceRoute]:
        return list(self._routes.values())

    def list_calls(self, limit: int = 100) -> List[ServiceCall]:
        return self._calls[-limit:]

    def get_topology(self) -> Dict[str, Any]:
        nodes = [{"id": s.service_id, "name": s.name, "status": s.status.value} for s in self._services.values()]
        edges = [
            {
                "source": r.source_service,
                "target": r.destination_service,
                "circuit": r.circuit_state.value,
                "calls": r.total_calls,
            }
            for r in self._routes.values()
        ]
        return {"nodes": nodes, "edges": edges}

    def get_dashboard(self) -> Dict[str, Any]:
        total_calls = len(self._calls)
        failed_calls = sum(1 for c in self._calls if not c.success)
        return {
            "total_services": len(self._services),
            "healthy": sum(1 for s in self._services.values() if s.status == ServiceStatus.HEALTHY),
            "degraded": sum(1 for s in self._services.values() if s.status == ServiceStatus.DEGRADED),
            "unhealthy": sum(1 for s in self._services.values() if s.status == ServiceStatus.UNHEALTHY),
            "total_routes": len(self._routes),
            "circuits_open": sum(1 for r in self._routes.values() if r.circuit_state == CircuitState.OPEN),
            "total_calls": total_calls,
            "failed_calls": failed_calls,
            "success_rate": round((total_calls - failed_calls) / max(total_calls, 1) * 100, 2),
            "avg_latency_ms": round(sum(c.latency_ms for c in self._calls) / max(total_calls, 1), 2),
            "initialized_at": self._initialized_at,
        }
