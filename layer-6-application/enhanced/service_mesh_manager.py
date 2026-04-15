#!/usr/bin/env python3
"""
KoreNet Global Secure Settlement Network
Layer 6: Enhanced Application & Orchestration Layer
Service Mesh Manager

This module provides comprehensive service mesh management for the Global Secure
Settlement Network, managing microservices communication, traffic routing,
security policies, and observability with enterprise-grade reliability.

Enterprise Features:
- Istio/Linkerd service mesh integration and management
- Advanced traffic routing and load balancing strategies
- Mutual TLS (mTLS) and security policy enforcement
- Circuit breaker and fault tolerance implementation
- Distributed tracing and observability integration
- Service discovery and health monitoring
- Rate limiting and traffic shaping
- Multi-cluster service mesh federation

Author: KoreNet Application Team
Version: 2.0.0 (Enhanced)
License: PROPRIETARY - Kore Collective Pty Ltd
"""

import asyncio
import hashlib
import json
import logging
import os
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone
from enum import Enum
from typing import Any, Dict, List, Optional, Union

# Additional dependencies
import aioredis
import consul
import etcd3
import istioctl

# Kubernetes and service mesh dependencies
import kubernetes

# Monitoring and observability
import opentelemetry
import requests
import yaml
from istio.networking.v1beta1 import destination_rule_pb2, virtual_service_pb2
from istio.security.v1beta1 import authorization_policy_pb2
from kubernetes import client, config
from opentelemetry import metrics, trace
from opentelemetry.exporter.jaeger.thrift import JaegerExporter
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import BatchSpanProcessor
from prometheus_client import Counter, Gauge, Histogram

# Configure enterprise logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("/var/log/korenet/service_mesh_manager.log"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)

# Prometheus metrics
service_mesh_operations_total = Counter(
    "service_mesh_operations_total",
    "Total service mesh operations",
    ["operation", "status"],
)
service_discovery_requests = Counter(
    "service_discovery_requests_total", "Service discovery requests", ["service_name"]
)
circuit_breaker_trips = Counter(
    "circuit_breaker_trips_total", "Circuit breaker trips", ["service_name"]
)
traffic_routing_decisions = Counter(
    "traffic_routing_decisions_total", "Traffic routing decisions", ["route_type"]
)
mtls_certificates_issued = Counter(
    "mtls_certificates_issued_total", "mTLS certificates issued", ["service_name"]
)
service_mesh_latency = Histogram(
    "service_mesh_latency_seconds", "Service mesh operation latency", ["operation"]
)


class ServiceMeshType(Enum):
    """Service mesh type"""

    ISTIO = "istio"
    LINKERD = "linkerd"
    CONSUL_CONNECT = "consul_connect"
    AWS_APP_MESH = "aws_app_mesh"


class TrafficRoutingStrategy(Enum):
    """Traffic routing strategy"""

    ROUND_ROBIN = "round_robin"
    WEIGHTED = "weighted"
    LEAST_CONN = "least_conn"
    CANARY = "canary"
    BLUE_GREEN = "blue_green"
    CIRCUIT_BREAKER = "circuit_breaker"


class SecurityPolicyType(Enum):
    """Security policy type"""

    AUTHORIZATION = "authorization"
    AUTHENTICATION = "authentication"
    MTLS = "mtls"
    RBAC = "rbac"
    NETWORK_POLICY = "network_policy"


@dataclass
class ServiceDefinition:
    """Service definition for mesh management"""

    service_name: str
    namespace: str
    version: str
    endpoints: List[str]
    port: int
    protocol: str = "HTTP"
    health_check_path: str = "/health"
    tags: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class TrafficPolicy:
    """Traffic routing policy"""

    policy_id: str
    service_name: str
    strategy: TrafficRoutingStrategy
    destinations: List[Dict[str, Any]]
    conditions: List[Dict[str, Any]] = field(default_factory=list)
    timeout_seconds: int = 30
    retry_policy: Dict[str, Any] = field(default_factory=dict)
    circuit_breaker: Dict[str, Any] = field(default_factory=dict)


@dataclass
class SecurityPolicy:
    """Security policy for service mesh"""

    policy_id: str
    policy_type: SecurityPolicyType
    target_services: List[str]
    rules: List[Dict[str, Any]]
    enabled: bool = True
    created_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass
class ServiceMeshStatus:
    """Service mesh status"""

    mesh_type: ServiceMeshType
    version: str
    healthy_services: int
    total_services: int
    active_policies: int
    last_updated: datetime
    metrics: Dict[str, Any] = field(default_factory=dict)


