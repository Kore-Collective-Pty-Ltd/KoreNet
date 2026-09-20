#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generate nginx, docker-compose, k8s, and routes JSON for all SA bank LOCAL_EDGE nodes."""

from __future__ import annotations

import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
EDGE_ROUTING = REPO_ROOT / "config" / "edge-routing"
K8S_DEPLOY = REPO_ROOT / "k8s-deploy"
HELM_API_FILES = (
    REPO_ROOT / "Infrastructure" / "helm" / "KoreNet-umbrella" / "charts" / "korenet-api" / "files"
)

import sys

sys.path.insert(0, str(REPO_ROOT))

from korenet_infrastructure.sovereign.regional_edge_nodes import (  # noqa: E402
    DEFAULT_EDGE_ROUTES,
    REGIONAL_EDGE_SPECS,
    _BASE_REGIONAL_EDGE_SPECS,
)
from korenet_infrastructure.sovereign.sa_regional_edge_specs import (  # noqa: E402
    SA_PRODUCTION_HOST,
    build_sa_regional_edge_specs,
)
from korenet_infrastructure.sovereign.us_correspondent_edge_specs import (  # noqa: E402
    US_PRODUCTION_HOST,
    build_us_correspondent_edge_specs,
)
from korenet_infrastructure.sovereign.emea_correspondent_edge_specs import (  # noqa: E402
    build_emea_correspondent_edge_specs,
)
from korenet_infrastructure.sovereign.apac_correspondent_edge_specs import (  # noqa: E402
    build_apac_correspondent_edge_specs,
)


EDGE_IMAGE_REGISTRY = "korenetsacr.azurecr.io"
EDGE_IMAGE_TAG = "77.7.40"
EDGE_IMAGE_TEMPLATE = f"{EDGE_IMAGE_REGISTRY}/edge-gateway-<bank-slug>:{EDGE_IMAGE_TAG}"

