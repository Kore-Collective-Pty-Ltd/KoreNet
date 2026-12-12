# Sentinel OmniView Console

Sentinel OmniView Console is a Blazor Server dashboard for the OmniView visibility layer, providing operators with real-time visibility into transaction states, gap detection, and KRPT repair capabilities.

## Overview

The console provides the following features:

- **Dashboard**: Overview of visibility records, gaps, and system health
- **Visibility Records**: Browse and search transaction visibility records
- **Gap Detection**: View pending and error states requiring attention
- **KRPT Repair**: Trigger visibility repair operations via KRPT v2
- **Repair Plan**: View and execute repair actions with severity levels
- **SSI Mapping**: Settlement instruction lookup and KoreID translation

## Architecture

The console is a Blazor Server application that communicates with the OmniView API backend via HTTP REST calls.

```
[Browser] <--SignalR--> [Sentinel Console] <--HTTP--> [OmniView API]
```

## Pages

| Page | Route | Description |
|------|-------|-------------|
| Dashboard | `/` | System overview with metrics |
| Visibility | `/visibility` | Browse visibility records |
| Gaps | `/gaps` | View pending/error records |
| Repair Plan | `/repair-plan` | View repair actions |
| SSI Mapping | `/ssi` | Settlement instruction lookup |
| KRPT Stream | `/krpt-stream` | Real-time KRPT event stream |
| Omega Unified Topology | `/topology` | Genesis Block 07, derived SUPER01/02/03 lanes, Node Desk, KUTG, connector and audit evidence |
| SuperNode Command Center | `/supernodes` | Registry inventory, federation groups, certification and blocker summary |
| SuperNode detail | `/supernodes/{id}` | Identity, capabilities, evidence, blockers and Part XXI cells for one node |
| Certification Matrix | `/supernodes/certification` | Part XXI nodes × dimensions grid and per-dimension coverage |
| Approvals | `/supernodes/approvals` | Read-only approval queue: governance/production evidence still owed per node |
| Blockers | `/supernodes/blockers` | Open blockers grouped by owner with the exact evidence required |

## SuperNode Command Center (OMEGA777 Workstream K)

The `/supernodes` pages are read-only views over the canonical registry
(`config/supernodes/supernode-registry.v1.yaml`) as scored by the Part XXI
certification generator (`Scripts/build_supernode_certification_matrix.py`).
`Scripts/build_supernode_command_center.py` derives
`src/Sentinel.OmniView.Console/Data/supernode-command-center.v1.json` from them;
CI generates it before the image build, so it is not committed.

```bash
python Scripts/build_supernode_command_center.py   # from the repo root, before dotnet run
```

- Fail-closed: a missing, malformed, wrong-schema or non-read-only snapshot
  renders an "unavailable" banner and `GET /api/supernodes/command-center`
  returns 503. Nothing is substituted.
- No mutating controls. Approvals are recorded only as `GOVERNANCE_APPROVAL` /
  `PRODUCTION_ACCEPTANCE` evidence in a reviewed registry PR.
- `GET /api/supernodes/command-center` and `GET /api/supernodes/nodes/{id}`
  return the same snapshot and echo or mint `X-Correlation-Id`.
- `GET /api/supernodes/topology` returns only the additive
  `korenet.omega-topology/v1` section, or 503 when that evidence is absent.
- `SuperNodes:SnapshotPath` overrides the snapshot location.

## Omega Unified Topology

The `/topology` page extends the same read-only snapshot. It is an evidence
map, not a live financial-state claim:

- Genesis Block 07 authority comes from `config/settlement/settlement-authority.v1.yaml`
  and remains `DECLARATION_ONLY` in the snapshot.
- SUPER01/SUPER02/SUPER03 are labelled as derived presentation lanes. They are
  computed from registry categories; the snapshot does not invent three hidden
  registered control planes.
- Node Desk rows come from `config/runbooks/RB-RTN-GLOBAL-DESKS-001.yaml` and
  are marked `RUNBOOK_DECLARED_NOT_RUNTIME_PROBED`.
- KUTG identity aliases and state lists are extracted from the canonical source
  files under `src/KoreNet.Ksscp` and `src/Settlement.StateMachine`.
- Settlement connectors are declarative examples/configurations only. Quant is
  feature-flagged disabled by `config/settlement/connectors/quant-adapter.v1.yaml`
  and the fail-closed shell in `KoreNet.TransactionGate/Connectors/QuantConnectorAdapter.cs`.
- The page never displays balances and never marks a transaction settled. Live
  KRPT events remain on the existing KRPT pages.

