# KoreNet Private RTGS Initial Setup and KYC Pack

**Document reference:** KRN-RTGS-KYC-INITIAL-20260818-001  
**Version:** 0.1  
**Generated:** 2026-08-18T08:24:32Z  
**Classification:** Confidential - bilateral onboarding  
**Readiness:** NOT READY FOR PRODUCTION PEERING

This document is an initial technical-onboarding and due-diligence pack. It is not a payment instruction, proof of funds, settlement confirmation, regulatory approval, or authorization to exchange value. Fields not supported by approved source records are marked `PENDING` and must be independently verified by the receiving institution.

## 1. Counterparty Identification

| Field | KoreNet response | Evidence status |
|---|---|---|
| Operating legal entity | Kore Collective (Pty) Ltd | VERIFIED FROM REPOSITORY RECORD |
| Company registration number | 2020/118214/07 | VERIFIED FROM REPOSITORY RECORD |
| Platform/service | KoreNet private RTGS connector | VERIFIED FROM DEPLOYED SERVICE METADATA |
| Jurisdiction and incorporation certificate | PENDING DOCUMENTARY VERIFICATION | REQUIRED |
| Registered business address | PENDING DOCUMENTARY VERIFICATION | REQUIRED |
| Tax/VAT registrations | PENDING DOCUMENTARY VERIFICATION | REQUIRED IF APPLICABLE |
| LEI | PENDING DOCUMENTARY VERIFICATION | REQUIRED IF APPLICABLE |
| Authorized representatives | PENDING IDENTITY AND AUTHORITY VERIFICATION | REQUIRED |
| Ultimate beneficial ownership | PENDING DOCUMENTARY VERIFICATION | REQUIRED |

## 2. Current KoreNet Technical Coordinates

These are the currently observed shared-cluster coordinates. They are provided for initial connectivity planning only. They do not represent the planned dedicated RTGS egress deployment.

| Coordinate | Value | Status |
|---|---|---|
| Public host | `rtgs-connector.korenet.cloud` | LIVE |
| Transport | HTTPS over TCP 443 | LIVE |
| RTGS API route | `/api/sarb/rtgs/settle` | IMPLEMENTED |
| Payload family | ISO 20022 `pacs.008`; response handling expects `pacs.002` | IMPLEMENTED |
| KoreNet peer/client ID | PENDING ISSUANCE BY PRIVATE RTGS OPERATOR | BLOCKER |
| Dedicated outbound IP | PENDING GOVERNED DEPLOYMENT | BLOCKER |
| Outbound mTLS client certificate | PENDING ISSUANCE AND KEY VAULT INSTALLATION | BLOCKER |
| Inbound peer allowlist | PENDING PEER SOURCE IPS AND CLIENT CERTIFICATE | BLOCKER |

### 2.1 Current Shared AKS Outbound IPs

The private RTGS operator must allowlist all six addresses only if temporary shared-cluster testing is explicitly approved. Production peering should use the single dedicated RTGS IP after deployment.

- `48.216.137.226`
- `4.156.232.176`
- `13.92.69.153`
- `128.203.68.11`
- `48.216.145.180`
- `135.237.67.215`

### 2.2 Current Public Server TLS Certificate

| Field | Value |
|---|---|
| Subject | `CN=*.korenet.cloud` |
| DNS coverage | `*.korenet.cloud` |
| Issuer | `GoDaddy TLS Intermediate CA DV - R1v1` |
| SHA-256 fingerprint | `FB:E7:12:B8:67:4C:DD:C9:86:25:79:00:89:E6:34:FF:C8:3F:0B:C5:DC:88:8F:D6:8A:DD:EC:20:7A:33:2C:58` |
| Valid from | 2026-07-31T15:40:08Z |
| Valid until | 2027-02-14T15:40:08Z |

This is the public server certificate presented by the KoreNet ingress. It is not the outbound mTLS client certificate. The outbound client-certificate fingerprint must be added to the final ACK after issuance and Key Vault installation.

## 3. Planned Production Peering Controls

