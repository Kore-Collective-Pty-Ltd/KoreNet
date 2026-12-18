# CRM Single Route Runbook

## Canonical Route

`crm.korenet.cloud -> 172.191.98.135 -> ingress-nginx-controller -> default/crm-portal:8080`

This is the only permitted CRM ingress and authentication callback route.

## Retired Routes

| Route | Target | Enforcement |
| --- | --- | --- |
| Azure Web App Routing nginx | `app-routing-system/nginx` / `51.8.44.138` | `default/crm-portal` `NetworkPolicy` only permits `ingress-nginx` controller pods |
| KoreCRM Helm ingress | `korenet-akskoreneet-korecrm` / `crm.korenet.cloud` | `Infrastructure/helm/korenet-umbrella/charts/korecrm/values.yaml` sets `ingress.enabled: false` |
| Public DNS lame delegation | Registrar delegates `korenet.cloud` to `ns*-09.azure-dns.*` | Registrar must delegate to the active Azure DNS zone nameservers below |

## Required Registrar Nameservers

The active Azure DNS zone for `korenet.cloud` is authoritative on:

```text
ns1-06.azure-dns.com
ns2-06.azure-dns.net
ns3-06.azure-dns.org
ns4-06.azure-dns.info
```

If the registrar points `korenet.cloud` at `ns*-09.azure-dns.*`, external resolvers receive REFUSED/SERVFAIL. That breaks Microsoft 365 / Entra auth callbacks for `crm.korenet.cloud`.

## Azure DNS Guardrail

Deploy `Infrastructure/bicep/crm-dns-single-route.bicep` in the DNS zone resource group to pin `crm.korenet.cloud` to the canonical ingress IP:

```bash
az deployment group create \
  --resource-group korenetprod \
  --template-file Infrastructure/bicep/crm-dns-single-route.bicep
```

## Verification

```bash
dig @ns1-06.azure-dns.com crm.korenet.cloud +short
dig @8.8.8.8 crm.korenet.cloud +short
curl --resolve crm.korenet.cloud:443:172.191.98.135 --connect-timeout 5 --max-time 10 https://crm.korenet.cloud/health
curl --connect-timeout 5 --max-time 10 https://crm.korenet.cloud/api/m365/status
```

Expected:

- Azure DNS and public resolvers return only `172.191.98.135`.
- `/health` returns immediately from `crm-portal`.
- M365 status succeeds quickly or fails fast with an explicit error.
- No CRM traffic appears in `app-routing-system/nginx`.
