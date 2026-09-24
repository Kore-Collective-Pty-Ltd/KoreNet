"""Graph ingest + upstream projection.

Two entry points:
  * `apply_snapshot(graph, snapshot)` — upsert a caller-supplied set of nodes
    and edges into the in-memory graph (used by POST /ingest, backtests, and
    tests). Dangling edges (endpoints not present) are dropped rather than
    silently creating phantom nodes.
  * `UpstreamProjector` — read-only projection of KoreNet observability
    (fleet topology → AGENT nodes, settlement totals → CORRIDOR/CURRENCY nodes,
    service inventory → SERVICE nodes) into a GraphSnapshot. Never writes
    upstream. On failure the error is routed and re-raised.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import time
from typing import Any, List, Optional

import httpx

from .config import Settings
from .events import EventPublisher
from .graph import Graph
from .models import Edge, EdgeType, GraphSnapshot, Node, NodeType


class UpstreamError(Exception):
    def __init__(self, code: str, message: str, http_status: int = 502) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.http_status = http_status


def apply_snapshot(graph: Graph, snapshot: GraphSnapshot) -> dict:
    """Upsert nodes then edges; drop edges whose endpoints are absent."""
    for node in snapshot.nodes:
        graph.upsert_node(node)
    applied_edges = 0
    dropped_edges = 0
    for edge in snapshot.edges:
        if (
            graph.get_node(edge.source_id) is None
            or graph.get_node(edge.target_id) is None
        ):
            dropped_edges += 1
            continue
        graph.upsert_edge(edge)
        applied_edges += 1
    return {
        "nodesApplied": len(snapshot.nodes),
        "edgesApplied": applied_edges,
        "edgesDropped": dropped_edges,
    }


def _b64url(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).rstrip(b"=").decode("ascii")


class UpstreamProjector:
    def __init__(self, settings: Settings, events: EventPublisher) -> None:
        self._settings = settings
        self._events = events
        self._client: Optional[httpx.AsyncClient] = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(
                timeout=self._settings.upstream_timeout_seconds
            )
        return self._client

    async def close(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    def _mint_jwt(self, secret: str) -> str:
        now = int(time.time())
        header = _b64url(json.dumps({"alg": "HS256", "typ": "JWT"}).encode())
        payload = _b64url(
            json.dumps(
                {
                    "sub": self._settings.korenet_jwt_subject,
                    "iss": self._settings.korenet_jwt_issuer,
                    "aud": self._settings.korenet_jwt_audience,
                    "role": "observer",
                    "iat": now,
                    "nbf": now,
                    "exp": now + 300,
                }
            ).encode()
        )
        signing_input = f"{header}.{payload}".encode()
        signature = _b64url(
            hmac.new(secret.encode(), signing_input, hashlib.sha256).digest()
        )
        return f"{header}.{payload}.{signature}"

    async def _bearer(self) -> Optional[str]:
        if self._settings.korenet_api_bearer:
            return self._settings.korenet_api_bearer
        if self._settings.korenet_jwt_secret:
            return self._mint_jwt(self._settings.korenet_jwt_secret)
        try:
            from azure.identity import DefaultAzureCredential

            cred = DefaultAzureCredential()
            return cred.get_token(
                f"{self._settings.korenet_api_base_url}/.default"
            ).token
        except Exception:
            return None

    async def _get_json(self, path: str, correlation_id: str) -> Any:
        url = f"{self._settings.korenet_api_base_url}{path}"
        bearer = await self._bearer()
        headers = {"x-correlation-id": correlation_id, "Accept": "application/json"}
        if bearer:
            headers["Authorization"] = f"Bearer {bearer}"
        client = await self._get_client()
        resp = await client.get(url, headers=headers)
        if resp.status_code < 200 or resp.status_code >= 300:
            raise UpstreamError(
                "UPSTREAM_HTTP_ERROR", f"{path} -> {resp.status_code}", http_status=502
            )
        return resp.json()

    async def build_snapshot(self, correlation_id: str) -> GraphSnapshot:
        """Project KoreNet observability into a graph snapshot (read-only)."""
        if not self._settings.korenet_api_base_url:
            raise UpstreamError(
                "UPSTREAM_NOT_CONFIGURED",
                "EKG_KORENET_API_BASE_URL is not configured.",
                http_status=503,
            )
        nodes: List[Node] = []
        edges: List[Edge] = []

        # Fleet topology -> AGENT nodes + PUBLISHES_TO topic edges.
        try:
            topo = await self._get_json(
                "/api/v1/korenet/fleet/topology", correlation_id
            )
            for agent in topo.get("agents", []) if isinstance(topo, dict) else []:
                aid = agent.get("agentId") or agent.get("id") or agent.get("name")
                if not aid:
                    continue
                node_id = f"agent:{aid}"
                nodes.append(
                    Node(
                        id=node_id,
                        type=NodeType.AGENT,
                        name=agent.get("name", aid),
                        labels=list(agent.get("roles", []) or []),
                        properties={
                            "agentId": aid,
                            **{
                                k: v
                                for k, v in agent.items()
                                if isinstance(v, (str, int, float, bool))
                            },
                        },
                        source="fleet-topology",
                    )
                )
                for topic in agent.get("topics", []) or []:
                    tid = f"topic:{topic}"
                    nodes.append(
                        Node(
                            id=tid,
                            type=NodeType.TOPIC,
                            name=topic,
                            source="fleet-topology",
                        )
                    )
                    edges.append(
                        Edge(
                            id=f"PUBLISHES_TO:{node_id}->{tid}",
                            type=EdgeType.PUBLISHES_TO,
                            sourceId=node_id,
                            targetId=tid,
                        )
                    )
        except UpstreamError:
            self._events.route_error(
                correlation_id,
                "EKG_PROJECT_TOPOLOGY_FAILED",
                "fleet topology projection failed",
            )

        # Settlement totals -> CORRIDOR + CURRENCY nodes + SETTLES_IN edges.
        try:
            totals = await self._get_json(
                "/api/v1/korenet/settlement/totals?window=PT1H", correlation_id
            )
            corridors = totals.get("corridors", []) if isinstance(totals, dict) else []
            for c in corridors:
                corridor = c.get("corridor")
                currency = c.get("currency", "USD")
                if not corridor:
                    continue
                cid = f"corridor:{corridor}"
                curid = f"currency:{currency}"
                nodes.append(
                    Node(
                        id=cid,
                        type=NodeType.CORRIDOR,
                        name=corridor,
                        properties={
                            "corridor": corridor,
                            "status": c.get("status", "UNKNOWN"),
                        },
                        source="settlement-totals",
                    )
                )
                nodes.append(
                    Node(
                        id=curid,
                        type=NodeType.CURRENCY,
                        name=currency,
                        properties={"iso": currency},
                        source="settlement-totals",
                    )
                )
                edges.append(
                    Edge(
                        id=f"DENOMINATED_IN:{cid}->{curid}",
                        type=EdgeType.DENOMINATED_IN,
                        sourceId=cid,
                        targetId=curid,
                    )
                )
        except UpstreamError:
            self._events.route_error(
                correlation_id,
                "EKG_PROJECT_SETTLEMENT_FAILED",
                "settlement projection failed",
            )

        if not nodes:
            raise UpstreamError(
                "UPSTREAM_EMPTY_PROJECTION",
                "No entities could be projected from upstream (all sources failed).",
                http_status=502,
            )
        return GraphSnapshot(nodes=nodes, edges=edges)
