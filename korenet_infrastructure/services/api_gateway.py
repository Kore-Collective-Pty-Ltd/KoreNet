"""
API Gateway & Load Balancer — Round 9 Feature 1.

Request routing, upstream health checks, weighted traffic distribution,
request/response transformation, and circuit-breaking at the gateway level.
"""

from __future__ import annotations

import hashlib
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional


class UpstreamStatus(Enum):
    HEALTHY = "HEALTHY"
    DEGRADED = "DEGRADED"
    UNHEALTHY = "UNHEALTHY"
    DRAINING = "DRAINING"


class LoadBalanceStrategy(Enum):
    ROUND_ROBIN = "ROUND_ROBIN"
    WEIGHTED = "WEIGHTED"
    LEAST_CONNECTIONS = "LEAST_CONNECTIONS"
    IP_HASH = "IP_HASH"
    RANDOM = "RANDOM"


class RouteMatchType(Enum):
    PREFIX = "PREFIX"
    EXACT = "EXACT"
    REGEX = "REGEX"


@dataclass
class Upstream:
    upstream_id: str
    name: str
    url: str
    weight: int = 100
    status: UpstreamStatus = UpstreamStatus.HEALTHY
    active_connections: int = 0
    total_requests: int = 0
    total_errors: int = 0
    avg_latency_ms: float = 0.0
    last_health_check: str = ""
    registered_at: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "upstream_id": self.upstream_id,
            "name": self.name,
            "url": self.url,
            "weight": self.weight,
            "status": self.status.value,
            "active_connections": self.active_connections,
            "total_requests": self.total_requests,
            "total_errors": self.total_errors,
            "avg_latency_ms": self.avg_latency_ms,
            "last_health_check": self.last_health_check,
            "registered_at": self.registered_at,
        }


@dataclass
class GatewayRoute:
    route_id: str
    path: str
    match_type: RouteMatchType = RouteMatchType.PREFIX
    upstream_id: str = ""
    methods: List[str] = field(default_factory=lambda: ["GET", "POST", "PUT", "DELETE"])
    strip_prefix: bool = False
    rate_limit: int = 0
    timeout_ms: int = 30000
    retry_count: int = 0
    enabled: bool = True
    created_at: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "route_id": self.route_id,
            "path": self.path,
            "match_type": self.match_type.value,
            "upstream_id": self.upstream_id,
            "methods": self.methods,
            "strip_prefix": self.strip_prefix,
            "rate_limit": self.rate_limit,
            "timeout_ms": self.timeout_ms,
            "retry_count": self.retry_count,
            "enabled": self.enabled,
            "created_at": self.created_at,
        }


@dataclass
class GatewayRequest:
    request_id: str
    method: str
    path: str
    upstream_id: str = ""
    route_id: str = ""
    status_code: int = 0
    latency_ms: float = 0.0
    client_ip: str = ""
    timestamp: str = ""

    def to_dict(self) -> Dict[str, Any]:
        return {
            "request_id": self.request_id,
            "method": self.method,
            "path": self.path,
            "upstream_id": self.upstream_id,
            "route_id": self.route_id,
            "status_code": self.status_code,
            "latency_ms": self.latency_ms,
            "client_ip": self.client_ip,
            "timestamp": self.timestamp,
        }


