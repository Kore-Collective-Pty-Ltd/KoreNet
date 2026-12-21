# api.korenet.cloud DNS cutover / no-op runbook — 2026-12-13

Provenance: LOCAL_IMPLEMENTATION
fabricated: false

Scope: owner-operated DNS instructions only. No production DNS, registrar settings, Azure resources, or Kubernetes configuration were changed while preparing this document.

## 1. Decision: observed DNS already matches the requested API target

**Do not change nameservers or replace a correct API record.** Checks made around **2026-12-13 22:01 UTC** returned `172.191.98.135` for the absolute name `api.korenet.cloud.` from Cloudflare, Google, and one Azure authoritative server. If the repeat checks below agree, this is a **no-op**, not a cutover.

The incident brief reports a stale Azure Front Door classic chain through `reroute.microsoft.com` / `trafficmanager.net`, with addresses such as `20.70.246.20`, and says the classic resource was absent from three accessible subscriptions. Those are **owner-supplied observations**, not independently verified Azure inventory findings here. They do not establish the present authoritative API RRset.

### Live observations (not a zone export)

| Query | Server | Actual observed result |
|---|---|---|
| NS `korenet.cloud.` | `1.1.1.1` | `ns1-06.azure-dns.com`, `ns2-06.azure-dns.net`, `ns3-06.azure-dns.org`, `ns4-06.azure-dns.info` |
| A `api.korenet.cloud.` | `1.1.1.1`, `8.8.8.8` | `172.191.98.135` |
| A `api.korenet.cloud.` | `ns1-06.azure-dns.com.` | `172.191.98.135` |
| CNAME `api.korenet.cloud.` | `8.8.8.8` | No CNAME answer; zone SOA returned |
| AAAA `api.korenet.cloud.` | `1.1.1.1` | No IPv6 address displayed |
| `mcp.korenet.cloud.`, `www.korenet.cloud.` | `1.1.1.1` | Each returned `172.191.98.135` |
| `fnb.korenet.cloud.`, `elite.korenet.cloud.` | `1.1.1.1` | Each returned `172.191.98.135` |
| `dns-cutover-probe-20261213.korenet.cloud.` | `1.1.1.1` | `172.191.98.135` (consistent with wildcard synthesis; not proof of a configured wildcard RRset) |
| `api.korenet.cloud` **without final dot** | `1.1.1.1`, local Windows nslookup | Queried/resolved `api.korenet.cloud.microsoft.com` -> `reroute.microsoft.com` -> `reroute443.trafficmanager.net`; IPv4 `20.112.250.133`, `20.76.201.171`; IPv6 also displayed |
| NS `korenet.cloud` **without final dot** | `1.1.1.1`, local Windows nslookup | Output referenced `korenet.cloud.microsoft.com`, reroute and Traffic Manager, not the intended zone delegation |

**Use trailing dots in DNS diagnostics.** The non-absolute queries reproduced Microsoft suffix expansion in this environment. That result is not evidence that `api.korenet.cloud.` has an AFD CNAME. A Microsoft-side wildcard/search-suffix response can mask a missing/mistyped name or make a readiness test falsely positive. The configured local suffix policy and literal `*.cloud.microsoft.com` RRset were not inspected. Do not delete Microsoft 365 records or attempt to edit Microsoft's zone on this evidence. DNS output alone neither identifies the Azure Front Door resource nor verifies application health.

## 2. Source-of-truth conflicts and DNS ownership

Repository evidence is inconsistent; do not deploy a broad template to fix one host:

