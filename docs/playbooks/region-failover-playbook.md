# Region Failover Playbook

## Azure Region Loss / Planned Failover

### Overview

Response to Azure region unavailability or a planned failover exercise. KoreNet services
fail over in dependency order; financial-write surfaces fail closed, not flaky.

### Activation Criteria

- Azure region health event affecting KoreNet services
- Planned failover drill declared by ops
- `service-health`/`deployment-health` critical failures attributable to region

### Failover Order

1. Confirm region scope — partial service loss is not a region failover
2. DNS/traffic-manager cutover for read surfaces first
3. Messaging: Service Bus/queues — drain or geo-replica promotion per configuration
4. Data: promote replicas; verify consistency boundary before write enable
5. Compute: bring workloads up in target region; verify readiness before traffic
6. Verify: `service-health` + `deployment-health` green on new region before declaring done

### Hard Rules

- Split-brain is the catastrophic mode: write surfaces run in exactly one region at a time
- Failover does not authorize skipping gates — state changes still need confirmation + PNR
- A drill is logged as a drill; it must never produce real financial effects

### Recovery

Failback is a planned operation, not an auto-revert. Data convergence is verified before
traffic returns.
