# -*- coding: utf-8 -*-

"""Regional local edge nodes for USA, Canada, UAE, and all 18 SA banks."""



from __future__ import annotations



import uuid

from dataclasses import dataclass, field

from datetime import datetime, timezone

from typing import Any, Dict, List, Optional



from korenet_infrastructure.sovereign.canada_topology import CanadaTopology

from korenet_infrastructure.sovereign.middle_east_topology import MiddleEastTopology

from korenet_infrastructure.south_africa.sa_deployment import SouthAfricaDeployment

from korenet_infrastructure.sovereign.sa_regional_edge_specs import (
    build_sa_edge_routes,
    build_sa_regional_edge_specs,
    sa_edge_ids_from_specs,
)
from korenet_infrastructure.sovereign.us_correspondent_edge_specs import (
    build_us_correspondent_edge_routes,
    build_us_correspondent_edge_specs,
    us_edge_ids_from_specs,
)
from korenet_infrastructure.sovereign.emea_correspondent_edge_specs import (
    build_emea_correspondent_edge_routes,
    build_emea_correspondent_edge_specs,
    emea_edge_ids_from_specs,
)
<<<<<<< HEAD
from korenet_infrastructure.sovereign.apac_correspondent_edge_specs import (
    build_apac_correspondent_edge_routes,
    build_apac_correspondent_edge_specs,
)
=======
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295

from korenet_infrastructure.sovereign.topology_orchestrator import TopologyOrchestrator

from korenet_infrastructure.sovereign.usa_topology import USATopology





def _utcnow() -> str:

    return datetime.now(timezone.utc).isoformat()





@dataclass

class RegionalEdgeNode:

    edge_id: str

    region_key: str

    display_name: str

    azure_region: str

    cluster_name: str

    mesh_id: str

    node_type: str = "LOCAL_EDGE"

    status: str = "LIVE"

    local_endpoint: str = ""

    production_endpoint: str = ""

    currency: str = "USD"

    rtgs: str = ""

    routing_priority: int = 100

    peer_edges: List[str] = field(default_factory=list)

    metadata: Dict[str, Any] = field(default_factory=dict)

    deployed_at: str = field(default_factory=_utcnow)



    def to_dict(self) -> Dict[str, Any]:

        return {

            "edgeId": self.edge_id,

            "regionKey": self.region_key,

            "displayName": self.display_name,

            "azureRegion": self.azure_region,

            "clusterName": self.cluster_name,

            "meshId": self.mesh_id,

            "nodeType": self.node_type,

            "status": self.status,

            "localEndpoint": self.local_endpoint,

            "productionEndpoint": self.production_endpoint,

            "currency": self.currency,

            "rtgs": self.rtgs,

            "routingPriority": self.routing_priority,

            "peerEdges": self.peer_edges,

            "metadata": self.metadata,

            "deployedAt": self.deployed_at,

        }





_BASE_REGIONAL_EDGE_SPECS: Dict[str, Dict[str, Any]] = {

    "usa": {

        "edge_id": "edge-usa-eastus",

        "display_name": "USA East Edge",

        "azure_region": "eastus",

        "cluster_name": "akskoreneet",

        "mesh_id": "mesh-na-usa",

        "local_port": 18080,

        "production_host": "api.korenet.cloud",

        "currency": "USD",

        "rtgs": "Fedwire",

        "routing_priority": 10,

        "topology_region": "usa",

    },

    "canada": {

        "edge_id": "edge-canada-canadacentral",

        "display_name": "Canada Central Edge",

        "azure_region": "canadacentral",

        "cluster_name": "akskoreneet-canadacentral",

        "mesh_id": "mesh-na-canada",

        "local_port": 18081,

        "production_host": "api-canadacentral.korenet.cloud",

        "currency": "CAD",

        "rtgs": "Lynx",

        "routing_priority": 20,

        "topology_region": "canada",

    },

    "uae": {

        "edge_id": "edge-uae-uaenorth",

        "display_name": "UAE North Edge",

        "azure_region": "uaenorth",

        "cluster_name": "akskoreneet-uaenorth",

        "mesh_id": "mesh-mena-uae",

        "local_port": 18082,

        "production_host": "api-uaenorth.korenet.cloud",

        "currency": "AED",

        "rtgs": "UAE-RTGS",

        "routing_priority": 30,

        "topology_region": "middle_east",

    },

}



