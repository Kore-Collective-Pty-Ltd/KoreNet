
# KoreNet Autonomous Shadow Monitor

This package is a read-only health monitor. It observes configured HTTP endpoints,
writes JSONL audit evidence, and routes unhealthy-target events to EventBus and
Teams webhook adapters. It cannot execute payments, settlements, Kubernetes
changes, or remediation commands.

## Local launch

Windows:

```powershell
.\launch.bat
```

Linux/macOS:

```bash
chmod +x launch.sh
./launch.sh
```

The launcher runs the unit suite before starting the service. Health is available
at `http://127.0.0.1:8090/health`; readiness is at `/readyz`.

## Configuration

Set `KORENET_MONITOR_TARGETS_JSON` to a JSON array of objects containing `name`,
`url`, and optional `expectedStatus`. Query strings are removed from audit output.
Set `KORENET_EVENTBUS_WEBHOOK_URL` and `KORENET_TEAMS_WEBHOOK_URL` through the
governed secret provider. Failed or unconfigured deliveries are preserved in
`data/outbox.jsonl`; monitoring decisions are written to `data/audit.jsonl`.

`KORENET_SHADOW_MODE` must remain `true`. Startup fails closed when live mode or
invalid configuration is requested.

## Container validation

```bash
docker build -f korenet/docker/Dockerfile -t korenet-autonomous-shadow-monitor:1.0.0 korenet
docker run --rm -p 8090:8090 korenet-autonomous-shadow-monitor:1.0.0
```

## Kubernetes deployment

The manifest is intentionally not applied by the launcher. Building, publishing,
or applying it changes infrastructure state and must use the KoreNet runbook gate:

```text
CONFIRM RUNBOOK EXECUTION: <runbookId>
```

The deployment runs as UID 10001, drops all capabilities, uses a read-only root
filesystem, disables service-account token mounting, and defines resource limits.
Audit and outbox evidence use the `korenet-autonomous-shadow-monitor-data` PVC so
pod replacement does not erase records. Governed webhook values are read from the
optional `korenet-autonomous-shadow-monitor-webhooks` Secret keys `eventbus-url`
and `teams-url`; when absent, events remain durably queued in the outbox.