| Source and lines | Evidence / interpretation |
|---|---|
| `docs/ops/fnb-korenet-cloud-dns-runbook.md:9-25,47-58` | FNB A -> `172.191.98.135`, TTL 300; May 26, 2026 ingress observation; says `elite` and `api` should use the same ingress. Historical cluster evidence, not a fresh health test. |
| `Infrastructure/bicep/dns-records.bicep:14-24,26-57,63-150` | **Current working-tree defaults are `52.226.139.55`, not `172.191.98.135`**. Declares existing Azure zone, apex, wildcard and named A records, TTL 300. `api` appears in two resource loops. Do not deploy this unchanged. |
| `Infrastructure/DNS-CONFIGURATION.md:6-32,95-100` | Also recommends `52.226.139.55` for selected app hosts; identifies Azure DNS / `korenetprod` and the same four nameservers. Conflicts with requested target and observed DNS. |
| `Infrastructure/bicep/dns-zones.bicep:1-58,88-251` | Azure public zones, apex/wildcard `52.226.139.55`, plus M365 mail/identity records. IaC presence is not deployment proof. |
| `Infrastructure/terraform/dns.tf:1` | Says DNS moved to GoDaddy and Azure DNS configurations removed. Historical/conflicting note, not current delegation proof. |
| `Scripts/godaddy-dns-setup-guide.md:3-7,36-52,190-195` | GoDaddy instructions using old `4.236.240.87`; not the requested target. |
| `KORENET_DNS_CONFIGURATION.md:1-4,23-43,171-188` | September 30, 2025 GoDaddy notes with old `4.255.91.100`. |
| `DNS_MIGRATION_STATUS.md:5-23` | October 5, 2025 Azure DNS / `korenetprod`, same four nameservers; old ingress `4.157.37.241`. |
| `config/runbooks/RB-EIB-TENANT-DNS-001.yaml:26-35` | EIB tenant explicit A -> `172.191.98.135`, TTL 3600; subscription `5ebb02ce-71f3-409b-91d3-e33bd7352b03`, RG `korenetprod`, zone `korenet.cloud`. Resource location is repo evidence, not a fresh ARM lookup. |
| `Infrastructure/qhs-production/6-terraform-dns.tf:35-116` | QHS `api.qhs`, `freedom.qhs`, `qhs` A records default `51.8.19.83`, Cloudflare or optional Azure DNS. Separate deployment intent; do not repoint as part of API work. |

**Where the owner must act:** observed delegation is to **Azure DNS**, not GoDaddy DNS. If GoDaddy is still the registrar (repo notes only; registrar account/registration not independently checked), use it to inspect the domain's nameservers, **leave those unchanged**, and edit the API RRset in the delegated Azure zone. Changing GoDaddy-hosted A records while Azure remains authoritative has no public effect. If delegation differs when executing, stop and identify the actual authoritative provider first. Do not migrate the entire zone or change NS/DS for this incident. A duplicate undelegated zone does not become authoritative simply because it exists.

## 3. Record inventory and exact change boundary

Names below are relative to `korenet.cloud`. This is an inventory of the reviewed DNS artifacts, **not an exhaustive live zone listing**. Enumerating every live record requires an owner-authorized zone export; DNS wildcard answers cannot distinguish explicit records from synthesis.

### Operational change sheet

| Name | Current verified state | Requested target | Owner action |
|---|---|---|---|
| `api` | A answer `172.191.98.135`; no CNAME/AAAA answer observed | **A, single value `172.191.98.135`, TTL 300 seconds** | No data change if already correct. Inspect actual stored TTL before deciding whether to adjust it. If stale at execution, replace as described below. |
| `mcp`, `www` | Both resolve to `172.191.98.135`; explicit-vs-wildcard unknown | Preserve current state | No change; resolution is not evidence of route/TLS readiness. Neither name is declared in the reviewed `dns-records.bicep` named loops. |
| `fnb` | Resolves to `172.191.98.135` | FNB runbook: A `172.191.98.135`, TTL 300 | No change in this API window. |
| `elite` | Resolves to `172.191.98.135` | FNB runbook: same ingress as API | No change. |
| `@`, `*` | Not directly exported; random child returned target | Bicep defaults: A `52.226.139.55` | Preserve; do not expand API scope into apex/wildcard migration. |
| `eib` | Not live-queried here | Dedicated tenant runbook: A `172.191.98.135`, TTL 3600 | Preserve; separate governed runbook. |
| Tenant wildcards (for example `*.TENANT`) | No concrete per-tenant wildcard RRset found in the reviewed DNS files | No verified target/TTL | Preserve/export existing records. Do not invent or publish tenant wildcards. `*` is not evidence of a per-tenant wildcard, and a wildcard certificate is not a DNS record. |
| `api.qhs`, `freedom.qhs`, `qhs` | Not live-queried here | QHS Terraform default A `51.8.19.83`, TTL 300 | Preserve; separate service stack. |

