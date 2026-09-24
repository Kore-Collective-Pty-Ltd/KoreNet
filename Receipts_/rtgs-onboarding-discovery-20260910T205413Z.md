# RTGS Onboarding Discovery

## Scope and Sources

Read-only continuation on 2026-09-10. Sources: live ingress inventory from
`akskoreneet`; HTTPS GET probes completed at 20:54:13 UTC with TLS validation
enabled; repository files listed below. No credentials read, no payment submitted,
no infrastructure or account state changed.

## Verified Findings

| Finding | Evidence | Qualification |
|---|---|---|
| Existing bilateral onboarding pack located | docs/partners/private-rtgs/KORENET_PRIVATE_RTGS_INITIAL_SETUP_KYC_20260818.md, sections 4, 7 and 8 | Historical August 18 document; not current bank approval or a completed ACK |
| Public RTGS ingress maps to default/rtgs-connector:8080 | Live default/rtgs-connector ingress, host rtgs-connector.korenet.cloud | Ingress declaration, not bank delivery evidence |
| Public KORS host has duplicate declarations | Live default/kors-golive and korenet/kors-golive ingresses both declare kors-golive.korenet.cloud on nginx | Winning ingress configuration not determined |
| Public RTGS readiness GET returned 401 | https://rtgs-connector.korenet.cloud/health/ready | Protected; no authenticated test performed |
| Public RTGS and PASA gateway health GETs returned 401 | https://kors-golive.korenet.cloud/api/v1/gateway/messaging-rail/RTGS/health and /PASA/health | Protected; does not identify the winning backend or prove failure of bank connectivity |
| Certificate-provider class exists but is not registered or attached in current startup code | RTGSConnector.Module/Services/RtgsClientCertificateProvider.cs and RTGSConnector.Module/Program.cs | Source observation only; deployed binary provenance not verified |
| Current client configuration differs from private-egress contract | SarbRtgsClient reads SARB_RTGS_ENDPOINT/CLIENT_ID; PasaSettlementClient reads PASA_SUBMIT_ENDPOINT, PASA_NODEDESK_ENDPOINT and PASA_CLIENT_ID | No mapping from RTGS-PRIVATE-ENDPOINT/CLIENT-ID established in examined module |
| Private-egress renderer and manifest differ | Scripts/rb_rtgs_private_egress_001.py render_manifest requires ${KEY_VAULT_NAME} and ${AZURE_TENANT_ID}; RTGSConnector.Module/k8s.yaml lacks both | Current source render would refuse; does not establish live handler version |

Confidence: high for the observed responses, ingress fields and scoped source content.
No balances or monetary calculations are involved. Independent source checks compare
the renderer's required tokens with the manifest and the certificate-provider references
with the startup registration, rather than relying on the old onboarding document.

## Information Owners

- KoreNet platform engineering: resolve duplicate ingress ownership; align the intended
  KORS namespace/routes; reconcile manifest/renderer and HTTP-client certificate wiring;
  establish immutable deployed-image provenance. These are internal issues, not requests
  for the bank to resend its information.
- KoreNet identity/security and connectivity owner: locate the authenticated access
  method, approved credential references, certificate issuance record and completed
  bilateral ACK. Secret names in an old document do not prove current presence or absence.
- Actual private RTGS operator, through the existing relationship owner: if not already
  recorded internally, supply the production endpoint, participant/client ID, peer IPs,
  trust chain, certificate acceptance, message profile, acknowledgement rules and support
  contact. Section 8 of the existing pack is the intake template, not a completed response.
- Treasury and the receiving bank: define the exact trial source, beneficiary, rail,
  currency, amount and success criteria through their established transaction process.

The named private operator and a completed ACK were not identified in the inspected
private-rtgs directory, which contains the initial Markdown/PDF pair. This is a scoped
search result, not a claim that no such records exist elsewhere. Do not assume the private
RTGS operator is SARB or Matilda from a class name or this conversation.

## Next Actions and Limits

Internal routing and source/package defects can be investigated without a bank payment.
An authenticated nonfinancial endpoint or documented bank connectivity test should be
used next when its contract and access method are established. Do not probe fallback
URLs as though they were independently confirmed bank endpoints.

No source-account restrictions or governance changes are introduced by this report.
Historical KYC/checklist wording is not adopted as new policy. Missing evidence means
unverified, not prohibited. Public 401 responses mean authentication required, not disabled.
Live bank acceptance and settlement remain untested.