# SUPPORTING DOCUMENT — KoreNet Egress IP Allowlist

KoreNet Treasury Operations · 11 October 2026

For bank-side IP whitelisting (S2S / SFTP / FileAct / API channels).
AKS fleet outbound mode: Azure Load Balancer — IPs below are the resolved
public egress addresses per cluster.

## Dedicated edge nodes (per-bank corridors)

| Node | Egress IP | Region | Corridor |
|---|---|---|---|
| vm-edge-standardbank-southafricanorth | 4.221.90.15 | South Africa North | Standard Bank (H2H ISO 20022 + open banking) — provisioned 2026-11-25 |

## South Africa North (primary banking region)

| Cluster | Egress IP |
|---|---|
| aks-korenet-banks-southafricanorth | 102.133.202.254 |
| akskoreneet-san-2 | 102.133.238.195 |
| akskoreneet-san-3 | 20.87.36.166 |

## East US (primary services)

48.216.137.226 · 4.156.232.176 · 13.92.69.153 · 128.203.68.11 · 48.216.145.180 · 135.237.67.215

## Service / load-balancer addresses

172.191.111.161 · 172.191.98.135 · 172.191.137.241

## Notes

- Whitelist all addresses; regional failover may shift outbound traffic between clusters.
- The authoritative per-environment list should be confirmed against the live cluster outbound configuration before go-live — this is the resolved set as of 11 October 2026.
- KoreNet requires the counterparty bank's inbound IP ranges and endpoints in return for edge firewall rules.