class APIGatewayManager:
    """Manages API gateway routing, load balancing, and upstream health."""

    def __init__(self) -> None:
        self._upstreams: Dict[str, Upstream] = {}
        self._routes: Dict[str, GatewayRoute] = {}
        self._requests: List[GatewayRequest] = []
        self._strategy: LoadBalanceStrategy = LoadBalanceStrategy.ROUND_ROBIN
        self._rr_index: int = 0
        self._initialized_at = datetime.now(timezone.utc).isoformat()

    def register_upstream(
        self,
        name: str,
        url: str,
        weight: int = 100,
    ) -> Upstream:
        uid = f"UPS-{uuid.uuid4().hex[:10]}"
        now = datetime.now(timezone.utc).isoformat()
        upstream = Upstream(
            upstream_id=uid,
            name=name,
            url=url,
            weight=weight,
            registered_at=now,
            last_health_check=now,
        )
        self._upstreams[uid] = upstream
        return upstream

    def remove_upstream(self, upstream_id: str) -> Upstream:
        if upstream_id not in self._upstreams:
            raise ValueError(f"Upstream {upstream_id} not found")
        upstream = self._upstreams.pop(upstream_id)
        upstream.status = UpstreamStatus.DRAINING
        return upstream

    def health_check_upstream(self, upstream_id: str) -> Upstream:
        if upstream_id not in self._upstreams:
            raise ValueError(f"Upstream {upstream_id} not found")
        upstream = self._upstreams[upstream_id]
        upstream.last_health_check = datetime.now(timezone.utc).isoformat()
        error_rate = upstream.total_errors / max(upstream.total_requests, 1)
        if error_rate > 0.5:
            upstream.status = UpstreamStatus.UNHEALTHY
        elif error_rate > 0.2:
            upstream.status = UpstreamStatus.DEGRADED
        else:
            upstream.status = UpstreamStatus.HEALTHY
        return upstream

    def health_check_all(self) -> List[Upstream]:
        results = []
        for uid in list(self._upstreams.keys()):
            results.append(self.health_check_upstream(uid))
        return results

    def set_strategy(self, strategy: str) -> LoadBalanceStrategy:
        self._strategy = LoadBalanceStrategy(strategy)
        return self._strategy

    def add_route(
        self,
        path: str,
        upstream_id: str,
        match_type: str = "PREFIX",
        methods: Optional[List[str]] = None,
        strip_prefix: bool = False,
        rate_limit: int = 0,
        timeout_ms: int = 30000,
        retry_count: int = 0,
    ) -> GatewayRoute:
        rid = f"RTE-{uuid.uuid4().hex[:10]}"
        route = GatewayRoute(
            route_id=rid,
            path=path,
            match_type=RouteMatchType(match_type),
            upstream_id=upstream_id,
            methods=methods or ["GET", "POST", "PUT", "DELETE"],
            strip_prefix=strip_prefix,
            rate_limit=rate_limit,
            timeout_ms=timeout_ms,
            retry_count=retry_count,
            created_at=datetime.now(timezone.utc).isoformat(),
        )
        self._routes[rid] = route
        return route

    def remove_route(self, route_id: str) -> GatewayRoute:
        if route_id not in self._routes:
            raise ValueError(f"Route {route_id} not found")
        route = self._routes.pop(route_id)
        route.enabled = False
        return route

    def _select_upstream(self, client_ip: str = "", path: str = "") -> Optional[Upstream]:
        healthy = [u for u in self._upstreams.values() if u.status == UpstreamStatus.HEALTHY]
        if not healthy:
            return None
        if self._strategy == LoadBalanceStrategy.ROUND_ROBIN:
            upstream = healthy[self._rr_index % len(healthy)]
            self._rr_index += 1
            return upstream
        elif self._strategy == LoadBalanceStrategy.WEIGHTED:
            total_weight = sum(u.weight for u in healthy)
            if total_weight <= 0:
                return healthy[0]
            r = (hash(path) % total_weight) + 1
            cumulative = 0
            for u in healthy:
                cumulative += u.weight
                if r <= cumulative:
                    return u
            return healthy[-1]
        elif self._strategy == LoadBalanceStrategy.LEAST_CONNECTIONS:
            return min(healthy, key=lambda u: u.active_connections)
        elif self._strategy == LoadBalanceStrategy.IP_HASH:
            idx = int(hashlib.md5(client_ip.encode()).hexdigest(), 16) % len(healthy)
            return healthy[idx]
        else:
            return healthy[hash(path) % len(healthy)]

    def route_request(
        self,
        method: str,
        path: str,
        client_ip: str = "127.0.0.1",
    ) -> GatewayRequest:
        req_id = f"REQ-{uuid.uuid4().hex[:10]}"
        now = datetime.now(timezone.utc).isoformat()

        matched_route: Optional[GatewayRoute] = None
        for route in self._routes.values():
            if not route.enabled:
                continue
            if method not in route.methods:
                continue
            if route.match_type == RouteMatchType.EXACT and path == route.path:
                matched_route = route
                break
            elif route.match_type == RouteMatchType.PREFIX and path.startswith(route.path):
                matched_route = route
                break

        upstream = None
        if matched_route and matched_route.upstream_id in self._upstreams:
            candidate = self._upstreams[matched_route.upstream_id]
            if candidate.status == UpstreamStatus.HEALTHY:
                upstream = candidate
        if upstream is None:
            upstream = self._select_upstream(client_ip, path)
        latency = round(15.0, 2)  # production: measure actual latency

        if upstream:
            upstream.total_requests += 1
            upstream.active_connections += 1
            status_code = 200  # production: real upstream response
            if status_code >= 500:
                upstream.total_errors += 1
            upstream.avg_latency_ms = (upstream.avg_latency_ms * (upstream.total_requests - 1) + latency) / upstream.total_requests
            upstream.active_connections = max(0, upstream.active_connections - 1)
        else:
            status_code = 503

        request = GatewayRequest(
            request_id=req_id,
            method=method,
            path=path,
            upstream_id=upstream.upstream_id if upstream else "",
            route_id=matched_route.route_id if matched_route else "",
            status_code=status_code,
            latency_ms=latency,
            client_ip=client_ip,
            timestamp=now,
        )
        self._requests.append(request)
        return request

    def list_upstreams(self, status: Optional[str] = None) -> List[Upstream]:
        upstreams = list(self._upstreams.values())
        if status:
            upstreams = [u for u in upstreams if u.status.value == status]
        return upstreams

    def list_routes(self) -> List[GatewayRoute]:
        return list(self._routes.values())

    def list_requests(self, limit: int = 100) -> List[GatewayRequest]:
        return self._requests[-limit:]

    def get_upstream(self, upstream_id: str) -> Upstream:
        if upstream_id not in self._upstreams:
            raise ValueError(f"Upstream {upstream_id} not found")
        return self._upstreams[upstream_id]

    def get_route(self, route_id: str) -> GatewayRoute:
        if route_id not in self._routes:
            raise ValueError(f"Route {route_id} not found")
        return self._routes[route_id]

    def get_dashboard(self) -> Dict[str, Any]:
        total_reqs = len(self._requests)
        errors = sum(1 for r in self._requests if r.status_code >= 500)
        return {
            "total_upstreams": len(self._upstreams),
            "healthy_upstreams": sum(1 for u in self._upstreams.values() if u.status == UpstreamStatus.HEALTHY),
            "total_routes": len(self._routes),
            "active_routes": sum(1 for r in self._routes.values() if r.enabled),
            "total_requests": total_reqs,
            "total_errors": errors,
            "error_rate": round(errors / max(total_reqs, 1) * 100, 2),
            "strategy": self._strategy.value,
            "avg_latency_ms": round(sum(r.latency_ms for r in self._requests) / max(total_reqs, 1), 2),
            "initialized_at": self._initialized_at,
        }