SA_REGIONAL_EDGE_SPECS = build_sa_regional_edge_specs()
US_CORRESPONDENT_EDGE_SPECS = build_us_correspondent_edge_specs()
EMEA_CORRESPONDENT_EDGE_SPECS = build_emea_correspondent_edge_specs()
<<<<<<< HEAD
APAC_CORRESPONDENT_EDGE_SPECS = build_apac_correspondent_edge_specs()
=======
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295

REGIONAL_EDGE_SPECS: Dict[str, Dict[str, Any]] = {
    **_BASE_REGIONAL_EDGE_SPECS,
    **US_CORRESPONDENT_EDGE_SPECS,
    **EMEA_CORRESPONDENT_EDGE_SPECS,
<<<<<<< HEAD
    **APAC_CORRESPONDENT_EDGE_SPECS,
=======
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
    **SA_REGIONAL_EDGE_SPECS,
}



_SA_EDGE_IDS = sa_edge_ids_from_specs(SA_REGIONAL_EDGE_SPECS)
_SA_EDGE_BIC = {s["edge_id"]: s["bic"] for s in SA_REGIONAL_EDGE_SPECS.values()}



DEFAULT_EDGE_ROUTES: List[Dict[str, str]] = [

    {"from": "edge-usa-eastus", "to": "edge-canada-canadacentral", "corridor": "US-CA", "rail": "SWIFT"},

    {"from": "edge-canada-canadacentral", "to": "edge-usa-eastus", "corridor": "CA-US", "rail": "SWIFT"},

    {"from": "edge-usa-eastus", "to": "edge-uae-uaenorth", "corridor": "US-AE", "rail": "SWIFT"},

    {"from": "edge-uae-uaenorth", "to": "edge-usa-eastus", "corridor": "AE-US", "rail": "SWIFT"},

    {

        "from": "edge-canada-canadacentral",

        "to": "edge-uae-uaenorth",

        "corridor": "CA-AE",

        "rail": "SWIFT",

        "via": "edge-usa-eastus",

    },

    {

        "from": "edge-uae-uaenorth",

        "to": "edge-canada-canadacentral",

        "corridor": "AE-CA",

        "rail": "SWIFT",

        "via": "edge-usa-eastus",

    },

    *build_sa_edge_routes(_SA_EDGE_IDS, edge_bic=_SA_EDGE_BIC),
    *build_us_correspondent_edge_routes(
        us_edge_ids_from_specs(US_CORRESPONDENT_EDGE_SPECS)
    ),
    *build_emea_correspondent_edge_routes(
        emea_edge_ids_from_specs(EMEA_CORRESPONDENT_EDGE_SPECS)
    ),
<<<<<<< HEAD
    *build_apac_correspondent_edge_routes(),
=======
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
]





def _bank_metadata(spec: Dict[str, Any]) -> Dict[str, Any]:

    if not spec.get("bic"):

        return {}

    return {

        "corridorBank": spec.get("corridor_bank") or spec["display_name"],

        "bic": spec["bic"],

        "branchCode": spec.get("branch_code", ""),

        "koreNetBankSlug": spec.get("bank_slug", ""),

        "bankKey": spec.get("bank_key", ""),

    }





