#!/usr/bin/env bash
set -euo pipefail

RG="${1:-}"; AKS="${2:-}"; REGION="${3:-}"; DNS_RG="${4:-}"; DNS_ZONE="${5:-}"

if [[ -z "$RG" || -z "$AKS" || -z "$REGION" || -z "$DNS_RG" || -z "$DNS_ZONE" ]]; then
  echo "Usage: $0 <RESOURCE_GROUP> <AKS_NAME> <REGION> <DNS_ZONE_RG> <DNS_ZONE>"
  exit 1
fi

timestamp="$(date -u +%Y%m%dT%H%M%SZ)"
outdir="./triage_${AKS}_${timestamp}"
mkdir -p "$outdir"

echo "[1/12] Subscription & caller"
az account show > "$outdir/subscription.json"
az ad signed-in-user show > "$outdir/signed_in_user.json" || true

echo "[2/12] AKS details"
az aks show -g "$RG" -n "$AKS" -o json > "$outdir/aks_show.json"

echo "[3/12] Get credentials"
az aks get-credentials -g "$RG" -n "$AKS" --overwrite-existing || true

echo "[4/12] Nodes, pods & top"
kubectl get nodes -o wide > "$outdir/nodes.txt" || true
kubectl top nodes > "$outdir/top_nodes.txt" || true
kubectl top pods -A > "$outdir/top_pods.txt" || true
kubectl get pods -A -o wide > "$outdir/pods_all.txt"

echo "[5/12] Ingress, services, cert-manager, events"
kubectl get ing --all-namespaces -o wide > "$outdir/ingress_all.txt" || true
kubectl describe ing --all-namespaces > "$outdir/ingress_describe.txt" || true
kubectl get svc --all-namespaces -o wide > "$outdir/svcs_all.txt" || true
kubectl get deployment --all-namespaces -o wide > "$outdir/deployments_all.txt" || true
kubectl get certificates --all-namespaces -o wide > "$outdir/certificates_all.txt" || true
kubectl get events -A --sort-by=.lastTimestamp > "$outdir/events.txt" || true

echo "[6/12] Ingress controller logs (tries several common selectors)"
for sel in "app.kubernetes.io/name=ingress-nginx" "app=nginx-ingress" "component=controller" ; do
  kubectl logs -n ingress-nginx -l "$sel" --tail=500 > "$outdir/ingress_logs_${sel//[^a-zA-Z0-9]/_}.log" 2>/dev/null || true
done

echo "[7/12] Public IPs, LB & probes"
az network public-ip list -g "$RG" -o json > "$outdir/public_ips.json"
az network lb list -g "$RG" -o json > "$outdir/loadbalancers.json"
for lb in $(az network lb list -g "$RG" --query "[].name" -o tsv); do
  az network lb probe list -g "$RG" --lb-name "$lb" -o json > "$outdir/lb_${lb}_probes.json" || true
  az network lb rule list -g "$RG" --lb-name "$lb" -o json > "$outdir/lb_${lb}_rules.json" || true
done

echo "[8/12] Effective NSG and routes for NICs and subnets"
az network nic list -g "$RG" -o json > "$outdir/nics.json"
for nic in $(jq -r '.[].id' "$outdir/nics.json"); do
  name=$(basename "$nic")
  az network nic show-effective-nsg --ids "$nic" > "$outdir/effective_nsg_${name}.json" || true
  az network nic show-effective-route-table --ids "$nic" > "$outdir/effective_routes_${name}.json" || true
done
vnet=$(jq -r '.agentPoolProfiles[0].vnetSubnetId' "$outdir/aks_show.json" | sed 's#/subscriptions/[^/]*/resourceGroups/[^/]*/providers/Microsoft.Network/virtualNetworks/##' | sed 's#/subnets/.*##' || true)
az network vnet list -g "$RG" -o json > "$outdir/vnets.json"

echo "[9/12] Network Watcher connectivity tests (if Network Watcher exists)"
NW=$(az network watcher list -g "$RG" -o json | jq -r '.[0].id // empty')
if [[ -n "$NW" ]]; then
  for ip in $(jq -r '.[].ipAddress' "$outdir/public_ips.json" | sort -u); do
    if [[ -n "$ip" ]]; then
      az network watcher test-connectivity --source-resource "$NW" --dest-address "$ip" --dest-port 443 --protocol Tcp > "$outdir/connectivity_${ip}.json" || true
    fi
  done
fi

echo "[10/12] DNS"
az network dns record-set list -g "$DNS_RG" -z "$DNS_ZONE" -o json > "$outdir/dns_records.json" || true
dig_out="$outdir/dig_results.txt"
for host in api.korenet.cloud vault.korenet.cloud command.korenet.cloud; do
  echo "---- $host ----" >> "$dig_out"
  dig +short "$host" | sed 's/^/ /' >> "$dig_out"
  dig +trace "$host" | sed 's/^/ /' >> "$dig_out"
done

echo "[11/12] App Gateway / Front Door / Firewall check (resource lists)"
az network application-gateway list -g "$RG" -o json > "$outdir/appgw.json" || true
az network front-door list -g "$RG" -o json > "$outdir/frontdoors.json" || true
az network firewall list -g "$RG" -o json > "$outdir/firewalls.json" || true

echo "[12/12] Package and summary"
tar -czf "${outdir}.tgz" -C "$outdir" . || true
echo "Triage artifacts saved to ${outdir} and ${outdir}.tgz"