# Canonical aliases seeded from phase1-fix-stubs.py BANK_EDGE_REPLACEMENTS.
EDGE_IMAGE_BY_EDGE_ID = {
  "edge-abn-amro-westeurope": "edge-gateway-abn-amro",
  "edge-absa-southafricanorth": "edge-gateway-absa",
  "edge-absa-uganda-eastafrica": "edge-gateway-absa-uganda",
  "edge-african-bank-southafricanorth": "edge-gateway-african-bank",
  "edge-anz-australiaeast": "edge-gateway-anz",
  "edge-bank-of-america-eastus": "edge-gateway-bofa",
  "edge-bank-of-china-chinaeast2": "edge-gateway-boc",
  "edge-bank-of-uganda-eastafrica": "edge-gateway-bou",
  "edge-barclays-westeurope": "edge-gateway-barclays",
  "edge-bdo-southeastasia": "edge-gateway-bdo",
  "edge-bidvest-southafricanorth": "edge-gateway-bidvest",
  "edge-bny-mellon-eastus": "edge-gateway-bnymellon",
  "edge-canada-canadacentral": "edge-gateway-canada",
  "edge-capitec-southafricanorth": "edge-gateway-capitec",
  "edge-citibank-ny-eastus": "edge-gateway-citibank-ny",
  "edge-citibank-uganda-eastafrica": "edge-gateway-citibank-uganda",
  "edge-commonwealth-bank-australiaeast": "edge-gateway-cba",
  "edge-deutsche-bank-westeurope": "edge-gateway-deutsche",
  "edge-dfcu-uganda-eastafrica": "edge-gateway-dfcu",
  "edge-discovery-southafricanorth": "edge-gateway-discovery",
  "edge-emirates-nbd-uaenorth": "edge-gateway-emirates-nbd",
  "edge-eml-mutual-southafricanorth": "edge-gateway-eml",
  "edge-equity-uganda-eastafrica": "edge-gateway-equity",
  "edge-fnb-southafricanorth": "edge-gateway-fnb",
  "edge-grindrod-southafricanorth": "edge-gateway-grindrod",
  "edge-hsbc-hong-kong-eastasia": "edge-gateway-hsbc-hk",
  "edge-hsbc-uk-westeurope": "edge-gateway-hsbc-uk",
  "edge-ing-westeurope": "edge-gateway-ing",
  "edge-investec-southafricanorth": "edge-gateway-investec",
  "edge-ithala-southafricanorth": "edge-gateway-ithala",
  "edge-jpmorgan-eastus": "edge-gateway-jpmorgan",
  "edge-lloyds-westeurope": "edge-gateway-lloyds",
  "edge-mercantile-southafricanorth": "edge-gateway-mercantile",
  "edge-metrobank-southeastasia": "edge-gateway-metrobank",
  "edge-mizuho-japaneast": "edge-gateway-mizuho",
  "edge-mufg-japaneast": "edge-gateway-mufg",
  "edge-nedbank-southafricanorth": "edge-gateway-nedbank",
  "edge-rabobank-westeurope": "edge-gateway-rabobank",
  "edge-rbc-canadacentral": "edge-gateway-rbc",
  "edge-rmb-southafricanorth": "edge-gateway-rmb",
  "edge-sasfin-southafricanorth": "edge-gateway-sasfin",
  "edge-smbc-japaneast": "edge-gateway-smbc",
  "edge-stanbic-uganda-eastafrica": "edge-gateway-stanbic",
  "edge-standardbank-southafricanorth": "edge-gateway-standardbank",
  "edge-stanlib-southafricanorth": "edge-gateway-stanlib",
  "edge-td-bank-canadacentral": "edge-gateway-td",
  "edge-truist-eastus": "edge-gateway-truist",
  "edge-tymebank-southafricanorth": "edge-gateway-tyme",
  "edge-uae-uaenorth": "edge-gateway-uae",
  "edge-ubank-southafricanorth": "edge-gateway-ubank",
  "edge-ubs-switzerlandnorth": "edge-gateway-ubs",
  "edge-usa-eastus": "edge-gateway-usa",
  "edge-wells-fargo-eastus": "edge-gateway-wellsfargo",
  "edge-westpac-australiaeast": "edge-gateway-westpac",
  "edge-zkb-switzerlandnorth": "edge-gateway-zkb",
}


def _edge_repo_from_edge_id(edge_id: str, bank_slug: str | None = None) -> str:
  repo = EDGE_IMAGE_BY_EDGE_ID.get(edge_id)
  if repo:
    return repo
  if bank_slug:
    return f"edge-gateway-{bank_slug}"
  parts = edge_id.split("-")
  if len(parts) >= 4:
    inferred_slug = "-".join(parts[1:-1])
    return f"edge-gateway-{inferred_slug}"
  return "edge-gateway-generic"


def _edge_image_for_spec(spec: dict) -> str:
  repo = _edge_repo_from_edge_id(spec["edge_id"], spec.get("bank_slug"))
  return f"{EDGE_IMAGE_REGISTRY}/{repo}:{EDGE_IMAGE_TAG}"


