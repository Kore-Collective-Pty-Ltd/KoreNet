# KoreNet RTGS Coordinates and Certificate Pack

**Intended recipient:** South African National Defence Force (SANDF) onboarding team  
**Document reference:** KRN-RTGS-SANDF-COORDS-20260818-001  
**Generated:** 2026-08-18T08:57:44Z  
**Classification:** Confidential - technical onboarding  
**Status:** INITIAL COORDINATE PACK - DEDICATED EGRESS AND CLIENT mTLS PENDING

This document supplies the currently verified KoreNet RTGS network coordinates and public server certificate fingerprint for technical allowlisting. It is not a payment instruction, proof of funds, settlement confirmation, SANDF approval, or authority to move value.

## 1. KoreNet RTGS Inbound Coordinates

Use these coordinates when SANDF or its authorized private RTGS operator connects to KoreNet.

| Field | Verified value |
|---|---|
| Service | KoreNet RTGS Connector |
| Public hostname | `rtgs-connector.korenet.cloud` |
| Public IPv4 address | `172.191.98.135` |
| Transport | HTTPS over TCP 443 |
| Submission route | `/api/sarb/rtgs/settle` |
| Full submission URL | `https://rtgs-connector.korenet.cloud/api/sarb/rtgs/settle` |
| Message family | ISO 20022 `pacs.008`; response processing expects `pacs.002` |
| Current deployment | `1/1` ready |
| Current image | `korenetsacr.azurecr.io/korenet/rtgs-connector:7.7.7` |

The submission route is an authenticated financial interface. Successful network allowlisting alone does not authorize a transaction or bypass application authentication, human RBAC, maker-checker controls, transaction validation, or audit requirements.

## 2. Public Server TLS Certificate

The following certificate was observed directly from `rtgs-connector.korenet.cloud:443` at generation time.

| Certificate field | Verified value |
|---|---|
| Subject | `CN=*.korenet.cloud` |
| DNS name | `*.korenet.cloud` |
| Issuer | `GoDaddy TLS Intermediate CA DV - R1v1, O=GoDaddy.com, C=US` |
| Valid from | `2026-07-31T15:40:08Z` |
| Valid until | `2027-02-14T15:40:08Z` |
| SHA-256 fingerprint | `FB:E7:12:B8:67:4C:DD:C9:86:25:79:00:89:E6:34:FF:C8:3F:0B:C5:DC:88:8F:D6:8A:DD:EC:20:7A:33:2C:58` |

### Fingerprint Without Separators

`FBE712B8674CDDC98625790089E634FFC83F0BC5DC888FD68ADDEC207A332C58`

This is KoreNet's public **server TLS certificate**. It is not KoreNet's outbound mTLS client certificate. The client-certificate fingerprint remains pending issuance and Key Vault installation.

## 3. Current KoreNet Outbound Source Allowlist

If SANDF or its private RTGS operator permits temporary connectivity from the current shared AKS egress, all six addresses must be allowlisted. Azure Resource Graph verified every address as a Static Standard public IP at generation time.

| Source IPv4 | Allocation | SKU |
|---|---|---|
| `4.156.232.176` | Static | Standard |
| `13.92.69.153` | Static | Standard |
| `48.216.137.226` | Static | Standard |
| `48.216.145.180` | Static | Standard |
| `128.203.68.11` | Static | Standard |
| `135.237.67.215` | Static | Standard |

These are shared-cluster coordinates. They should be replaced in the final production ACK by the single dedicated RTGS public IP after governed deployment.

## 4. Planned Dedicated Production Coordinates

