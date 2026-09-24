# sentinel-escalation-seed

Authoritative, version-controlled source for the `sentinel-escalation-files`
ConfigMap consumed by every workload that mounts Sentinel + KRPT escalation
configuration (ObservationGuardian, SentinelLiveMonitor, sentinel-sa,
sentinel-inbound-worker, Sentinel.Escalation host, and ~700 application
deployments that compose the shared Sentinel middleware).

## What went wrong (post-mortem)

On Jan 7 2026 a ConfigMap named `sentinel-escalation-config` was created
via manual `kubectl apply` in the `default` namespace with PREFIXED keys:

```
sentinel--sentinel.core.yaml
sentinel--documents.yaml
sentinel--escalation_policy.yaml
sentinel--sla_overrides.yaml
sentinel--templates.yaml
sentinel--dashboard.schema.json
krpt--triggers.yaml
```

Every consumer's Deployment/StatefulSet spec then carried an `items:` mapping
on its `sentinel-config` volume to remap each prefixed key to an unprefixed
path:

```yaml
volumes:
  - name: sentinel-config
    configMap:
      name: sentinel-escalation-config
      items:
        - key: sentinel--sentinel.core.yaml
          path: sentinel/sentinel.core.yaml      # <-- extra "sentinel/" prefix!
        - key: krpt--triggers.yaml
          path: krpt/triggers.yaml
```

Consumers then mounted the volume at `/config/sentinel`, meaning the actual
on-disk paths became:

```
/config/sentinel/sentinel/sentinel.core.yaml   (double-nested, WRONG)
/config/sentinel/krpt/triggers.yaml            (actually intended for /config/krpt)
```

The shared `SentinelConfigLoader` in `CommonFabric` reads from
`/config/sentinel/sentinel.core.yaml` (single-level) and fails-closed when
the file is missing, which crashed roughly 702 pods every time a new
ReplicaSet rolled.

## The fix (PR #4518)

All ~702 consumers were repointed at a different ConfigMap named
`sentinel-escalation-files` with BARE keys (`sentinel.core.yaml`, etc.) and
with the `items:` mapping removed. The volume then produces:

```
/config/sentinel/sentinel.core.yaml   (single-level, CORRECT)
```

This chart is the version-controlled source-of-truth for that working
ConfigMap. Render + apply it during cluster bootstrap to prevent any
autoheal / Argo / manual apply from regressing to the broken pattern.

## Usage

```bash
helm upgrade --install sentinel-escalation-seed \
  Infrastructure/helm/sentinel-escalation-seed \
  --namespace kube-system \
  --values Infrastructure/helm/sentinel-escalation-seed/values.yaml
```

The chart installs the same ConfigMap into every namespace listed under
`.Values.namespaces` (default: `default`, `korenet`, `korenetprod`).

## Upstream seeder

An older Terraform module at
[`Infrastructure/terraform/modules/korenet-treasury/main.tf:194`](../../terraform/modules/korenet-treasury/main.tf)
still defines a `kubernetes_config_map.sentinel_escalation_config` resource
that hardcodes inline JSON for escalation tiers, regulators, etc. That
resource is the upstream seeder of the BROKEN ConfigMap name; if Terraform
is ever re-applied it will re-create `sentinel-escalation-config` with
whatever keys its hardcoded JSON uses and will conflict with (or shadow) the
working `sentinel-escalation-files` ConfigMap.

**Required follow-up:** the Terraform resource should be replaced with a
`null_resource` + `local-exec` that installs this Helm chart (or be removed
outright and the chart applied via CI). See
`Infrastructure/terraform/modules/korenet-treasury/main.tf` for the resource
body.

## Forbidden patterns (DO NOT REINTRODUCE)

1. A ConfigMap named `sentinel-escalation-config` with `sentinel--*` /
   `krpt--*` prefixed keys.
2. Any `volumes[].configMap.items` mapping that remaps Sentinel/KRPT keys
   to prefixed paths.
3. Hardcoded inline JSON for escalation tiers / regulators / SLA overrides
   in Terraform, autoheal scripts, or umbrella chart values. The source of
   truth is the YAML under `files/`, which mirrors `config/sentinel/` and
   `config/krpt/` in the repo root.