def _nginx_conf(spec: dict, production_host: str | None = None) -> str:
    edge_id = spec["edge_id"]
    slug = spec["bank_slug"]
    bank_name = spec["corridor_bank"].replace('"', "'")
    bic = spec["bic"]
    upstream = production_host or spec["production_host"]
    region = spec.get("topology_region", "south_africa")
    currencies = spec.get("currencies") or [spec.get("currency", "USD")]
    vault_ids = spec.get("multi_currency_vault_ids") or []
    ccy_json = json.dumps(currencies)
    vault_json = json.dumps(vault_ids)
    extra_health = ""
    if vault_ids:
        extra_health = f',"currencies":{ccy_json},"vaultIds":{vault_json}'
    return f"""worker_processes 1;
events {{ worker_connections 256; }}
http {{
  server {{
    listen 8080;
    # Liveness only. Reports this node's configuration, never the bank's reachability.
    location /health {{
      default_type application/json;
      return 200 '{{"edgeId":"{edge_id}","region":"{region}","bank":"{bank_name}","bic":"{bic}","bankSlug":"{slug}","role":"corridor-ingress","upstream":"{upstream}"{extra_health}}}';
    }}
    # Readiness is proxied, so an unreachable upstream fails instead of reporting ready.
    location = /ready {{
      proxy_pass https://{upstream}/health;
      proxy_ssl_server_name on;
      proxy_ssl_verify on;
      proxy_ssl_trusted_certificate /etc/nginx/godaddy-fullchain.pem;
      proxy_set_header Host {upstream};
      proxy_connect_timeout 3s;
      proxy_read_timeout 5s;
      proxy_next_upstream off;
    }}
    location / {{
      proxy_pass https://{upstream};
      proxy_ssl_server_name on;
      proxy_ssl_verify on;
      proxy_ssl_trusted_certificate /etc/nginx/godaddy-fullchain.pem;
      proxy_set_header Host {upstream};
      proxy_set_header X-KoreNet-Edge-Node {edge_id};
      proxy_set_header X-KoreNet-Edge-Region {region};
      proxy_set_header X-KoreNet-Corridor-BIC {bic};
      proxy_set_header X-KoreNet-Bank-Slug {slug};
    }}
  }}
}}
"""


def _docker_service(spec: dict, suffix: str = "sa") -> str:
    slug = spec["bank_slug"]
    port = spec["local_port"]
    edge_id = spec["edge_id"]
    image = _edge_image_for_spec(spec)
    return f"""  edge-{slug}-{suffix}:
    image: {image}
    container_name: korenet-edge-{slug}-{suffix}
    ports:
      - "{port}:8080"
    volumes:
      - ./config/edge-routing/nginx-edge-{slug}-{suffix}.conf:/etc/nginx/nginx.conf:ro
      - ./infra/agent-identity/mtls-cache/godaddy-korenetcloud-fullchain.pem:/etc/nginx/godaddy-fullchain.pem:ro
    environment:
      - KORENET_EDGE_NODE_ID={edge_id}
    restart: unless-stopped
"""


def _k8s_nginx_configmap(
    specs: list[dict],
    configmap_name: str,
    region_label: str,
    production_host: str | None = None,
) -> str:
    """Bundled nginx configs (one key per bank slug)."""
    lines = [
        "---",
        "apiVersion: v1",
        "kind: ConfigMap",
        "metadata:",
        f"  name: {configmap_name}",
        "  namespace: korenet",
        "  labels:",
        "    app.kubernetes.io/part-of: regional-edge-mesh",
        f"    region: {region_label}",
        "data:",
    ]
    for spec in specs:
        slug = spec["bank_slug"]
        lines.append(f"  {slug}.conf: |")
        for conf_line in _nginx_conf(spec, production_host).splitlines():
            lines.append(f"    {conf_line}")
    return "\n".join(lines) + "\n"