| Control | Planned implementation | Current state |
|---|---|---|
| Dedicated egress | Static Standard public IP through RTGS-only NAT Gateway | VALIDATED; NOT DEPLOYED |
| Workload isolation | Dedicated tainted AKS node pool `rtgsegress` | VALIDATED; NOT DEPLOYED |
| Dedicated subnet | `10.225.0.0/24` in the existing AKS VNet | VALIDATED; NOT DEPLOYED |
| Outbound mTLS | PKCS#12 client certificate with private key and Client Authentication EKU | CODED AND TESTED; NOT DEPLOYED |
| Secret custody | Azure Key Vault with Secrets Store CSI and Workload Identity | DEFINED; IDENTITY AND SECRETS PENDING |
| Inbound source restriction | Private RTGS peer static IP allowlist | PEER INPUT REQUIRED |
| Inbound client authentication | Validate peer client certificate or issuing CA | PEER INPUT REQUIRED |
| Endpoint validation | Absolute HTTPS endpoint required; no default fallback | CODED AND TESTED; NOT DEPLOYED |
| Peer identity | Private RTGS client ID required on every outbound request | PEER INPUT REQUIRED |
| Readiness | Fail closed if ledger, signer, endpoint, client ID, or mTLS certificate is unavailable | CODED AND TESTED; NOT DEPLOYED |

## 4. Information Required From Private RTGS Operator

The private RTGS operator must return the following onboarding coordinates through an authenticated channel:

1. Production HTTPS submission endpoint.
2. KoreNet peer/client ID or bilateral participant identifier.
3. Static outbound source IP address or CIDR ranges for inbound allowlisting.
4. Client certificate or issuing CA chain for inbound mTLS validation.
5. Expected fingerprint for KoreNet's outbound client certificate after certificate signing.
6. Supported TLS versions, cipher policy, SNI requirements, and certificate revocation method.
7. ISO 20022 message versions and required profiles for `pacs.008` and `pacs.002`.
8. ACK/NACK transport, schema, timeout, retry, duplicate-detection, and idempotency rules.
9. UETR format and correlation requirements.
10. Test and production cutover windows, support contacts, and incident-escalation procedure.

## 5. Bilateral Whitelisting Matrix

| Direction | Whitelisting party | Required data | Current state |
|---|---|---|---|
| KoreNet to private RTGS | Private RTGS operator | Dedicated KoreNet source IP, client ID, outbound client-cert fingerprint | PENDING |
| Private RTGS to KoreNet | KoreNet | Peer source IPs, peer client certificate/CA, agreed callback route | PENDING |
| KoreNet server identity | Private RTGS operator | KoreNet hostname and public server-cert chain/fingerprint | AVAILABLE IN THIS PACK |
| Private RTGS server identity | KoreNet | Peer hostname, server certificate chain, trust and revocation policy | PENDING |

## 6. Comprehensive KYC and Due-Diligence Register

No item marked `PENDING` is represented as complete, cleared, or approved.

| Due-diligence item | Required evidence | Status |
|---|---|---|
| Legal existence | Current company registration certificate | PENDING |
| Registered address | Recent official registry extract or acceptable address evidence | PENDING |
| Directors and officers | Current registry extract and identity documents | PENDING |
| Beneficial ownership | Ownership register and UBO declarations | PENDING |
| Authority to contract | Board resolution, mandate, or delegated authority | PENDING |
| Tax status | Applicable tax/VAT registration and status evidence | PENDING |
| Banking relationship | Bank-issued account confirmation for the intended settlement account | PENDING |
| Source of funds | Transaction-specific source-of-funds evidence | PENDING PER TRANSACTION |
| Source of wealth | Risk-based evidence where required | PENDING RISK ASSESSMENT |
| AML screening | Current independent AML screening result | PENDING |
| Sanctions screening | Current entity, UBO, director, and counterparty screening | PENDING |
| PEP screening | Current director and UBO PEP screening | PENDING |
| Adverse media | Current risk-based adverse-media review | PENDING |
| Regulatory permissions | Applicable licenses, exemptions, or legal basis | PENDING LEGAL REVIEW |
| Data protection | Data-processing terms and cross-border data assessment | PENDING |
| Information security | Security questionnaire, incident process, and control evidence | PENDING |
| Business continuity | BCP/DR evidence and recovery objectives | PENDING |
| Transaction monitoring | Rules, escalation, retention, and audit evidence | PENDING |
| Settlement finality | Bilateral legal and operational finality terms | PENDING LEGAL REVIEW |

