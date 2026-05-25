#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generate nginx, docker-compose, k8s, and routes JSON for all SA bank LOCAL_EDGE nodes."""

from __future__ import annotations

import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
EDGE_ROUTING = REPO_ROOT / "config" / "edge-routing"
K8S_DEPLOY = REPO_ROOT / "k8s-deploy"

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


def _nginx_conf(spec: dict, production_host: str | None = None) -> str:
    edge_id = spec["edge_id"]
    slug = spec["bank_slug"]
    bank_name = spec["corridor_bank"].replace('"', "'")
    bic = spec["bic"]
    upstream = production_host or spec["production_host"]
    region = spec.get("topology_region", "south_africa")
    return f"""worker_processes 1;
events {{ worker_connections 256; }}
http {{
  server {{
    listen 8080;
    location /health {{
      default_type application/json;
      return 200 '{{"edgeId":"{edge_id}","region":"{region}","bank":"{bank_name}","bic":"{bic}","bankSlug":"{slug}","status":"LIVE"}}';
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
    return f"""  edge-{slug}-{suffix}:
    image: nginx:1.27-alpine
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


def _k8s_nginx_configmap(sa_specs: list[dict]) -> str:
    """Bundled nginx configs for all SA bank edge gateways (one key per bank slug)."""
    lines = [
        "---",
        "apiVersion: v1",
        "kind: ConfigMap",
        "metadata:",
        "  name: regional-edge-nginx-sa",
        "  namespace: korenet",
        "  labels:",
        "    app.kubernetes.io/part-of: regional-edge-mesh",
        "    region: south_africa",
        "data:",
    ]
    for spec in sa_specs:
        slug = spec["bank_slug"]
        lines.append(f"  {slug}.conf: |")
        for conf_line in _nginx_conf(spec).splitlines():
            lines.append(f"    {conf_line}")
    return "\n".join(lines) + "\n"


def _k8s_deployment_service(spec: dict) -> str:
    edge_id = spec["edge_id"]
    slug = spec["bank_slug"]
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
    region: south_africa
    bank: {slug}
spec:
  replicas: 1
  selector:
    matchLabels:
      app: regional-edge
      region: south_africa
      bank: {slug}
  template:
    metadata:
      labels:
        app: regional-edge
        region: south_africa
        bank: {slug}
        edge-id: {edge_id}
    spec:
      containers:
        - name: edge-gateway
          image: nginx:1.27-alpine
          imagePullPolicy: IfNotPresent
          ports:
            - containerPort: 8080
              name: http
          env:
            - name: KORENET_EDGE_NODE_ID
              value: {edge_id}
            - name: KORENET_EDGE_REGION
              value: south_africa
            - name: KORENET_EDGE_UPSTREAM
              value: https://{SA_PRODUCTION_HOST}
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
              path: /health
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
            name: regional-edge-nginx-sa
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
    bank: {slug}
spec:
  selector:
    app: regional-edge
    region: south_africa
    bank: {slug}
  ports:
    - port: 80
      targetPort: 8080
      name: http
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
        nodes.append(entry)

    routes = []
    for route in DEFAULT_EDGE_ROUTES:
        routes.append({**route, "latencyTargetMs": 200})

    return {
        "version": "7.7.7",
        "meshId": "regional-edge-mesh",
        "hubEdgeId": "edge-usa-eastus",
        "regions": ["usa", "canada", "uae", "south_africa", "us_correspondent"],
        "usCorrespondentBankCount": len(build_us_correspondent_edge_specs()),
        "southAfricaBankCount": len(build_sa_regional_edge_specs()),
        "nodes": nodes,
        "routes": routes,
    }


def main() -> int:
    sa_specs = [s for k, s in REGIONAL_EDGE_SPECS.items() if k.startswith("sa_")]
    us_specs = list(build_us_correspondent_edge_specs().values())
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

    docker_header = """# Local regional edge gateways - USA / Canada / UAE + 18 SA banks
# Proxies to production API hosts; run: docker compose -f docker-compose.regional-edge.yml up -d

services:
"""
    docker_base = """  edge-usa:
    image: nginx:1.27-alpine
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
    image: nginx:1.27-alpine
    container_name: korenet-edge-canada
    ports:
      - "18081:8080"
    volumes:
      - ./config/edge-routing/nginx-edge-canada.conf:/etc/nginx/nginx.conf:ro
      - ./infra/agent-identity/mtls-cache/godaddy-korenetcloud-fullchain.pem:/etc/nginx/godaddy-fullchain.pem:ro
    restart: unless-stopped

  edge-uae:
    image: nginx:1.27-alpine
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
    (REPO_ROOT / "docker-compose.regional-edge.yml").write_text(
        docker_header + docker_base + docker_us + docker_sa,
        encoding="utf-8",
    )

    k8s_parts = [
        "---\n# SA bank LOCAL_EDGE gateways on akskoreneet (southafricanorth)\n"
        "# kubectl apply -f k8s-deploy/local-edge-nodes-southafrica-banks.yaml -n korenet\n",
    ]
    k8s_parts.append("""apiVersion: v1
kind: ConfigMap
metadata:
  name: regional-edge-routing-sa
  namespace: korenet
  labels:
    app.kubernetes.io/part-of: regional-edge-mesh
    region: south_africa
data:
  bankCount: "18"
  edgeImage: nginx:1.27-alpine
  upstreamCaSecret: regional-edge-upstream-ca
""")
    k8s_parts.append(_k8s_nginx_configmap(sa_specs))
    for spec in sa_specs:
        k8s_parts.append(_k8s_deployment_service(spec))

    k8s_us_parts = [
        "---\n# US correspondent LOCAL_EDGE (Citibank NY) on akskoreneet (eastus)\n"
        "# kubectl apply -f k8s-deploy/local-edge-nodes-us-correspondents.yaml -n korenet\n",
    ]
    k8s_us_parts.append("""apiVersion: v1
kind: ConfigMap
metadata:
  name: regional-edge-routing-us
  namespace: korenet
  labels:
    app.kubernetes.io/part-of: regional-edge-mesh
    region: usa
data:
  bankCount: "1"
  edgeImage: nginx:1.27-alpine
  upstreamCaSecret: regional-edge-upstream-ca
""")
    k8s_us_parts.append(_k8s_nginx_configmap(us_specs))
    for spec in us_specs:
        k8s_us_parts.append(_k8s_deployment_service(spec))
    k8s_us_path = K8S_DEPLOY / "local-edge-nodes-us-correspondents.yaml"
    k8s_us_path.write_text("".join(k8s_us_parts), encoding="utf-8")

    k8s_path = K8S_DEPLOY / "local-edge-nodes-southafrica-banks.yaml"
    k8s_path.write_text("".join(k8s_parts), encoding="utf-8")

    routes_path = EDGE_ROUTING / "regional-edge-routes.json"
    routes_path.write_text(json.dumps(_routes_json(), indent=2) + "\n", encoding="utf-8")

    print(
        json.dumps(
            {
                "saBankEdges": len(sa_specs),
                "usCorrespondentEdges": len(us_specs),
                "nginxConfigs": len(sa_specs) + len(us_specs),
                "k8sManifestSa": str(k8s_path),
                "k8sManifestUs": str(k8s_us_path),
                "routesJson": str(routes_path),
                "dockerCompose": str(REPO_ROOT / "docker-compose.regional-edge.yml"),
            }
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