### Complete named A inventory in the reviewed `dns-records.bicep`

All following names have template target `newExternalIp = 52.226.139.55`, TTL 300 (lines 63-139). Current live values were not checked except API. **No bulk update is authorized by this runbook.**

```text
api rpc explorer vault arming sentinel gbcc governance blockscout admin
portal koreid payments settlement treasury lick korechain korebtc korenet
docs health metrics ws wss zerotrust mesh gateway identity audit ledger
oracle bridge exchange compliance custody issuer processor router relay
node p2p zmq monitor alert log trace kafka redis postgres signalr cdn
static assets img
```

The additional service-front-door loop declares `api`, `korenation`, `rrr`, `sahara`, `credential-lifecycle` with template target `serviceFrontDoorIp = 52.226.139.55`, TTL 300 (lines 120-150). Apex `@` and wildcard `*` use `ingressStaticIp = 52.226.139.55`, TTL 300 (lines 20-57). These defaults conflict with the API target in this mission; they are recorded, not endorsed as live truth.

### Non-app records to preserve

`dns-zones.bicep:88-251` declares the following `korenet.cloud` records at TTL 3600. Export and preserve actual production values rather than overwriting them from this inventory:

| Name | Type | Template value |
|---|---|---|
| `@` | MX | Priority 0, `korenet-cloud.mail.protection.outlook.com.` |
| `@` | TXT | `v=spf1 include:spf.protection.outlook.com -all` |
| `_dmarc` | TXT | `v=DMARC1; p=quarantine; rua=mailto:dmarc@korenet.cloud; ruf=mailto:dmarc@korenet.cloud; pct=100` |
| `selector1._domainkey` | CNAME | `selector1-korenet-cloud._domainkey.korenetcloud.onmicrosoft.com.` |
| `selector2._domainkey` | CNAME | `selector2-korenet-cloud._domainkey.korenetcloud.onmicrosoft.com.` |
| `autodiscover` | CNAME | `autodiscover.outlook.com.` |
| `_sipfederationtls._tcp` | SRV | Priority 100, weight 1, port 5061, `sipfed.online.lync.com.` |
| `_sip._tls` | SRV | Priority 100, weight 1, port 443, `sipdir.online.lync.com.` |
| `lyncdiscover` | CNAME | `webdir.online.lync.com.` |
| `sip` | CNAME | `sipdir.online.lync.com.` |
| `enterpriseregistration` | CNAME | `enterpriseregistration.windows.net.` |
| `enterpriseenrollment` | CNAME | `enterpriseenrollment.manage.microsoft.com.` |

Also preserve all actual NS/SOA, DS/DNSSEC configuration, CAA, verification TXT, ACME challenge/delegation records, delegated tenant NS, and records absent from the templates. Legitimate Microsoft mail/Teams targets are **not** API reroute records.

## 4. Preflight and baseline (owner)

1. Repeat absolute-name queries in section 6. Compare every authoritative server and both public resolvers. If all already return the API target, record **no-op** and investigate local suffix/browser/proxy behavior instead of changing DNS.
2. Confirm the intended production Kubernetes context, that `172.191.98.135` remains assigned to its ingress, and API routes/TLS work directly. These checks were **not run** during preparation:

   ```bash
   kubectl config current-context
   kubectl get svc -n ingress-nginx -o wide
   kubectl get ingress -A -o wide
   kubectl get ingress korenet-akskoreneet-korenet-api -n korenet -o yaml
   curl --connect-timeout 10 --max-time 30 --resolve api.korenet.cloud:443:172.191.98.135 -i https://api.korenet.cloud/health
   ```

   Do not use `-k`: certificate chain and hostname validation must succeed. Confirm the API's actual deployed health path and expected body with the service owner; `/health` is a candidate, not a verified success assertion. Require the expected healthy API response, not an arbitrary 200/default site, 404, 503, or login redirect. Direct ingress bypasses AFD WAF/rate-limiting: verify required controls remain in place. Stop if IP assignment, routing, certificate, or health fails.