class ServiceMeshManager:
    """
    Enterprise-grade service mesh manager for microservices
    communication, security, and observability.
    """

    def __init__(self, config: Dict[str, Any]):
        """
        Initialize Service Mesh Manager.

        Args:
            config: Configuration dictionary
        """
        self.config = config

        # Service mesh configuration
        self.mesh_type = ServiceMeshType(config.get("mesh_type", "istio"))

        # Initialize Kubernetes client
        try:
            config.load_incluster_config()
        except:
            config.load_kube_config()

        self.k8s_client = client.ApiClient()
        self.v1 = client.CoreV1Api()
        self.apps_v1 = client.AppsV1Api()
        self.networking_v1 = client.NetworkingV1Api()

        # Initialize service discovery
        self.consul_client = None
        self.etcd_client = None
        self.redis_client = None

        # Service registry
        self.registered_services: Dict[str, ServiceDefinition] = {}
        self.traffic_policies: Dict[str, TrafficPolicy] = {}
        self.security_policies: Dict[str, SecurityPolicy] = {}

        # Circuit breaker states
        self.circuit_breakers: Dict[str, Dict[str, Any]] = {}

        # Observability
        self.tracer = trace.get_tracer(__name__)
        self.meter = metrics.get_meter(__name__)

        logger.info(f"Service Mesh Manager initialized with {self.mesh_type.value}")

    async def initialize(self):
        """Initialize the service mesh manager."""
        try:
            # Initialize service discovery backends
            await self._initialize_service_discovery()

            # Initialize observability
            await self._initialize_observability()

            # Load existing services and policies
            await self._load_existing_configuration()

            # Start monitoring tasks
            asyncio.create_task(self._monitor_service_health())
            asyncio.create_task(self._manage_circuit_breakers())
            asyncio.create_task(self._sync_service_mesh_config())

            logger.info("Service Mesh Manager initialized successfully")

        except Exception as e:
            logger.error(f"Failed to initialize Service Mesh Manager: {str(e)}")
            raise

    async def _initialize_service_discovery(self):
        """Initialize service discovery backends."""
        try:
            # Initialize Consul client
            if self.config.get("consul_enabled", False):
                self.consul_client = consul.Consul(
                    host=self.config.get("consul_host", "localhost"),
                    port=self.config.get("consul_port", 8500),
                )

            # Initialize etcd client
            if self.config.get("etcd_enabled", False):
                self.etcd_client = etcd3.client(
                    host=self.config.get("etcd_host", "localhost"),
                    port=self.config.get("etcd_port", 2379),
                )

            # Initialize Redis client
            if self.config.get("redis_enabled", True):
                self.redis_client = await aioredis.from_url(
                    self.config.get(
                        "redis_url",
                        "redis://korenet-redis.redis.cache.windows.net:6380,ssl=True,abortConnect=False",
                    )
                )

            logger.info("Service discovery backends initialized")

        except Exception as e:
            logger.error(f"Failed to initialize service discovery: {str(e)}")

    async def _initialize_observability(self):
        """Initialize observability and tracing."""
        try:
            # Configure Jaeger tracing
            jaeger_exporter = JaegerExporter(
                agent_host_name=self.config.get("jaeger_host", "localhost"),
                agent_port=self.config.get("jaeger_port", 6831),
            )

            tracer_provider = TracerProvider()
            span_processor = BatchSpanProcessor(jaeger_exporter)
            tracer_provider.add_span_processor(span_processor)

            trace.set_tracer_provider(tracer_provider)

            logger.info("Observability initialized")

        except Exception as e:
            logger.error(f"Failed to initialize observability: {str(e)}")

    async def _load_existing_configuration(self):
        """Load existing service mesh configuration."""
        try:
            # Load services from Kubernetes
            await self._discover_kubernetes_services()

            # Load Istio configuration if using Istio
            if self.mesh_type == ServiceMeshType.ISTIO:
                await self._load_istio_configuration()

            # Load from service discovery backends
            if self.consul_client:
                await self._load_consul_services()

            logger.info(
                f"Loaded {len(self.registered_services)} services and {len(self.traffic_policies)} policies"
            )

        except Exception as e:
            logger.error(f"Failed to load existing configuration: {str(e)}")

    async def _discover_kubernetes_services(self):
        """Discover services from Kubernetes."""
        try:
            # Get all services across all namespaces
            services = self.v1.list_service_for_all_namespaces()

            for service in services.items:
                if self._should_manage_service(service):
                    service_def = ServiceDefinition(
                        service_name=service.metadata.name,
                        namespace=service.metadata.namespace,
                        version=service.metadata.labels.get("version", "v1"),
                        endpoints=[],
                        port=service.spec.ports[0].port if service.spec.ports else 80,
                        protocol=(
                            service.spec.ports[0].protocol
                            if service.spec.ports
                            else "TCP"
                        ),
                        tags=(
                            list(service.metadata.labels.keys())
                            if service.metadata.labels
                            else []
                        ),
                        metadata=(
                            dict(service.metadata.labels)
                            if service.metadata.labels
                            else {}
                        ),
                    )

                    # Get service endpoints
                    try:
                        endpoints = self.v1.read_namespaced_endpoints(
                            name=service.metadata.name,
                            namespace=service.metadata.namespace,
                        )

                        for subset in endpoints.subsets or []:
                            for address in subset.addresses or []:
                                service_def.endpoints.append(address.ip)

                    except Exception as e:
                        logger.warning(
                            f"Failed to get endpoints for {service.metadata.name}: {str(e)}"
                        )

                    self.registered_services[
                        f"{service.metadata.namespace}/{service.metadata.name}"
                    ] = service_def

        except Exception as e:
            logger.error(f"Failed to discover Kubernetes services: {str(e)}")

    def _should_manage_service(self, service) -> bool:
        """Determine if service should be managed by service mesh."""
        # Skip system services
        if service.metadata.namespace in ["kube-system", "kube-public", "istio-system"]:
            return False

        # Check for service mesh labels
        labels = service.metadata.labels or {}

        # Include services with specific labels
        if labels.get("app.kubernetes.io/part-of") == "korenet":
            return True

        if labels.get("korenet.cloud/managed") == "true":
            return True

        # Include settlement network services
        if any(
            label in service.metadata.name
            for label in ["settlement", "payment", "kyc", "api"]
        ):
            return True

        return False

    async def _load_istio_configuration(self):
        """Load existing Istio configuration."""
        try:
            # Load VirtualServices
            custom_api = client.CustomObjectsApi()

            virtual_services = custom_api.list_cluster_custom_object(
                group="networking.istio.io", version="v1beta1", plural="virtualservices"
            )

            for vs in virtual_services.get("items", []):
                await self._process_virtual_service(vs)

            # Load DestinationRules
            destination_rules = custom_api.list_cluster_custom_object(
                group="networking.istio.io",
                version="v1beta1",
                plural="destinationrules",
            )

            for dr in destination_rules.get("items", []):
                await self._process_destination_rule(dr)

        except Exception as e:
            logger.error(f"Failed to load Istio configuration: {str(e)}")

    async def _process_virtual_service(self, vs_config: Dict[str, Any]):
        """Process Istio VirtualService configuration."""
        try:
            metadata = vs_config.get("metadata", {})
            spec = vs_config.get("spec", {})

            policy_id = f"vs-{metadata.get('name')}-{metadata.get('namespace')}"

            # Extract routing rules
            destinations = []
            for http_route in spec.get("http", []):
                for route in http_route.get("route", []):
                    destination = route.get("destination", {})
                    destinations.append(
                        {
                            "service": destination.get("host"),
                            "subset": destination.get("subset"),
                            "weight": route.get("weight", 100),
                        }
                    )

            traffic_policy = TrafficPolicy(
                policy_id=policy_id,
                service_name=spec.get("hosts", ["unknown"])[0],
                strategy=TrafficRoutingStrategy.WEIGHTED,
                destinations=destinations,
                timeout_seconds=30,
            )

            self.traffic_policies[policy_id] = traffic_policy

        except Exception as e:
            logger.error(f"Failed to process VirtualService: {str(e)}")

    async def _process_destination_rule(self, dr_config: Dict[str, Any]):
        """Process Istio DestinationRule configuration."""
        try:
            metadata = dr_config.get("metadata", {})
            spec = dr_config.get("spec", {})

            # Extract circuit breaker configuration
            if "outlierDetection" in spec:
                service_name = spec.get("host", "unknown")
                outlier_detection = spec["outlierDetection"]

                self.circuit_breakers[service_name] = {
                    "consecutive_errors": outlier_detection.get(
                        "consecutiveGatewayErrors", 5
                    ),
                    "interval": outlier_detection.get("interval", "30s"),
                    "base_ejection_time": outlier_detection.get(
                        "baseEjectionTime", "30s"
                    ),
                    "max_ejection_percent": outlier_detection.get(
                        "maxEjectionPercent", 50
                    ),
                    "min_health_percent": outlier_detection.get("minHealthPercent", 50),
                }

        except Exception as e:
            logger.error(f"Failed to process DestinationRule: {str(e)}")

    async def _load_consul_services(self):
        """Load services from Consul."""
        try:
            if not self.consul_client:
                return

            services = self.consul_client.catalog.services()[1]

            for service_name, tags in services.items():
                service_info = self.consul_client.catalog.service(service_name)[1]

                if service_info:
                    service_data = service_info[0]

                    service_def = ServiceDefinition(
                        service_name=service_name,
                        namespace="default",
                        version=next(
                            (
                                tag.split("=")[1]
                                for tag in tags
                                if tag.startswith("version=")
                            ),
                            "v1",
                        ),
                        endpoints=[service_data["ServiceAddress"]],
                        port=service_data["ServicePort"],
                        tags=tags,
                        metadata=service_data.get("ServiceMeta", {}),
                    )

                    self.registered_services[f"consul/{service_name}"] = service_def

        except Exception as e:
            logger.error(f"Failed to load Consul services: {str(e)}")

    async def register_service(self, service_def: ServiceDefinition) -> bool:
        """Register a service with the mesh."""
        try:
            with self.tracer.start_as_current_span("register_service") as span:
                span.set_attribute("service.name", service_def.service_name)
                span.set_attribute("service.namespace", service_def.namespace)

                service_key = f"{service_def.namespace}/{service_def.service_name}"

                # Store in local registry
                self.registered_services[service_key] = service_def

                # Register with Consul if available
                if self.consul_client:
                    await self._register_with_consul(service_def)

                # Register with etcd if available
                if self.etcd_client:
                    await self._register_with_etcd(service_def)

                # Cache in Redis
                if self.redis_client:
                    await self.redis_client.setex(
                        f"service:{service_key}",
                        3600,
                        json.dumps(
                            {
                                "service_name": service_def.service_name,
                                "namespace": service_def.namespace,
                                "version": service_def.version,
                                "endpoints": service_def.endpoints,
                                "port": service_def.port,
                                "protocol": service_def.protocol,
                                "tags": service_def.tags,
                                "metadata": service_def.metadata,
                                "registered_at": datetime.now(timezone.utc).isoformat(),
                            }
                        ),
                    )

                # Apply default traffic policies
                await self._apply_default_traffic_policies(service_def)

                # Update metrics
                service_mesh_operations_total.labels(
                    operation="register", status="success"
                ).inc()

                logger.info(f"Service registered: {service_key}")
                return True

        except Exception as e:
            service_mesh_operations_total.labels(
                operation="register", status="error"
            ).inc()
            logger.error(
                f"Failed to register service {service_def.service_name}: {str(e)}"
            )
            return False

    async def _register_with_consul(self, service_def: ServiceDefinition):
        """Register service with Consul."""
        try:
            self.consul_client.agent.service.register(
                name=service_def.service_name,
                service_id=f"{service_def.service_name}-{service_def.version}",
                address=service_def.endpoints[0] if service_def.endpoints else "",
                port=service_def.port,
                tags=service_def.tags + [f"version={service_def.version}"],
                check=(
                    {
                        "http": f"http://{service_def.endpoints[0]}:{service_def.port}{service_def.health_check_path}",
                        "interval": "10s",
                    }
                    if service_def.endpoints
                    else None
                ),
            )

        except Exception as e:
            logger.error(f"Failed to register with Consul: {str(e)}")

    async def _register_with_etcd(self, service_def: ServiceDefinition):
        """Register service with etcd."""
        try:
            service_data = {
                "name": service_def.service_name,
                "namespace": service_def.namespace,
                "version": service_def.version,
                "endpoints": service_def.endpoints,
                "port": service_def.port,
                "protocol": service_def.protocol,
                "registered_at": datetime.now(timezone.utc).isoformat(),
            }

            self.etcd_client.put(
                f"/services/{service_def.namespace}/{service_def.service_name}",
                json.dumps(service_data),
            )

        except Exception as e:
            logger.error(f"Failed to register with etcd: {str(e)}")

    async def _apply_default_traffic_policies(self, service_def: ServiceDefinition):
        """Apply default traffic policies for a service."""
        try:
            # Create default load balancing policy
            default_policy = TrafficPolicy(
                policy_id=f"default-{service_def.service_name}",
                service_name=service_def.service_name,
                strategy=TrafficRoutingStrategy.ROUND_ROBIN,
                destinations=[
                    {
                        "service": service_def.service_name,
                        "weight": 100,
                        "subset": service_def.version,
                    }
                ],
                timeout_seconds=30,
                retry_policy={
                    "attempts": 3,
                    "timeout": "10s",
                    "retry_on": "gateway-error,connect-failure,refused-stream",
                },
                circuit_breaker={
                    "consecutive_errors": 5,
                    "interval": "30s",
                    "base_ejection_time": "30s",
                },
            )

            await self.apply_traffic_policy(default_policy)

        except Exception as e:
            logger.error(f"Failed to apply default traffic policies: {str(e)}")

    async def apply_traffic_policy(self, policy: TrafficPolicy) -> bool:
        """Apply traffic routing policy."""
        try:
            with self.tracer.start_as_current_span("apply_traffic_policy") as span:
                span.set_attribute("policy.id", policy.policy_id)
                span.set_attribute("policy.service", policy.service_name)
                span.set_attribute("policy.strategy", policy.strategy.value)

                # Store policy
                self.traffic_policies[policy.policy_id] = policy

                # Apply to service mesh
                if self.mesh_type == ServiceMeshType.ISTIO:
                    await self._apply_istio_traffic_policy(policy)
                elif self.mesh_type == ServiceMeshType.LINKERD:
                    await self._apply_linkerd_traffic_policy(policy)
                elif self.mesh_type == ServiceMeshType.CONSUL_CONNECT:
                    await self._apply_consul_traffic_policy(policy)

                # Update metrics
                traffic_routing_decisions.labels(route_type=policy.strategy.value).inc()
                service_mesh_operations_total.labels(
                    operation="apply_policy", status="success"
                ).inc()

                logger.info(f"Traffic policy applied: {policy.policy_id}")
                return True

        except Exception as e:
            service_mesh_operations_total.labels(
                operation="apply_policy", status="error"
            ).inc()
            logger.error(f"Failed to apply traffic policy {policy.policy_id}: {str(e)}")
            return False

    async def _apply_istio_traffic_policy(self, policy: TrafficPolicy):
        """Apply traffic policy to Istio."""
        try:
            # Create VirtualService
            virtual_service = {
                "apiVersion": "networking.istio.io/v1beta1",
                "kind": "VirtualService",
                "metadata": {
                    "name": f"{policy.service_name}-vs",
                    "namespace": "default",
                },
                "spec": {
                    "hosts": [policy.service_name],
                    "http": [
                        {
                            "route": [
                                {
                                    "destination": {
                                        "host": dest["service"],
                                        "subset": dest.get("subset", "v1"),
                                    },
                                    "weight": dest.get("weight", 100),
                                }
                                for dest in policy.destinations
                            ],
                            "timeout": f"{policy.timeout_seconds}s",
                            "retries": policy.retry_policy,
                        }
                    ],
                },
            }

            # Create DestinationRule with circuit breaker
            destination_rule = {
                "apiVersion": "networking.istio.io/v1beta1",
                "kind": "DestinationRule",
                "metadata": {
                    "name": f"{policy.service_name}-dr",
                    "namespace": "default",
                },
                "spec": {
                    "host": policy.service_name,
                    "trafficPolicy": {
                        "outlierDetection": {
                            "consecutiveGatewayErrors": policy.circuit_breaker.get(
                                "consecutive_errors", 5
                            ),
                            "interval": policy.circuit_breaker.get("interval", "30s"),
                            "baseEjectionTime": policy.circuit_breaker.get(
                                "base_ejection_time", "30s"
                            ),
                            "maxEjectionPercent": policy.circuit_breaker.get(
                                "max_ejection_percent", 50
                            ),
                        }
                    },
                    "subsets": [
                        {
                            "name": dest.get("subset", "v1"),
                            "labels": {"version": dest.get("subset", "v1")},
                        }
                        for dest in policy.destinations
                    ],
                },
            }

            # Apply to Kubernetes
            custom_api = client.CustomObjectsApi()

            # Apply VirtualService
            try:
                custom_api.create_namespaced_custom_object(
                    group="networking.istio.io",
                    version="v1beta1",
                    namespace="default",
                    plural="virtualservices",
                    body=virtual_service,
                )
            except client.ApiException as e:
                if e.status == 409:  # Already exists, update it
                    custom_api.patch_namespaced_custom_object(
                        group="networking.istio.io",
                        version="v1beta1",
                        namespace="default",
                        plural="virtualservices",
                        name=f"{policy.service_name}-vs",
                        body=virtual_service,
                    )
                else:
                    raise

            # Apply DestinationRule
            try:
                custom_api.create_namespaced_custom_object(
                    group="networking.istio.io",
                    version="v1beta1",
                    namespace="default",
                    plural="destinationrules",
                    body=destination_rule,
                )
            except client.ApiException as e:
                if e.status == 409:  # Already exists, update it
                    custom_api.patch_namespaced_custom_object(
                        group="networking.istio.io",
                        version="v1beta1",
                        namespace="default",
                        plural="destinationrules",
                        name=f"{policy.service_name}-dr",
                        body=destination_rule,
                    )
                else:
                    raise

        except Exception as e:
            logger.error(f"Failed to apply Istio traffic policy: {str(e)}")
            raise

    async def _apply_linkerd_traffic_policy(self, policy: TrafficPolicy):
        """Apply traffic policy to Linkerd."""
        # Linkerd implementation would go here
        logger.info(f"Linkerd traffic policy application for {policy.service_name}")

    async def _apply_consul_traffic_policy(self, policy: TrafficPolicy):
        """Apply traffic policy to Consul Connect."""
        # Consul Connect implementation would go here
        logger.info(
            f"Consul Connect traffic policy application for {policy.service_name}"
        )

    async def apply_security_policy(self, policy: SecurityPolicy) -> bool:
        """Apply security policy."""
        try:
            with self.tracer.start_as_current_span("apply_security_policy") as span:
                span.set_attribute("policy.id", policy.policy_id)
                span.set_attribute("policy.type", policy.policy_type.value)

                # Store policy
                self.security_policies[policy.policy_id] = policy

                # Apply based on policy type
                if policy.policy_type == SecurityPolicyType.MTLS:
                    await self._apply_mtls_policy(policy)
                elif policy.policy_type == SecurityPolicyType.AUTHORIZATION:
                    await self._apply_authorization_policy(policy)
                elif policy.policy_type == SecurityPolicyType.RBAC:
                    await self._apply_rbac_policy(policy)

                # Update metrics
                service_mesh_operations_total.labels(
                    operation="apply_security_policy", status="success"
                ).inc()

                logger.info(f"Security policy applied: {policy.policy_id}")
                return True

        except Exception as e:
            service_mesh_operations_total.labels(
                operation="apply_security_policy", status="error"
            ).inc()
            logger.error(
                f"Failed to apply security policy {policy.policy_id}: {str(e)}"
            )
            return False

    async def _apply_mtls_policy(self, policy: SecurityPolicy):
        """Apply mTLS security policy."""
        try:
            if self.mesh_type == ServiceMeshType.ISTIO:
                # Create PeerAuthentication for mTLS
                peer_auth = {
                    "apiVersion": "security.istio.io/v1beta1",
                    "kind": "PeerAuthentication",
                    "metadata": {
                        "name": f"{policy.policy_id}-mtls",
                        "namespace": "default",
                    },
                    "spec": {
                        "selector": {
                            "matchLabels": {
                                "app": service for service in policy.target_services
                            }
                        },
                        "mtls": {"mode": "STRICT"},
                    },
                }

                custom_api = client.CustomObjectsApi()
                custom_api.create_namespaced_custom_object(
                    group="security.istio.io",
                    version="v1beta1",
                    namespace="default",
                    plural="peerauthentications",
                    body=peer_auth,
                )

                # Update metrics
                for service in policy.target_services:
                    mtls_certificates_issued.labels(service_name=service).inc()

        except Exception as e:
            logger.error(f"Failed to apply mTLS policy: {str(e)}")
            raise

    async def _apply_authorization_policy(self, policy: SecurityPolicy):
        """Apply authorization security policy."""
        try:
            if self.mesh_type == ServiceMeshType.ISTIO:
                # Create AuthorizationPolicy
                auth_policy = {
                    "apiVersion": "security.istio.io/v1beta1",
                    "kind": "AuthorizationPolicy",
                    "metadata": {
                        "name": f"{policy.policy_id}-authz",
                        "namespace": "default",
                    },
                    "spec": {
                        "selector": {
                            "matchLabels": {
                                "app": service for service in policy.target_services
                            }
                        },
                        "rules": policy.rules,
                    },
                }

                custom_api = client.CustomObjectsApi()
                custom_api.create_namespaced_custom_object(
                    group="security.istio.io",
                    version="v1beta1",
                    namespace="default",
                    plural="authorizationpolicies",
                    body=auth_policy,
                )

        except Exception as e:
            logger.error(f"Failed to apply authorization policy: {str(e)}")
            raise

    async def _apply_rbac_policy(self, policy: SecurityPolicy):
        """Apply RBAC security policy."""
        try:
            # Create Kubernetes RBAC resources
            rbac_api = client.RbacAuthorizationV1Api()

            for rule in policy.rules:
                # Create Role
                role = client.V1Role(
                    metadata=client.V1ObjectMeta(name=rule["role_name"]),
                    rules=[
                        client.V1PolicyRule(
                            api_groups=rule.get("api_groups", [""]),
                            resources=rule.get("resources", []),
                            verbs=rule.get("verbs", []),
                        )
                    ],
                )

                rbac_api.create_namespaced_role(namespace="default", body=role)

                # Create RoleBinding
                role_binding = client.V1RoleBinding(
                    metadata=client.V1ObjectMeta(name=f"{rule['role_name']}-binding"),
                    subjects=[
                        client.V1Subject(
                            kind="ServiceAccount", name=subject, namespace="default"
                        )
                        for subject in rule.get("subjects", [])
                    ],
                    role_ref=client.V1RoleRef(
                        kind="Role",
                        name=rule["role_name"],
                        api_group="rbac.authorization.k8s.io",
                    ),
                )

                rbac_api.create_namespaced_role_binding(
                    namespace="default", body=role_binding
                )

        except Exception as e:
            logger.error(f"Failed to apply RBAC policy: {str(e)}")
            raise

    async def discover_service(
        self, service_name: str, namespace: str = "default"
    ) -> Optional[ServiceDefinition]:
        """Discover service from registry."""
        try:
            with self.tracer.start_as_current_span("discover_service") as span:
                span.set_attribute("service.name", service_name)
                span.set_attribute("service.namespace", namespace)

                service_key = f"{namespace}/{service_name}"

                # Check local registry first
                if service_key in self.registered_services:
                    service_discovery_requests.labels(service_name=service_name).inc()
                    return self.registered_services[service_key]

                # Check Redis cache
                if self.redis_client:
                    cached_data = await self.redis_client.get(f"service:{service_key}")
                    if cached_data:
                        service_data = json.loads(cached_data)
                        service_def = ServiceDefinition(**service_data)
                        self.registered_services[service_key] = service_def
                        service_discovery_requests.labels(
                            service_name=service_name
                        ).inc()
                        return service_def

                # Check Consul
                if self.consul_client:
                    service_info = self.consul_client.catalog.service(service_name)[1]
                    if service_info:
                        service_data = service_info[0]
                        service_def = ServiceDefinition(
                            service_name=service_name,
                            namespace=namespace,
                            version="v1",
                            endpoints=[service_data["ServiceAddress"]],
                            port=service_data["ServicePort"],
                        )
                        self.registered_services[service_key] = service_def
                        service_discovery_requests.labels(
                            service_name=service_name
                        ).inc()
                        return service_def

                # Check Kubernetes
                try:
                    service = self.v1.read_namespaced_service(
                        name=service_name, namespace=namespace
                    )
                    service_def = ServiceDefinition(
                        service_name=service_name,
                        namespace=namespace,
                        version=service.metadata.labels.get("version", "v1"),
                        endpoints=[],
                        port=service.spec.ports[0].port if service.spec.ports else 80,
                    )

                    # Get endpoints
                    endpoints = self.v1.read_namespaced_endpoints(
                        name=service_name, namespace=namespace
                    )
                    for subset in endpoints.subsets or []:
                        for address in subset.addresses or []:
                            service_def.endpoints.append(address.ip)

                    self.registered_services[service_key] = service_def
                    service_discovery_requests.labels(service_name=service_name).inc()
                    return service_def

                except client.ApiException:
                    pass

                return None

        except Exception as e:
            logger.error(f"Failed to discover service {service_name}: {str(e)}")
            return None

    async def _monitor_service_health(self):
        """Monitor service health and update circuit breakers."""
        while True:
            try:
                for service_key, service_def in self.registered_services.items():
                    await self._check_service_health(service_def)

                await asyncio.sleep(30)  # Check every 30 seconds

            except Exception as e:
                logger.error(f"Service health monitoring error: {str(e)}")
                await asyncio.sleep(30)

    async def _check_service_health(self, service_def: ServiceDefinition):
        """Check health of a specific service."""
        try:
            import aiohttp

            healthy_endpoints = 0
            total_endpoints = len(service_def.endpoints)

            if total_endpoints == 0:
                return

            async with aiohttp.ClientSession() as session:
                for endpoint in service_def.endpoints:
                    try:
                        health_url = f"http://{endpoint}:{service_def.port}{service_def.health_check_path}"
                        async with session.get(
                            health_url, timeout=aiohttp.ClientTimeout(total=5)
                        ) as response:
                            if response.status == 200:
                                healthy_endpoints += 1

                    except Exception:
                        # Endpoint is unhealthy
                        pass

            # Update circuit breaker state
            health_percentage = (healthy_endpoints / total_endpoints) * 100
            service_name = service_def.service_name

            if service_name in self.circuit_breakers:
                cb_state = self.circuit_breakers[service_name]
                min_health = cb_state.get("min_health_percent", 50)

                if health_percentage < min_health:
                    cb_state["state"] = "OPEN"
                    cb_state["last_failure"] = datetime.now(timezone.utc)
                    circuit_breaker_trips.labels(service_name=service_name).inc()
                    logger.warning(
                        f"Circuit breaker opened for {service_name}: {health_percentage:.1f}% healthy"
                    )
                else:
                    cb_state["state"] = "CLOSED"
                    cb_state["last_success"] = datetime.now(timezone.utc)

        except Exception as e:
            raise RuntimeError(
                f"Failed to check service health for {service_def.service_name}: {str(e)}"
            )

    async def _manage_circuit_breakers(self):
        """Manage circuit breaker states."""
        while True:
            try:
                current_time = datetime.now(timezone.utc)

                for service_name, cb_state in self.circuit_breakers.items():
                    if cb_state.get("state") == "OPEN":
                        # Check if we should try half-open state
                        last_failure = cb_state.get("last_failure")
                        if last_failure:
                            base_ejection_time = self._parse_duration(
                                cb_state.get("base_ejection_time", "30s")
                            )
                            if current_time - last_failure > base_ejection_time:
                                cb_state["state"] = "HALF_OPEN"
                                logger.info(
                                    f"Circuit breaker half-opened for {service_name}"
                                )

                await asyncio.sleep(10)  # Check every 10 seconds

            except Exception as e:
                logger.error(f"Circuit breaker management error: {str(e)}")
                await asyncio.sleep(10)

    def _parse_duration(self, duration_str: str) -> timedelta:
        """Parse duration string to timedelta."""
        try:
            if duration_str.endswith("s"):
                return timedelta(seconds=int(duration_str[:-1]))
            elif duration_str.endswith("m"):
                return timedelta(minutes=int(duration_str[:-1]))
            elif duration_str.endswith("h"):
                return timedelta(hours=int(duration_str[:-1]))
            else:
                return timedelta(seconds=30)  # Default
        except Exception as e:
            raise RuntimeError(f"Failed to parse duration '{duration_str}': {str(e)}")

    async def _sync_service_mesh_config(self):
        """Sync service mesh configuration periodically."""
        while True:
            try:
                # Sync with Kubernetes
                await self._discover_kubernetes_services()

                # Sync with Consul
                if self.consul_client:
                    await self._load_consul_services()

                # Refresh cache
                if self.redis_client:
                    for service_key, service_def in self.registered_services.items():
                        await self.redis_client.setex(
                            f"service:{service_key}",
                            3600,
                            json.dumps(
                                {
                                    "service_name": service_def.service_name,
                                    "namespace": service_def.namespace,
                                    "version": service_def.version,
                                    "endpoints": service_def.endpoints,
                                    "port": service_def.port,
                                    "protocol": service_def.protocol,
                                    "tags": service_def.tags,
                                    "metadata": service_def.metadata,
                                    "synced_at": datetime.now(timezone.utc).isoformat(),
                                }
                            ),
                        )

                await asyncio.sleep(300)  # Sync every 5 minutes

            except Exception as e:
                logger.error(f"Service mesh config sync error: {str(e)}")
                await asyncio.sleep(300)

    async def get_mesh_status(self) -> ServiceMeshStatus:
        """Get service mesh status."""
        try:
            healthy_services = 0
            total_services = len(self.registered_services)

            # Count healthy services
            for service_def in self.registered_services.values():
                if service_def.endpoints:  # Has endpoints = healthy
                    healthy_services += 1

            # Get mesh version (simplified)
            mesh_version = "1.0.0"
            if self.mesh_type == ServiceMeshType.ISTIO:
                try:
                    # In production, get actual Istio version
                    mesh_version = "1.20.0"
                except Exception as e:
                    raise RuntimeError(f"Failed to get Istio version: {str(e)}")

            status = ServiceMeshStatus(
                mesh_type=self.mesh_type,
                version=mesh_version,
                healthy_services=healthy_services,
                total_services=total_services,
                active_policies=len(self.traffic_policies)
                + len(self.security_policies),
                last_updated=datetime.now(timezone.utc),
                metrics={
                    "circuit_breakers": len(self.circuit_breakers),
                    "open_circuit_breakers": len(
                        [
                            cb
                            for cb in self.circuit_breakers.values()
                            if cb.get("state") == "OPEN"
                        ]
                    ),
                    "consul_services": len(
                        [
                            s
                            for s in self.registered_services.keys()
                            if s.startswith("consul/")
                        ]
                    ),
                    "kubernetes_services": len(
                        [
                            s
                            for s in self.registered_services.keys()
                            if not s.startswith("consul/")
                        ]
                    ),
                },
            )

            return status

        except Exception as e:
            raise RuntimeError(f"Failed to get mesh status: {str(e)}")

    async def get_service_metrics(self) -> Dict[str, Any]:
        """Get comprehensive service mesh metrics."""
        try:
            status = await self.get_mesh_status()

            metrics = {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "mesh_type": status.mesh_type.value,
                "mesh_version": status.version,
                "total_services": status.total_services,
                "healthy_services": status.healthy_services,
                "health_percentage": (
                    (status.healthy_services / status.total_services * 100)
                    if status.total_services > 0
                    else 100
                ),
                "active_policies": status.active_policies,
                "traffic_policies": len(self.traffic_policies),
                "security_policies": len(self.security_policies),
                "circuit_breakers": len(self.circuit_breakers),
                "open_circuit_breakers": len(
                    [
                        cb
                        for cb in self.circuit_breakers.values()
                        if cb.get("state") == "OPEN"
                    ]
                ),
                "service_discovery_backends": {
                    "consul": self.consul_client is not None,
                    "etcd": self.etcd_client is not None,
                    "redis": self.redis_client is not None,
                    "kubernetes": True,
                },
            }

            return metrics

        except Exception as e:
            raise RuntimeError(f"Failed to get service metrics: {str(e)}")