def _k8s_deployment_service(
    spec: dict,
    *,
    region_label: str,
    production_host: str,
    nginx_configmap: str,
) -> str:
    edge_id = spec["edge_id"]
    slug = spec["bank_slug"]
    image = _edge_image_for_spec(spec)
    bank_key = spec["bank_key"]
    bic = spec["bic"]
    branch = spec.get("branch_code", "")
    return f"""---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: {edge_id}
  namespace: korenet
  labels:
    app: regional-edge
    region: {region_label}
    bank: {slug}
spec:
  replicas: 1
  selector:
    matchLabels:
      app: regional-edge
      region: {region_label}
      bank: {slug}
  template:
    metadata:
      labels:
        app: regional-edge
        region: {region_label}
        bank: {slug}
        edge-id: {edge_id}
    spec:
      containers:
        - name: edge-gateway
          image: {image}
          imagePullPolicy: IfNotPresent
          ports:
            - containerPort: 8080
              name: http
          env:
            - name: KORENET_EDGE_NODE_ID
              value: {edge_id}
            - name: KORENET_EDGE_REGION
              value: {region_label}
            - name: KORENET_EDGE_UPSTREAM
              value: https://{production_host}
            - name: KORENET_BANK_SLUG
              value: {slug}
            - name: KORENET_BANK_KEY
              value: {bank_key}
            - name: KORENET_BANK_BIC
              value: {bic}
            - name: KORENET_BANK_BRANCH_CODE
              value: "{branch}"
          volumeMounts:
            - name: nginx-config
              mountPath: /etc/nginx/nginx.conf
              subPath: nginx.conf
              readOnly: true
            - name: upstream-ca
              mountPath: /etc/nginx/godaddy-fullchain.pem
              subPath: godaddy-fullchain.pem
              readOnly: true
          readinessProbe:
            httpGet:
              path: /ready
              port: http
            initialDelaySeconds: 3
            periodSeconds: 10
          livenessProbe:
            httpGet:
              path: /health
              port: http
            initialDelaySeconds: 3
            periodSeconds: 30
          resources:
            requests:
              cpu: 50m
              memory: 64Mi
            limits:
              cpu: 250m
              memory: 128Mi
      volumes:
        - name: nginx-config
          configMap:
            name: {nginx_configmap}
            items:
              - key: {slug}.conf
                path: nginx.conf
        - name: upstream-ca
          secret:
            secretName: regional-edge-upstream-ca
            items:
              - key: godaddy-fullchain.pem
                path: godaddy-fullchain.pem
---
apiVersion: v1
kind: Service
metadata:
  name: {edge_id}
  namespace: korenet
  labels:
    app: regional-edge
    region: {region_label}
    bank: {slug}
spec:
  selector:
    app: regional-edge
    region: {region_label}
    bank: {slug}
  ports:
    - port: 80
      targetPort: 8080
      name: http
"""


def _k8s_routing_configmap_us(us_specs: list[dict], routes: list[dict]) -> str:
    """US correspondent routing table ConfigMap (shared mesh control plane data)."""
    edge_ids = {s["edge_id"] for s in us_specs}
    filtered = [
        r for r in routes
        if r.get("from") in edge_ids or r.get("to") in edge_ids
    ]
    routes_blob = json.dumps(filtered, indent=2)
    return f"""---
apiVersion: v1
kind: ConfigMap
metadata:
  name: regional-edge-routes-us-correspondents
  namespace: korenet
  labels:
    app.kubernetes.io/part-of: regional-edge-mesh
    region: usa
    layer: control-plane-routing
data:
  hubEdgeId: edge-usa-eastus
  meshId: regional-edge-mesh
  citibankNyRoutes.json: |
{chr(10).join('    ' + line for line in routes_blob.splitlines())}
"""


def _routes_json() -> dict:
    nodes = []
    for key, spec in REGIONAL_EDGE_SPECS.items():
        entry = {
            "edgeId": spec["edge_id"],
            "region": spec.get("topology_region")
            or (key if key in _BASE_REGIONAL_EDGE_SPECS else "south_africa"),
            "azureRegion": spec["azure_region"],
            "cluster": spec["cluster_name"],
            "localEndpoint": f"http://127.0.0.1:{spec['local_port']}",
            "productionEndpoint": f"https://{spec['production_host']}",
            "currency": spec["currency"],
            "rtgs": spec["rtgs"],
            "routingPriority": spec["routing_priority"],
        }
        if spec.get("bic"):
            entry.update(
                {
                    "corridorBank": spec["corridor_bank"],
                    "bic": spec["bic"],
                    "branchCode": spec.get("branch_code", ""),
                    "koreNetBankSlug": spec["bank_slug"],
                    "bankKey": spec["bank_key"],
                }
            )
        if spec.get("currencies"):
            entry["currencies"] = spec["currencies"]
        if spec.get("multi_currency_vault_ids"):
            entry["vaultIds"] = spec["multi_currency_vault_ids"]
        nodes.append(entry)

    routes = []
    for route in DEFAULT_EDGE_ROUTES:
        routes.append({**route, "latencyTargetMs": 200})

    return {
        "version": "7.7.7",
        "meshId": "regional-edge-mesh",
        "hubEdgeId": "edge-usa-eastus",
        "regions": [
            "usa",
            "canada",
            "uae",
            "south_africa",
            "us_correspondent",
            "apac",
            "middle_east",
            "emea",
        ],
        "apacCorrespondentBankCount": len(build_apac_correspondent_edge_specs()),
        "usCorrespondentBankCount": len(build_us_correspondent_edge_specs()),
        "southAfricaBankCount": len(build_sa_regional_edge_specs()),
        "nodes": nodes,
        "routes": routes,
    }