class RegionalEdgeOrchestrator:

    """Deploy local edge nodes and wire routing for USA, Canada, UAE, and 18 SA banks."""



    def __init__(self, local_host: str = "127.0.0.1") -> None:

        self._local_host = local_host

        self._nodes: Dict[str, RegionalEdgeNode] = {}

        self._routes: List[Dict[str, Any]] = []

        self._topology = TopologyOrchestrator()

        self._audit: List[Dict[str, Any]] = []



    def build_edge_nodes(self) -> List[RegionalEdgeNode]:

        nodes: List[RegionalEdgeNode] = []

        peer_ids = [s["edge_id"] for s in REGIONAL_EDGE_SPECS.values()]

        for key, spec in REGIONAL_EDGE_SPECS.items():

            local_ep = f"http://{self._local_host}:{spec['local_port']}"

            prod_ep = f"https://{spec['production_host']}"

            node = RegionalEdgeNode(

                edge_id=spec["edge_id"],

                region_key=key,

                display_name=spec["display_name"],

                azure_region=spec["azure_region"],

                cluster_name=spec["cluster_name"],

                mesh_id=spec["mesh_id"],

                local_endpoint=local_ep,

                production_endpoint=prod_ep,

                currency=spec["currency"],

                rtgs=spec["rtgs"],

                routing_priority=spec["routing_priority"],

                peer_edges=[p for p in peer_ids if p != spec["edge_id"]],

                metadata={

                    "topologyRegion": spec["topology_region"],

                    **_bank_metadata(spec),

                },

            )

            self._nodes[node.edge_id] = node

            nodes.append(node)

        return nodes



    def deploy_topology_regions(self) -> Dict[str, Any]:

        results: Dict[str, Any] = {}

        usa = USATopology()

        usa.deploy_all()

        usa.create_full_mesh_corridors()

        results["usa"] = usa.get_dashboard()



        canada = CanadaTopology()

        canada.deploy_all_banks()

        canada.create_full_mesh_corridors()

        results["canada"] = canada.get_dashboard()



        me = MiddleEastTopology()

        me.deploy_all()

        me.create_full_mesh_corridors()

        results["middle_east"] = me.get_dashboard()



        sa = SouthAfricaDeployment()

        sa.deploy_all_banks()

        results["south_africa"] = sa.get_deployment_status()



        for region_key in ("usa", "canada", "middle_east", "south_africa"):

            self._topology.deploy_region(region_key)

            self._topology.hydrate_region(region_key)



        self._audit.append({"action": "TOPOLOGY_DEPLOY", "regions": list(results.keys()), "ts": _utcnow()})

        return results



    def implement_routing(self) -> Dict[str, Any]:

        if not self._nodes:

            self.build_edge_nodes()

        self._routes = [dict(r) for r in DEFAULT_EDGE_ROUTES]

        mesh_peers: List[Dict[str, str]] = []

        node_ids = list(self._nodes.keys())

        for local in node_ids:

            for remote in node_ids:

                if local == remote:

                    continue

                mesh_peers.append(

                    {

                        "localNode": local,

                        "remoteNode": remote,

                        "status": "ROUTED",

                        "mesh": "regional-edge-mesh",

                    }

                )

        self._audit.append(

            {

                "action": "ROUTING_IMPLEMENT",

                "routeCount": len(self._routes),

                "peerCount": len(mesh_peers),

                "ts": _utcnow(),

            }

        )

        return {

            "routes": self._routes,

            "meshPeers": mesh_peers,

            "hubEdgeId": "edge-usa-eastus",

            "status": "ROUTING_ACTIVE",

        }



    def full_deploy_route_implement(self, correlation_id: Optional[str] = None) -> Dict[str, Any]:

        cid = correlation_id or f"EDGE-{uuid.uuid4().hex[:16].upper()}"

        nodes = self.build_edge_nodes()

        topology = self.deploy_topology_regions()

        routing = self.implement_routing()

        sync = self._topology.sync_all_topology_nodes()

        return {

            "correlationId": cid,

            "edgeNodes": [n.to_dict() for n in nodes],

            "topology": topology,

            "routing": routing,

            "topologySync": sync,

            "overallStatus": "EDGE_DEPLOYED_AND_ROUTED",

            "completedAt": _utcnow(),

            "auditLog": list(self._audit),

        }



    def get_dashboard(self) -> Dict[str, Any]:

        return {

            "edgeNodeCount": len(self._nodes),

            "routeCount": len(self._routes),

            "nodes": [n.to_dict() for n in self._nodes.values()],

            "routes": self._routes,

            "status": "LIVE" if self._nodes else "PENDING",

        }