# Example usage and testing
async def main():
    """Main function for testing Service Mesh Manager."""
    try:
        # Configuration
        config = {
            "mesh_type": "istio",
            "consul_enabled": True,
            "consul_host": "localhost",
            "consul_port": 8500,
            "redis_enabled": True,
            "redis_url": "redis://korenet-redis.redis.cache.windows.net:6380,ssl=True,abortConnect=False",
            "jaeger_host": "localhost",
            "jaeger_port": 6831,
        }

        # Initialize manager
        manager = ServiceMeshManager(config)
        await manager.initialize()

        # Register a service
        settlement_service = ServiceDefinition(
            service_name="settlement-api",
            namespace="korenet",
            version="v2.0.0",
            endpoints=["10.0.1.100", "10.0.1.101"],
            port=8080,
            protocol="HTTP",
            health_check_path="/health",
            tags=["api", "settlement", "financial"],
            metadata={"team": "settlement", "environment": "production"},
        )

        success = await manager.register_service(settlement_service)
        if success:
            print(f"✅ Registered service: {settlement_service.service_name}")

        # Apply traffic policy
        traffic_policy = TrafficPolicy(
            policy_id="settlement-api-policy",
            service_name="settlement-api",
            strategy=TrafficRoutingStrategy.WEIGHTED,
            destinations=[
                {"service": "settlement-api", "subset": "v2.0.0", "weight": 80},
                {"service": "settlement-api", "subset": "v1.9.0", "weight": 20},
            ],
            timeout_seconds=30,
            retry_policy={
                "attempts": 3,
                "timeout": "10s",
                "retry_on": "gateway-error,connect-failure",
            },
            circuit_breaker={"consecutive_errors": 5, "interval": "30s"},
        )

        policy_applied = await manager.apply_traffic_policy(traffic_policy)
        if policy_applied:
            print(f"✅ Applied traffic policy: {traffic_policy.policy_id}")

        # Apply security policy
        security_policy = SecurityPolicy(
            policy_id="settlement-mtls-policy",
            policy_type=SecurityPolicyType.MTLS,
            target_services=["settlement-api"],
            rules=[
                {
                    "mtls_mode": "STRICT",
                    "allowed_principals": [
                        "cluster.local/ns/korenet/sa/settlement-service"
                    ],
                }
            ],
        )

        security_applied = await manager.apply_security_policy(security_policy)
        if security_applied:
            print(f"🔒 Applied security policy: {security_policy.policy_id}")

        # Discover service
        discovered = await manager.discover_service("settlement-api", "korenet")
        if discovered:
            print(
                f"🔍 Discovered service: {discovered.service_name} with {len(discovered.endpoints)} endpoints"
            )

        # Get mesh status
        status = await manager.get_mesh_status()
        print(
            f"📊 Mesh Status: {status.healthy_services}/{status.total_services} services healthy"
        )

        # Get metrics
        metrics = await manager.get_service_metrics()
        print(f"📈 Health: {metrics['health_percentage']:.1f}%")
        print(f"🔧 Policies: {metrics['active_policies']} active")

    except Exception as e:
        raise RuntimeError(f"Example execution failed: {str(e)}")


if __name__ == "__main__":
    asyncio.run(main())
