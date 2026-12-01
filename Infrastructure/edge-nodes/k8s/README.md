# Standard Bank edge corridor — WireGuard gateway + EdgeNode VM

Provisioned 2026-11-25/26. Live-verified end-to-end.

## Topology

```
Standard Bank endpoints (openbanking.standardbank.co.za)
   ▲  egress 4.221.90.15 (PIP pip-edge-standardbank-vm)
   │
vm-edge-standardbank-southafricanorth (10.100.80.4, rg-korenet-edge-standard-bank-production)
   │  WireGuard 10.13.13.2 ──UDP/51820──▶ 20.87.241.0 (svc wireguard-edge-gateway-udp, bank-sbzazajj)
   │  VNet peering: vnet-korenet-edge-standard-bank ↔ vnet-korenet-banks-southafricanorth
   ▼
aks-korenet-banks-southafricanorth pods (korenet-edge-gateway 10.50.8.x:8443/8080, agent nodes)
```

## Files

- `wireguard-edge-gateway.yaml` — Deployment (hostNetwork, linuxserver/wireguard, postStart iptables self-heal, /config on PVC)
- `wireguard-edge-gateway-svc.yaml` — UDP LoadBalancer 51820 → stable endpoint 20.87.241.0
- `wireguard-edge-gateway-pvc.yaml` — persists WG keys + peer configs across pod restarts
- `../configs/standard_bank_edge_vm_wg0.conf` — VM-side client config (private key inside; repo-internal)
- VM systemd unit `wg-quick@wg0` keeps tunnel up across reboots

## NSG notes (rg-korenet-edge-standard-bank-production)

- `AllowBanksVnetAll` (pri 102, inbound, src 10.50.0.0/16) — REQUIRED; default VNet-inbound did not match peering return traffic
- `AllowInternetHttps/Http/Dns*` (pri 105-108 outbound) — internet egress for VM
- `AllowSbEgress-*` / `AllowSbIngress-*` — Standard Bank / Cloudflare IPs
- `AllowKoreNetEgress-*` — cluster egress IPs inbound

## Bank-side gate (unchanged)

SB edge still returns HTTP 403 Cloudflare Access from 4.221.90.15 — pending bank-issued
allowlist/QWAC/CF service token. Request doc: `docs/correspondence/2026-11-25-standard-bank-mtls-router-ip-allowlist-request.md`
