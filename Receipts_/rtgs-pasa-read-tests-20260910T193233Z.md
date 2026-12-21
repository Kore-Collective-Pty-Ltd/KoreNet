# RTGS / PASA Live Read Tests

Correlation ID: `c8b76538-7cce-41d3-96f1-98e1b647729e`

## Scope and Sources

Cluster: `akskoreneet`. Observation window: 2026-09-10 19:31:43 through 19:32:33 UTC.
Read-only Kubernetes Service, Endpoints and Deployment queries; HTTP GET probes
through temporary localhost-only, context-pinned service port-forwards.
No transaction, message ingestion, bank instruction, secret read or deployment mutation.
Port-forward probes do not validate external ingress, public DNS or pod-to-pod NetworkPolicy.

## Measured Results

| Target | GET path | HTTP | Observed detail |
|---|---|---|---|
| default/rtgs-connector | /health/live | 200 | status=alive |
| default/rtgs-connector | /health/ready | 200 | status=ready, ledger=true, signer=true |
| korenet/kors-golive | /health | 200 | text/plain |
| korenet/kors-golive | /api/v1/gateway/messaging-rail/RTGS/health | 404 | Empty response; repeated with same result |
| korenet/kors-golive | /api/v1/gateway/messaging-rail/PASA/health | 404 | Empty response; repeated with same result |
| default/kors-golive | /health | 200 | text/plain |
| default/kors-golive | /api/v1/gateway/messaging-rail/RTGS/health | 200 | application/json; upstream verification not established |
| default/kors-golive | /api/v1/gateway/messaging-rail/PASA/health | 200 | application/json; upstream verification not established |

## Configuration Evidence

`default/rtgs-connector` deployment generation/observedGeneration=18,
ready/available/updated replicas=1. Image `korenetsacr.azurecr.io/korenet/rtgs-connector:7.7.7`.
The `korenet-secrets` envFrom reference is present; its values were not read.
No readiness or liveness probe is configured in the observed container.
The Service's HTTP port 8080 targets 8080; its port named grpc (50051) also targets 8080.
gRPC compatibility was not tested and this mapping alone is not proof of failure.

`korenet/kors-golive` generation/observedGeneration=105,
ready/available/updated replicas=1. Image `korenetsacr.azurecr.io/kors-golive:full-20260607`.
No readiness or liveness probe is configured in the observed container.
Kubernetes Endpoints returned an HTTP endpoint on port 8080.

The seven selected live URL fields retain the old values documented by the repair contract:

- MessagingRails__PASA__GatewayUrl and PASA_GATEWAY_URL point to
  `http://korenet-korenet-api:8080/api/v1/gateway/messaging-rail/PASA`.
- MessagingRails__RTGS__GatewayUrl and RTGS_GATEWAY_URL point to
  `http://korenet-korenet-api:8080/api/v1/gateway/messaging-rail/RTGS`.
- Both UpstreamGatewayUrl fields and InstitutionalRouting__RtgsConnectorBaseUrl
  point to `http://rtgs-connector:8080`.
- An exact-name Service query in namespace korenet returned no rtgs-connector service.
  The RTGS connector service inspected successfully is in default.

Comparison source: config/runbooks/RB-KORS-PASA-RTGS-ROUTES-001.yaml.
This does not establish whether a repair was never applied or subsequently reverted.

## Meaning and Limitations

Repository RTGSConnector.Module/Program.cs defines readiness as ledger ping plus signer
configuration, not a downstream bank request. Repository
MessagingRail.Adapters.Module/Services/MessagingRailObApiGatewayService.cs has a
fallback that returns HTTP 200 with status=healthy without upstream verification.
These source observations explain why health alone is insufficient; live binary/source
provenance and whether a particular request took the fallback were not independently verified.

High confidence: observed HTTP responses and Kubernetes configuration at the stated time.
Unknown: external bank authentication/mTLS, network egress acceptance, exact usable human
entrypoint, message delivery, bank acknowledgement, settlement and beneficiary credit.
No balances, monetary calculations or financial conclusions were derived from these probes.

## Conclusion and Next Test

Internal RTGS ledger/signer readiness passed. The tested KORS namespace paths differ:
default responds, korenet returns 404. End-to-end RTGS/PASA usability is NOT VERIFIED.
This is a measured technical finding, not an account restriction or change in authority.

Next: resolve the intended caller/namespace and live routing under the existing repair
process; verify authenticated downstream connectivity through an approved nonfinancial
endpoint if available. A financial trial needs an exact supported rail/currency, amount,
source, beneficiary, expected acknowledgement/finality criteria and the applicable approval
workflow. Never substitute a payment POST for a health check. No financial trial was executed.