3. In the DNS account, locate the zone whose assigned nameservers match public delegation. Repo candidate is subscription `5ebb02ce-71f3-409b-91d3-e33bd7352b03` / RG `korenetprod`, but verify before use. Read-only discovery examples:

   ```bash
   az account show --query '{subscription:id,name:name}' -o json
   az network dns zone list --query "[?name=='korenet.cloud'].{id:id,nameServers:nameServers}" -o json
   # After selecting the verified subscription and RG:
   az network dns record-set list --resource-group <VERIFIED_DNS_RG> --zone-name korenet.cloud -o json
   az network dns record-set a show --resource-group <VERIFIED_DNS_RG> --zone-name korenet.cloud --name api -o json
   az network dns record-set cname show --resource-group <VERIFIED_DNS_RG> --zone-name korenet.cloud --name api -o json
   az network dns record-set aaaa show --resource-group <VERIFIED_DNS_RG> --zone-name korenet.cloud --name api -o json
   ```

   A not-found RRset must be distinguished from authorization/network failure. Capture a complete zone export plus API record types, all values, TTLs, aliases/resource references and screenshots in the change ticket. This baseline supplies the **exact rollback values**; the stale CNAME label cannot honestly be invented from a recursive edge IP.
4. If a change is actually needed, lower the existing API record TTL to 300 (or provider minimum if greater), then wait its **previous** TTL before cutting over. Record negative caching TTL if API was absent. Arrange monitoring and a rollback owner. Do not proceed without authority to edit the delegated zone.

## 5. Conditional cutover: exact owner edits

Only execute if fresh authoritative checks show the API is wrong and preflight passes. In Azure DNS portal, open the verified public `korenet.cloud` zone and record set `api`. At a registrar-hosted DNS UI, use these same relative fields **only if it is the authoritative provider at execution**.

| Existing API state (must capture actual values) | Exact change |
|---|---|
| A already contains only `172.191.98.135` | Leave data unchanged; optionally set TTL 300 under the change ticket. |
| A contains stale edge/other IPv4 values | Replace the entire API A RRset with **only `172.191.98.135`**, TTL **300**. Do not add the ingress alongside edge addresses. |
| API CNAME/alias points to an old edge or reroute | Save exact old target/alias configuration and TTL; delete **only the API CNAME/alias**, then create **A / Name `api` / Value `172.191.98.135` / TTL 300**. CNAME and A cannot coexist at the same owner name. |
| API absent or only inherited from wildcard | Create the explicit **A / `api` / `172.191.98.135` / 300**; leave wildcard unchanged. |
| Explicit API AAAA routes elsewhere | Save then remove **only the stale API AAAA** if IPv6 ingress is not supported/verified. Do not invent IPv6 or leave a bypass to the old edge. If IPv6 is required, stop for a verified IPv6 target. |

Do not enter `20.70.246.20` (or another resolved edge IP) as a CNAME or rollback target. Do not delete AFD infrastructure, edit unrelated Microsoft reroutes, modify registrar forwarding globally, or run the broad Bicep/Terraform deployments. There is no need to own the stale AFD resource to remove a confirmed stale API reference in the zone you own. If wrong answers occur only on one recursive resolver, first compare authoritative answers and TTLs; avoid rewriting an already correct RRset.

## 6. Verification commands and acceptance

Commands below are execution instructions; only observations in section 1 were performed. DNS names end in `.` to suppress search suffixes. HTTP URLs intentionally do not use a trailing dot so ordinary Host/SNI and certificate checks remain realistic.