## Local Development

### Prerequisites

- .NET 10 SDK
- OmniView API running locally or accessible endpoint
- Docker (optional, for containerized development)

### Running Locally

1. **Start OmniView API first** (see OmniView README)

2. **Configure the OmniView base URL**:

   Edit `appsettings.Development.json`:
   ```json
   {
     "OmniView": {
       "BaseUrl": "http://localhost:5000"
     }
   }
   ```

3. **Run the console**:
   ```bash
   cd services/sentinel-omniview/src/Sentinel.OmniView.Console
   dotnet restore
   dotnet run
   ```

4. **Access the console** at `http://localhost:5001` (or configured port)

### Building the Docker Image

```bash
# from the repository root; the Dockerfile requires repo-root build context
python Scripts/build_supernode_command_center.py --source-revision local
docker build -f services/sentinel-omniview/Dockerfile -t sentinel-omniview:local .
docker run -p 8080:8080 -e OmniView__BaseUrl=http://host.docker.internal:5000 sentinel-omniview:local
```

## CI/CD

The service uses GitHub Actions for build validation and immutable image publication.
Production rollout is intentionally separate from image build.

### Workflow: `.github/workflows/sentinel-omniview-console-ci.yml`

**Triggers:**
- Push to `main` branch (with changes in `services/sentinel-omniview/**`)
- Push to `devin/**` branches
- Manual workflow dispatch

**Pipeline steps:**
1. Checkout repository
2. Setup Python 3.13 and validate/generate the command-center snapshot
3. Setup .NET 10
4. Restore and build solution
5. Run tests
6. Validate the container build on pull requests
7. On non-pull-request runs, login to Azure Container Registry, build and push
   `korenetsacr.azurecr.io/sentinel-omniview:<git-sha>`
8. Upload an immutable build receipt with `deploymentPerformed:false`

This workflow does **not** deploy to AKS. The older estate-wide CI workflow
contains live `kubectl set image` logic, but its push trigger is deliberately
disabled because automatic production deployment is an owner deployment-policy
decision. A green image build is therefore not rollout evidence.

### Container Registry

Images are pushed to: `korenetsacr.azurecr.io/sentinel-omniview:<git-sha>`

## Configuration

### Environment Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `ASPNETCORE_ENVIRONMENT` | Runtime environment | `Production` |
| `ASPNETCORE_URLS` | Listening URLs | `http://+:8080` |
| `OmniView__BaseUrl` | OmniView API base URL | `https://omniview.korenet.cloud` |
| `SENTINEL_KRPT_INGEST_KEY` | API key for KRPT ingestion authentication | (optional) |
| `APPLICATIONINSIGHTS_CONNECTION_STRING` | App Insights connection | (optional) |

## KRPT Ingestion API

Sentinel exposes HTTP endpoints for receiving KRPT events from OmniView or other KRPT producers.

### Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/krpt/ingest` | Ingest a KRPT event |
| GET | `/api/krpt/recent?take=N` | Get recent KRPT events (default N=100) |
| GET | `/api/krpt/count` | Get total count of stored events |

### POST /api/krpt/ingest

Accepts a JSON body with the following fields:

```json
{
  "name": "krpt.visibility.repair.v2",
  "severity": "info",
  "raisedAtUtc": "2024-01-15T10:30:00Z",
  "sourceSystem": "OmniView",
  "payloadJson": "{\"gaps\": [], \"repairPlan\": []}"
}
```

Returns `202 Accepted` on success with the event ID and ingestion timestamp.

### Authentication

If `SENTINEL_KRPT_INGEST_KEY` is configured, the POST endpoint requires the `X-KRPT-INGEST-KEY` header:

```bash
curl -X POST https://sentinel-omniview.korenet.cloud/api/krpt/ingest \
  -H "Content-Type: application/json" \
  -H "X-KRPT-INGEST-KEY: your-shared-api-key" \
  -d '{"name": "krpt.visibility.repair.v2", "severity": "info"}'
```

If `SENTINEL_KRPT_INGEST_KEY` is not set, the endpoint is open (suitable for internal network only).

### KRPT Stream Page

The `/krpt-stream` page displays recent KRPT events in a table with:

- Time (UTC), Name, Severity, and Source columns
- Severity-based row coloring (critical=red, warn=amber, info=blue)
- Expandable payload JSON for each event
- Refresh button to reload the event list

### Storage

Events are stored in-memory with a maximum of 1000 events. Oldest events are automatically evicted when the limit is reached. For production multi-instance deployments, consider implementing a database-backed `IKrptEventStore`.