def _sync_helm_korenet_api_edge_files(routes_payload: dict, us_specs: list[dict]) -> None:
    """Copy routing JSON into korenet-api chart files for ConfigMap binaryData mount."""
    edge_ids = {s["edge_id"] for s in us_specs}
    us_routes = [
        r
        for r in routes_payload["routes"]
        if r.get("from") in edge_ids or r.get("to") in edge_ids
    ]
    us_payload = {
        "hubEdgeId": routes_payload.get("hubEdgeId", "edge-usa-eastus"),
        "meshId": routes_payload.get("meshId", "regional-edge-mesh"),
        "routes": us_routes,
    }
    HELM_API_FILES.mkdir(parents=True, exist_ok=True)
    (HELM_API_FILES / "regional-edge-routes.json").write_text(
        json.dumps(routes_payload, indent=2) + "\n",
        encoding="utf-8",
    )
    (HELM_API_FILES / "regional-edge-routes-us-correspondents.json").write_text(
        json.dumps(us_payload, indent=2) + "\n",
        encoding="utf-8",
    )


def main() -> int:
    sa_specs = [s for k, s in REGIONAL_EDGE_SPECS.items() if k.startswith("sa_")]
    us_specs = list(build_us_correspondent_edge_specs().values())
    emea_specs = list(build_emea_correspondent_edge_specs().values())
    apac_specs = list(build_apac_correspondent_edge_specs().values())
    EDGE_ROUTING.mkdir(parents=True, exist_ok=True)
    K8S_DEPLOY.mkdir(parents=True, exist_ok=True)

    for spec in sa_specs:
        slug = spec["bank_slug"]
        conf_path = EDGE_ROUTING / f"nginx-edge-{slug}-sa.conf"
        conf_path.write_text(_nginx_conf(spec, SA_PRODUCTION_HOST), encoding="utf-8")

    for spec in us_specs:
        slug = spec["bank_slug"]
        conf_path = EDGE_ROUTING / f"nginx-edge-{slug}-us.conf"
        conf_path.write_text(_nginx_conf(spec, US_PRODUCTION_HOST), encoding="utf-8")

    for spec in emea_specs:
        slug = spec["bank_slug"]
        conf_path = EDGE_ROUTING / f"nginx-edge-{slug}-emea.conf"
        conf_path.write_text(_nginx_conf(spec, spec["production_host"]), encoding="utf-8")

    for spec in apac_specs:
        slug = spec["bank_slug"]
        conf_path = EDGE_ROUTING / f"nginx-edge-{slug}-apac.conf"
        conf_path.write_text(_nginx_conf(spec, spec["production_host"]), encoding="utf-8")

    docker_header = """# Local regional edge gateways - USA / Canada / UAE + 18 SA banks
# Proxies to production API hosts; run: docker compose -f docker-compose.regional-edge.yml up -d

services:
"""
    docker_base = """  edge-usa:
    image: korenetsacr.azurecr.io/edge-gateway-usa:77.7.40
    container_name: korenet-edge-usa
    ports:
      - "18080:8080"
    volumes:
      - ./config/edge-routing/nginx-edge-usa.conf:/etc/nginx/nginx.conf:ro
      - ./infra/agent-identity/mtls-cache/godaddy-korenetcloud-fullchain.pem:/etc/nginx/godaddy-fullchain.pem:ro
    extra_hosts:
      - "api.korenet.cloud:host-gateway"
    restart: unless-stopped

  edge-canada:
    image: korenetsacr.azurecr.io/edge-gateway-canada:77.7.40
    container_name: korenet-edge-canada
    ports:
      - "18081:8080"
    volumes:
      - ./config/edge-routing/nginx-edge-canada.conf:/etc/nginx/nginx.conf:ro
      - ./infra/agent-identity/mtls-cache/godaddy-korenetcloud-fullchain.pem:/etc/nginx/godaddy-fullchain.pem:ro
    restart: unless-stopped

  edge-uae:
    image: korenetsacr.azurecr.io/edge-gateway-uae:77.7.40
    container_name: korenet-edge-uae
    ports:
      - "18082:8080"
    volumes:
      - ./config/edge-routing/nginx-edge-uae.conf:/etc/nginx/nginx.conf:ro
      - ./infra/agent-identity/mtls-cache/godaddy-korenetcloud-fullchain.pem:/etc/nginx/godaddy-fullchain.pem:ro
    restart: unless-stopped

"""
    docker_us = "".join(_docker_service(s, "us") for s in us_specs)
    docker_sa = "".join(_docker_service(s, "sa") for s in sa_specs)
    docker_emea = "".join(_docker_service(s, "emea") for s in emea_specs)
    docker_apac = "".join(_docker_service(s, "apac") for s in apac_specs)
    (REPO_ROOT / "docker-compose.regional-edge.yml").write_text(
        docker_header + docker_base + docker_us + docker_sa + docker_emea + docker_apac,
        encoding="utf-8",
    )

    k8s_parts = [
        "---\n# SA bank LOCAL_EDGE gateways on akskoreneet (southafricanorth)\n"
        "# kubectl apply -f k8s-deploy/local-edge-nodes-southafrica-banks.yaml -n korenet\n",
    ]
    k8s_parts.append(f"""apiVersion: v1
kind: ConfigMap
metadata:
  name: regional-edge-routing-sa
  namespace: korenet
  labels:
    app.kubernetes.io/part-of: regional-edge-mesh
    region: south_africa
data:
  bankCount: "18"
  edgeImage: {EDGE_IMAGE_TEMPLATE}
  upstreamCaSecret: regional-edge-upstream-ca
""")
    k8s_parts.append(
        _k8s_nginx_configmap(sa_specs, "regional-edge-nginx-sa", "south_africa", SA_PRODUCTION_HOST)
    )
    for spec in sa_specs:
        k8s_parts.append(
            _k8s_deployment_service(
                spec,
                region_label="south_africa",
                production_host=SA_PRODUCTION_HOST,
                nginx_configmap="regional-edge-nginx-sa",
            )
        )

    k8s_us_parts = [
        "---\n# US correspondent LOCAL_EDGE (Citibank NY) on akskoreneet (eastus)\n"
        "# kubectl apply -f k8s-deploy/local-edge-nodes-us-correspondents.yaml -n korenet\n",
    ]
    k8s_us_parts.append(f"""apiVersion: v1
kind: ConfigMap
metadata:
  name: regional-edge-routing-us
  namespace: korenet
  labels:
    app.kubernetes.io/part-of: regional-edge-mesh
    region: usa
data:
  bankCount: "1"
  edgeImage: {EDGE_IMAGE_TEMPLATE}
  upstreamCaSecret: regional-edge-upstream-ca
""")
    routes_payload = _routes_json()
    k8s_us_parts.append(
        _k8s_nginx_configmap(us_specs, "regional-edge-nginx-us", "usa", US_PRODUCTION_HOST)
    )
    k8s_us_parts.append(_k8s_routing_configmap_us(us_specs, routes_payload["routes"]))
    for spec in us_specs:
        k8s_us_parts.append(
            _k8s_deployment_service(
                spec,
                region_label="usa",
                production_host=US_PRODUCTION_HOST,
                nginx_configmap="regional-edge-nginx-us",
            )
        )
    k8s_us_path = K8S_DEPLOY / "local-edge-nodes-us-correspondents.yaml"
    k8s_us_path.write_text("".join(k8s_us_parts), encoding="utf-8")

    k8s_apac_parts = [
        "---\n# APAC / Canada / MENA correspondent LOCAL_EDGE gateways\n"
        "# kubectl apply -f k8s-deploy/local-edge-nodes-apac-correspondents.yaml -n korenet\n",
    ]
    k8s_apac_parts.append(f"""apiVersion: v1
kind: ConfigMap
metadata:
  name: regional-edge-routing-apac
  namespace: korenet
  labels:
    app.kubernetes.io/part-of: regional-edge-mesh
    region: apac
data:
  bankCount: "0"
  edgeImage: {EDGE_IMAGE_TEMPLATE}
  upstreamCaSecret: regional-edge-upstream-ca
""".replace('"0"', f'"{len(apac_specs)}"'))
    if apac_specs:
        sample_host = apac_specs[0]["production_host"]
        k8s_apac_parts.append(
            _k8s_nginx_configmap(apac_specs, "regional-edge-nginx-apac", "apac", sample_host)
        )
        for spec in apac_specs:
            k8s_apac_parts.append(
                _k8s_deployment_service(
                    spec,
                    region_label=spec.get("topology_region", "apac"),
                    production_host=spec["production_host"],
                    nginx_configmap="regional-edge-nginx-apac",
                )
            )
    k8s_apac_path = K8S_DEPLOY / "local-edge-nodes-apac-correspondents.yaml"
    k8s_apac_path.write_text("".join(k8s_apac_parts), encoding="utf-8")

    k8s_emea_parts = [
        "---\n# EMEA correspondent LOCAL_EDGE (Barclays UK + BPER)\n"
        "# kubectl apply -f k8s-deploy/local-edge-nodes-emea-correspondents.yaml -n korenet\n",
    ]
    if emea_specs:
        k8s_emea_parts.append(
            _k8s_nginx_configmap(
                emea_specs, "regional-edge-nginx-emea", "emea", emea_specs[0]["production_host"]
            )
        )
        for spec in emea_specs:
            k8s_emea_parts.append(
                _k8s_deployment_service(
                    spec,
                    region_label="emea",
                    production_host=spec["production_host"],
                    nginx_configmap="regional-edge-nginx-emea",
                )
            )
    k8s_emea_path = K8S_DEPLOY / "local-edge-nodes-emea-correspondents.yaml"
    k8s_emea_path.write_text("".join(k8s_emea_parts), encoding="utf-8")

    k8s_path = K8S_DEPLOY / "local-edge-nodes-southafrica-banks.yaml"
    k8s_path.write_text("".join(k8s_parts), encoding="utf-8")

    routes_payload = _routes_json()
    routes_path = EDGE_ROUTING / "regional-edge-routes.json"
    routes_path.write_text(json.dumps(routes_payload, indent=2) + "\n", encoding="utf-8")
    _sync_helm_korenet_api_edge_files(routes_payload, us_specs)

    print(
        json.dumps(
            {
                "saBankEdges": len(sa_specs),
                "usCorrespondentEdges": len(us_specs),
                "emeaCorrespondentEdges": len(emea_specs),
                "apacCorrespondentEdges": len(apac_specs),
                "nginxConfigs": len(sa_specs) + len(us_specs) + len(emea_specs) + len(apac_specs),
                "k8sManifestSa": str(k8s_path),
                "k8sManifestUs": str(k8s_us_path),
                "k8sManifestApac": str(k8s_apac_path),
                "k8sManifestEmea": str(k8s_emea_path),
                "routesJson": str(routes_path),
                "dockerCompose": str(REPO_ROOT / "docker-compose.regional-edge.yml"),
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