## 7. Required Key Vault Entries

The following names are defined but were not present in Key Vault at generation time:

- `RTGS-CLIENT-CERT-PFX`
- `RTGS-CLIENT-CERT-PASSWORD`
- `RTGS-PRIVATE-ENDPOINT`
- `RTGS-PRIVATE-CLIENT-ID`

Certificate material and passwords must be supplied directly to Azure Key Vault by an authorized operator. They must not be sent by email, placed in this PDF, committed to source control, or pasted into chat.

## 8. Initial ACK Template

The private RTGS operator can return this section as the initial onboarding acknowledgement.

| ACK field | Operator response |
|---|---|
| KoreNet onboarding reference | `KRN-RTGS-KYC-INITIAL-20260818-001` |
| Private RTGS legal/operator name | PENDING |
| Environment | TEST / PRODUCTION - select one |
| KoreNet client/participant ID | PENDING |
| Private RTGS endpoint | PENDING |
| Private RTGS source IPs/CIDRs | PENDING |
| Private RTGS server-cert fingerprint | PENDING |
| Private RTGS client-cert/CA fingerprint | PENDING |
| KoreNet public server-cert fingerprint accepted | YES / NO |
| KoreNet dedicated egress IP allowlisted | PENDING DEPLOYMENT |
| KoreNet outbound client-cert fingerprint accepted | PENDING ISSUANCE |
| `pacs.008` profile accepted | PENDING |
| `pacs.002` ACK profile accepted | PENDING |
| UETR/correlation profile accepted | PENDING |
| Test window | PENDING |
| Authorized operator name and role | PENDING |
| ACK timestamp UTC | PENDING |

## 9. Readiness Decision

**Verdict: NOT READY FOR PRODUCTION PEERING.**

The source code, Bicep, Kubernetes manifests, certificate failure paths, and Azure validation have been prepared. Production deployment and bilateral activation remain blocked until:

1. The private RTGS endpoint and peer/client ID are supplied.
2. Both parties exchange source IPs and certificate trust material.
3. A dedicated KoreNet Workload Identity and least-privilege Key Vault access are approved.
4. The four required Key Vault entries exist.
5. The dedicated egress infrastructure and connector image are deployed through the governed execution path.
6. Both inbound and outbound mTLS handshakes pass in the test environment.
7. KYC, AML, sanctions, legal, and operational due diligence are independently approved.
8. A signed final ACK records the dedicated IP and both client/server certificate fingerprints.

## 10. Evidence Sources and Limitations

| Material finding | Supporting source | Confidence | Limitation |
|---|---|---|---|
| Legal name and registration number | `config/accounts/beneficiaries/standard-bank-10277185279-bw-maiden.yaml` | High | Repository record; external registry evidence still required |
| KoreNet operating-entity relationship | `config/sovereign/korenation-charter.yaml` | High | Internal charter record |
| API route and request contract | `RTGSConnector.Module/Controllers/SarbRtgsController.cs` and `RTGSConnector.Module/Models/SettlementModels.cs` | High | New mTLS build is not deployed |
| Public server certificate | Live TLS handshake to `rtgs-connector.korenet.cloud:443` | High | Public server identity only; not client mTLS identity |
| Current shared source IPs | Live AKS effective outbound IP resources | High | Replaced by dedicated IP after deployment |
| Dedicated egress design | `infra/rtgs-private-egress.prod.bicepparam` and related Bicep modules | High | Azure validation passed; resources not created |
| KYC completion | Available approved records | High | Evidence is insufficient; all unsupported checks remain pending |

No unsupported conclusion has been filled from general knowledge. The final production pack must replace pending fields with independently validated evidence and record the reviewer, review date, and decision.