### appsettings.json

```json
{
  "OmniView": {
    "BaseUrl": "https://omniview.korenet.cloud"
  },
  "Logging": {
    "LogLevel": {
      "Default": "Information",
      "Microsoft.AspNetCore": "Warning"
    }
  }
}
```

## Kubernetes Deployment

### Production posture

The public ingress `sentinel-omniview.korenet.cloud` routes to the
`sentinel-omniview` Service in the `korenet` namespace. The live deployment uses
the `app.kubernetes.io/name=sentinel-omniview` label family and exposes health
at `/health`, `/health/live`, and `/health/ready`.

`services/sentinel-omniview/k8s.yaml` is a legacy example manifest, not proof
of the live desired state: it targets the `default` namespace and a different
label/port shape. Do not use it as a rollback source without comparing the live
deployment first.

### Governed rollout and rollback record

Rollout must use an owner-approved deployment path and immutable image digest.
A safe evidence sequence is:

1. Build and test through `.github/workflows/sentinel-omniview-console-ci.yml`.
2. Record the exact image digest and source SHA from the workflow receipt.
3. Capture rollback evidence before changing anything:
   ```bash
   kubectl -n korenet get deployment sentinel-omniview -o yaml > sentinel-omniview-pre-rollout.yaml
   kubectl -n korenet get deployment sentinel-omniview -o jsonpath='{.spec.template.spec.containers[*].image}'
   ```
4. Apply the digest through the approved runbook/Helm path for the release.
5. Verify rollout and evidence endpoints:
   ```bash
   kubectl -n korenet rollout status deployment/sentinel-omniview --timeout=180s
   kubectl -n korenet get pods -l app.kubernetes.io/name=sentinel-omniview -o wide
   curl -fsS https://sentinel-omniview.korenet.cloud/health/ready
   curl -fsS -H 'Accept: application/json' https://sentinel-omniview.korenet.cloud/api/supernodes/topology
   ```
   HTTP 200 alone is not sufficient for UI routes because the Blazor host returns
   its shell for unknown paths; verification must inspect the JSON API or the
   rendered content.
6. If the health gate fails, roll back with the approved path. Kubernetes also
   retains rollout history for the deployment:
   ```bash
   kubectl -n korenet rollout undo deployment/sentinel-omniview
   kubectl -n korenet rollout status deployment/sentinel-omniview --timeout=180s
   ```
   Use the captured pre-rollout manifest when the rollback must restore more
   than the image. Do not roll back into a configuration whose secrets or RBAC
   are no longer valid.

### Ingress

The service is exposed at: `https://sentinel-omniview.korenet.cloud`

TLS is configured using the `korenetcloud` secret from Azure Key Vault.

## Connecting to OmniView API

The console connects to OmniView API using the `OmniViewClient` service. The base URL is configured via:

1. **Environment variable**: `OmniView__BaseUrl`
2. **Configuration file**: `appsettings.json` -> `OmniView:BaseUrl`

### API Calls Made by Console

| Console Feature | API Endpoint |
|-----------------|--------------|
| Dashboard metrics | `GET /api/visibility?take=100` |
| Visibility records | `GET /api/visibility?take=N` |
| Gap detection | `GET /api/visibility?take=100` (filtered) |
| Repair plan | `GET /api/visibility/repair-plan` |
| KRPT repair trigger | `POST /api/krpt/visibility-repair` |
| SSI list | `GET /api/ssi` |
| KoreID lookup | `GET /api/ssi/from-koreid?koreId=X` |

## Related Services

- **OmniView API**: Backend API at `https://omniview.korenet.cloud`
- **KorePulse**: Real-time monitoring service
- **Sentinel CLI**: Command-line interface for Sentinel operations

## Troubleshooting

### Common Issues

1. **Console shows "Unable to connect to OmniView"**:
   - Verify OmniView API is running
   - Check `OmniView__BaseUrl` is correctly configured
   - Ensure network connectivity between console and API

2. **Pages load but show no data**:
   - Check browser developer console for errors
   - Verify OmniView API health: `curl https://omniview.korenet.cloud/health`

3. **SignalR connection issues**:
   - Ensure WebSocket support is enabled on ingress
   - Check for proxy/firewall blocking WebSocket connections

### Logs

In Kubernetes, view logs with:
```bash
kubectl logs -l app.kubernetes.io/name=sentinel-omniview -n korenet
```

### Health Checks

The console exposes health at `/health`, `/health/live`, and `/health/ready`. A successful page load is not sufficient health evidence because unknown routes can still return the Blazor shell.