| Field | Planned value | Current state |
|---|---|---|
| Public IP resource | `pip-aks-rtgs-egress` | NOT DEPLOYED |
| NAT Gateway | `nat-aks-rtgs-egress` | NOT DEPLOYED |
| Dedicated subnet | `10.225.0.0/24` | NOT DEPLOYED |
| Dedicated AKS node pool | `rtgsegress` | NOT DEPLOYED |
| Dedicated Workload Identity | `uami-rtgs-connector-korenet-prod` | SOURCE-DEFINED; NOT DEPLOYED |
| KoreNet peer/client ID | PENDING PRIVATE RTGS OPERATOR ISSUANCE | BLOCKER |
| Outbound client mTLS fingerprint | PENDING CERTIFICATE ISSUANCE | BLOCKER |

The governed source runbook is `RB-RTGS-PRIVATE-EGRESS-001`. Its source registration does not mean the infrastructure or connector image has been deployed.

## 5. Bilateral Inbound Allowlisting Required From SANDF

KoreNet requires the following from SANDF or its authorized private RTGS operator before inbound production peering can be enabled:

1. Static source IPv4 addresses or CIDR ranges.
2. Client mTLS certificate or approved issuing CA chain.
3. SHA-256 fingerprint of the presented client certificate.
4. Legal/operator name associated with that certificate.
5. Production server hostname and server certificate chain.
6. KoreNet peer/client identifier issued by the private RTGS operator.
7. Supported TLS versions, cipher policy, and revocation method.
8. `pacs.008` and `pacs.002` versions, ACK/NACK schema, timeout, retry, duplicate, and idempotency rules.

Inbound peer IP allowlisting and peer client-certificate verification are not currently deployed because these SANDF/private-operator values have not been supplied.

## 6. SANDF Initial ACK

Please return the completed fields through an authenticated channel.

| ACK field | Response |
|---|---|
| KoreNet reference | `KRN-RTGS-SANDF-COORDS-20260818-001` |
| SANDF/private RTGS operator legal name | PENDING |
| Environment | TEST / PRODUCTION |
| KoreNet hostname accepted | YES / NO |
| KoreNet public server fingerprint accepted | YES / NO |
| Current six KoreNet source IPs allowlisted | YES / NO / NOT APPLICABLE |
| Dedicated KoreNet IP required before testing | YES / NO |
| SANDF/private operator source IPs/CIDRs | PENDING |
| SANDF/private operator client-cert fingerprint | PENDING |
| SANDF/private operator server-cert fingerprint | PENDING |
| KoreNet peer/client ID | PENDING |
| `pacs.008` profile/version | PENDING |
| `pacs.002` ACK profile/version | PENDING |
| Test window UTC | PENDING |
| Technical contact | PENDING |
| Authorized acknowledgement name/role | PENDING |
| ACK timestamp UTC | PENDING |

## 7. Readiness Statement

**Current verdict: COORDINATES AVAILABLE; BILATERAL PRODUCTION PEERING NOT READY.**

The current hostname, public IPv4, server certificate, and shared source IPs are verified and included in this pack. Production readiness additionally requires the dedicated egress deployment, immutable mTLS-enabled connector image, four Key Vault peer entries, SANDF/private-operator source coordinates, bilateral certificate exchange, successful test handshakes, application authorization, and signed ACK.

## 8. Evidence and Limitations

| Finding | Supporting evidence | Confidence | Limitation |
|---|---|---|---|
| Host and ingress address | Live AKS Ingress and DNS query | High | May change only through infrastructure update |
| Deployment readiness and image | Live AKS Deployment query | High | Existing image does not include pending mTLS rollout |
| Public server certificate | Direct TLS handshake | High | Server identity only, not outbound client identity |
| Six source IPs | Azure Resource Graph public-IP records | High | Shared cluster egress, not dedicated RTGS egress |
| Dedicated resource status | Azure resource inventory returned no matching resources | High | Source definitions exist but are not deployed |
| SANDF-side coordinates and approval | No approved records supplied | High | Cannot be determined; all SANDF fields remain pending |

No missing SANDF or private-operator values have been inferred or invented. Certificate private keys, passwords, tokens, account details, and payment data are intentionally excluded.