Windows:

```powershell
nslookup -type=NS korenet.cloud. 1.1.1.1
nslookup -type=A api.korenet.cloud. 1.1.1.1
nslookup -type=A api.korenet.cloud. 8.8.8.8
nslookup -type=CNAME api.korenet.cloud. 1.1.1.1
nslookup -type=AAAA api.korenet.cloud. 1.1.1.1
nslookup -type=A api.korenet.cloud. ns1-06.azure-dns.com.
Get-DnsClientGlobalSetting
Get-DnsClient | Select-Object InterfaceAlias,ConnectionSpecificSuffix
# Optional local cache flush after recording baseline; not a public DNS fix:
# Clear-DnsClientCache
```

With dig (Linux/WSL):

```bash
dig @1.1.1.1 korenet.cloud. NS +noall +answer
for ns in ns1-06.azure-dns.com. ns2-06.azure-dns.net. ns3-06.azure-dns.org. ns4-06.azure-dns.info.; do
  for type in A AAAA CNAME; do
    dig @"$ns" api.korenet.cloud. "$type" +norecurse +noall +answer +authority +comments
  done
done
for resolver in 1.1.1.1 8.8.8.8; do
  for host in api mcp www fnb elite; do
    dig @"$resolver" "$host.korenet.cloud." A +noall +answer
  done
done
curl --connect-timeout 10 --max-time 30 -i https://api.korenet.cloud/health
curl --connect-timeout 10 --max-time 30 --resolve api.korenet.cloud:443:172.191.98.135 -i https://api.korenet.cloud/health
```

Acceptance: every authoritative server returns the single API A `172.191.98.135` with intended TTL; no stale API CNAME/alias or unverified IPv6 route; both public resolvers converge after the previous TTL/negative-cache window; TLS validates and both normal and pinned API requests return the expected API health body/status. Compare sibling records to baseline to confirm no collateral changes. Verify from another network and check proxy/browser DNS settings if local behavior differs. Observe errors/latency for at least 30 minutes and through the previous TTL window. DNS success is **not** tenant readiness, backend health, or payment/settlement authorization.

## 7. Rollback

Trigger rollback if previously passing direct-ingress/API TLS or functional tests fail after the change, or API errors materially regress. If failure is only cached DNS, investigate authoritative/public divergence before reverting.

1. Restore the **complete prior API RRsets from the captured baseline**, including original A values, original CNAME target or Azure alias reference, AAAA values, metadata and TTLs. When restoring a CNAME, first remove the new API A and any incompatible same-name data created during this change. Never reconstruct the prior CNAME from its resolved edge address.
2. If API had no explicit record before, delete only the explicit record created by this change so prior wildcard behavior resumes. Restore any removed API AAAA and original TTL independently. Do not modify `*`, tenant records, mail, or nameservers.
3. Repeat authoritative and public resolver checks against the **baseline**, then normal API health and monitoring. Resolver caches may retain the new answer until its TTL expires; rollback is not instantaneous. Reverting to an already broken edge restores baseline, not service health; inform the owner accordingly.
4. Record timestamps, old/new RRsets, before/after health output, provider change audit ID, decision and incident outcome. If no DNS write occurred, there is nothing to roll back. Any local suffix-policy remediation is a separate change with its own baseline.

## 8. Outstanding evidence / follow-up

- No current ARM export, registrar login, all-authoritative-server comparison, Kubernetes health, TLS handshake or live application readiness was verified here.
- Resolve the `52.226.139.55` versus `172.191.98.135` IaC/document conflict with the owner before any later deployment; this document intentionally does not rewrite existing infrastructure intent.
- Determine whether `mcp`/`www` and tenant hosts have explicit RRsets or wildcard-derived answers from the full authoritative zone export. No per-tenant wildcard cutover is specified without evidence.
- The specific classic AFD resource location remains unverified; do not treat suffix-expanded Microsoft responses as proof that the absolute API host routes through it.
