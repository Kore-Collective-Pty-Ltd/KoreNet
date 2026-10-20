const DNS_LABEL = /^[a-z0-9](?:[-a-z0-9]{0,61}[a-z0-9])?$/;
const EXECUTOR_IMAGE = /^korenetsacr\.azurecr\.io\/mcp\/runbook-executor@sha256:[a-f0-9]{64}$/;
const PREVIOUS_EXECUTOR_IMAGE = /^korenetsacr\.azurecr\.io\/(?:mcp\/runbook-executor|mcp-runbook-executor)@sha256:[a-f0-9]{64}$/;

export type SelfRolloutJobInput = {
  correlationId: string;
  namespace: string;
  deployment: string;
  container: string;
  previousImage: string;
  previousRestartMarker: string;
  targetImage: string;
};

const ROLLOUT_SCRIPT = `
set -eu
sleep "$HANDOFF_DELAY_SECONDS"
LOCK_HOLDER="self-rollout:$CORRELATION_ID"
LEASE_ACQUIRED=""

rfc3339_now() { date -u +%Y-%m-%dT%H:%M:%S.000000Z; }

rt_epoch() {
  t="$(printf '%s' "$1" | sed 's/T/ /; s/\\.[0-9]*//; s/Z$//; s/+00:00$//')"
  date -u -d "$t" +%s 2>/dev/null || printf '0'
}

create_lease() {
  now="$(rfc3339_now)"
  kubectl -n "$TARGET_NAMESPACE" create -f - >/dev/null <<EOF || return 1
apiVersion: coordination.k8s.io/v1
kind: Lease
metadata:
  name: $DEPLOY_LOCK
  namespace: $TARGET_NAMESPACE
spec:
  holderIdentity: "$LOCK_HOLDER"
  acquireTime: "$now"
  renewTime: "$now"
  leaseDurationSeconds: $LOCK_DURATION_SECONDS
EOF
  return 0
}

claim_lease() {
  kubectl -n "$TARGET_NAMESPACE" patch lease "$DEPLOY_LOCK" --type=merge \
    -p "$(printf '{"spec":{"holderIdentity":"%s","renewTime":"%s","leaseDurationSeconds":%s}}' "$LOCK_HOLDER" "$(rfc3339_now)" "$LOCK_DURATION_SECONDS")" >/dev/null 2>&1 || return 1
  live="$(kubectl -n "$TARGET_NAMESPACE" get lease "$DEPLOY_LOCK" -o 'jsonpath={.spec.holderIdentity}' 2>/dev/null || true)"
  [ "$live" = "$LOCK_HOLDER" ]
}

wait_for_lease_visibility() {
  j=0
  while [ "$j" -lt 40 ]; do
    j=$((j + 1))
    live="$(kubectl -n "$TARGET_NAMESPACE" get lease "$DEPLOY_LOCK" -o 'jsonpath={.spec.holderIdentity}' 2>/dev/null || true)"
    if [ "$live" = "$LOCK_HOLDER" ]; then return 0; fi
    sleep 0.25
  done
  return 1
}

acquire_lease() {
  i=0
  while [ "$i" -lt 12 ]; do
    i=$((i + 1))
    if ! kubectl -n "$TARGET_NAMESPACE" get lease "$DEPLOY_LOCK" -o name >/dev/null 2>&1; then
      if create_lease && wait_for_lease_visibility; then return 0; fi
      continue
    fi
    holder="$(kubectl -n "$TARGET_NAMESPACE" get lease "$DEPLOY_LOCK" -o 'jsonpath={.spec.holderIdentity}' 2>/dev/null || true)"
    if [ "$holder" = "$LOCK_HOLDER" ] && wait_for_lease_visibility; then return 0; fi
    if [ -z "$holder" ]; then
      if claim_lease && wait_for_lease_visibility; then return 0; fi
      continue
    fi
    renew="$(kubectl -n "$TARGET_NAMESPACE" get lease "$DEPLOY_LOCK" -o 'jsonpath={.spec.renewTime}' 2>/dev/null || true)"
    if [ -z "$renew" ]; then renew="$(kubectl -n "$TARGET_NAMESPACE" get lease "$DEPLOY_LOCK" -o 'jsonpath={.spec.acquireTime}' 2>/dev/null || true)"; fi
    dur="$(kubectl -n "$TARGET_NAMESPACE" get lease "$DEPLOY_LOCK" -o 'jsonpath={.spec.leaseDurationSeconds}' 2>/dev/null || true)"
    if [ -z "$dur" ]; then dur=15; fi
    exp="$(rt_epoch "$renew")"
    if [ "$exp" -gt 0 ] && [ $((exp + dur)) -lt "$(date -u +%s)" ]; then
      printf 'deploy lock held by %s but expired; claiming\n' "$holder"
      if claim_lease && wait_for_lease_visibility; then return 0; fi
      continue
    fi
    printf 'deploy lock held by %s; waiting\n' "$holder"
    sleep 5
  done
  return 1
}

release_lease() {
  [ -n "$LEASE_ACQUIRED" ] || return 0
  holder="$(kubectl -n "$TARGET_NAMESPACE" get lease "$DEPLOY_LOCK" -o 'jsonpath={.spec.holderIdentity}' 2>/dev/null || true)"
  if [ "$holder" = "$LOCK_HOLDER" ]; then
    kubectl -n "$TARGET_NAMESPACE" delete lease "$DEPLOY_LOCK" >/dev/null 2>&1 || true
  fi
}
trap release_lease EXIT

restore_restart_marker() {
  if [ -n "$PREVIOUS_RESTART_MARKER" ]; then
    kubectl -n "$TARGET_NAMESPACE" patch "deployment/$TARGET_DEPLOYMENT" --type=merge -p "$(printf '{"spec":{"template":{"metadata":{"annotations":{"korenet.cloud/self-rollout-id":"%s"}}}}}' "$PREVIOUS_RESTART_MARKER")"
  else
    kubectl -n "$TARGET_NAMESPACE" patch "deployment/$TARGET_DEPLOYMENT" --type=json -p='[{"op":"remove","path":"/spec/template/metadata/annotations/korenet.cloud~1self-rollout-id"}]' || true
  fi
}
apply_image() {
  kubectl -n "$TARGET_NAMESPACE" patch "deployment/$TARGET_DEPLOYMENT" --type=strategic -p "$(printf '{"metadata":{"annotations":{"deploy.korenet/lock-holder":"%s"}},"spec":{"template":{"spec":{"containers":[{"name":"%s","image":"%s"}]}}}}' "$LOCK_HOLDER" "$TARGET_CONTAINER" "$1")"
}
rollback() {
  apply_image "$PREVIOUS_IMAGE"
  restore_restart_marker
  kubectl -n "$TARGET_NAMESPACE" rollout status "deployment/$TARGET_DEPLOYMENT" --timeout=900s
}
rollout_failed() {
  rollback
  exit 1
}
acquire_lease || { echo "deploy lock not acquired: $DEPLOY_LOCK held by another writer or create/claim failed"; exit 1; }
LEASE_ACQUIRED=1
apply_image "$TARGET_IMAGE" || rollout_failed
kubectl -n "$TARGET_NAMESPACE" patch "deployment/$TARGET_DEPLOYMENT" --type=merge -p "$(printf '{"spec":{"template":{"metadata":{"annotations":{"korenet.cloud/self-rollout-id":"%s"}}}}}' "$CORRELATION_ID")" || rollout_failed
kubectl -n "$TARGET_NAMESPACE" rollout status "deployment/$TARGET_DEPLOYMENT" --timeout=900s || rollout_failed
ACTUAL_IMAGE="$(kubectl -n "$TARGET_NAMESPACE" get deployment "$TARGET_DEPLOYMENT" -o "jsonpath={.spec.template.spec.containers[?(@.name=='$TARGET_CONTAINER')].image}")"
test "$ACTUAL_IMAGE" = "$TARGET_IMAGE" || rollout_failed
ACTUAL_RESTART_MARKER="$(kubectl -n "$TARGET_NAMESPACE" get deployment "$TARGET_DEPLOYMENT" -o "jsonpath={.spec.template.metadata.annotations.korenet\\.cloud/self-rollout-id}")"
test "$ACTUAL_RESTART_MARKER" = "$CORRELATION_ID" || rollout_failed
printf 'rollout verified: %s\n' "$ACTUAL_IMAGE"
`.trim();

function assertDnsLabel(value: string, field: string): void {
  if (!DNS_LABEL.test(value)) throw new Error(`${field} must be a Kubernetes DNS label`);
}

export function buildSelfRolloutJob(input: SelfRolloutJobInput): Record<string, unknown> {
  assertDnsLabel(input.namespace, 'namespace');
  assertDnsLabel(input.deployment, 'deployment');
  assertDnsLabel(input.container, 'container');
  if (!PREVIOUS_EXECUTOR_IMAGE.test(input.previousImage)) {
    throw new Error('previousImage must be an immutable runbook-executor digest');
  }
  if (!EXECUTOR_IMAGE.test(input.targetImage)) {
    throw new Error('targetImage must be an immutable runbook-executor digest');
  }
  if (input.previousRestartMarker && !/^[a-f0-9-]{36}$/i.test(input.previousRestartMarker)) {
    throw new Error('previousRestartMarker must be empty or a UUID');
  }
  if (!/^[a-f0-9-]{36}$/i.test(input.correlationId)) {
    throw new Error('correlationId must be a UUID');
  }

  const jobName = `executor-rollout-${input.correlationId.slice(0, 12).toLowerCase()}`;
  return {
    apiVersion: 'batch/v1',
    kind: 'Job',
    metadata: {
      name: jobName,
      namespace: input.namespace,
      labels: {
        'app.kubernetes.io/name': 'mcp-runbook-executor-rollout',
        'app.kubernetes.io/part-of': 'korenet-mcp',
      },
      annotations: {
        'korenet.cloud/correlation-id': input.correlationId,
      },
    },
    spec: {
      backoffLimit: 0,
      activeDeadlineSeconds: 2000,
      ttlSecondsAfterFinished: 86400,
      template: {
        metadata: {
          labels: {
            'app.kubernetes.io/name': 'mcp-runbook-executor-rollout',
            'azure.workload.identity/use': 'true',
          },
        },
        spec: {
          restartPolicy: 'Never',
          serviceAccountName: 'mcp-runbook-executor-sa',
          automountServiceAccountToken: true,
          affinity: {
            podAffinity: {
              requiredDuringSchedulingIgnoredDuringExecution: [{
                labelSelector: {
                  matchExpressions: [{
                    key: 'app',
                    operator: 'In',
                    values: [input.deployment],
                  }],
                },
                topologyKey: 'kubernetes.io/hostname',
              }],
            },
          },
          securityContext: {
            runAsNonRoot: true,
            runAsUser: 1000,
            runAsGroup: 1000,
            fsGroup: 1000,
            seccompProfile: { type: 'RuntimeDefault' },
          },
          containers: [{
            name: 'rollout',
            image: input.previousImage,
            imagePullPolicy: 'IfNotPresent',
            command: ['/bin/sh', '-ec', ROLLOUT_SCRIPT],
            env: [
              { name: 'TARGET_NAMESPACE', value: input.namespace },
              { name: 'TARGET_DEPLOYMENT', value: input.deployment },
              { name: 'TARGET_CONTAINER', value: input.container },
              { name: 'PREVIOUS_IMAGE', value: input.previousImage },
              { name: 'PREVIOUS_RESTART_MARKER', value: input.previousRestartMarker },
              { name: 'TARGET_IMAGE', value: input.targetImage },
              { name: 'CORRELATION_ID', value: input.correlationId },
              { name: 'DEPLOY_LOCK', value: 'runbook-executor-deploy-lock' },
              { name: 'LOCK_DURATION_SECONDS', value: '1900' },
              { name: 'HANDOFF_DELAY_SECONDS', value: '20' },
            ],
            securityContext: {
              allowPrivilegeEscalation: false,
              readOnlyRootFilesystem: true,
              capabilities: { drop: ['ALL'] },
            },
            resources: {
              requests: { cpu: '25m', memory: '32Mi' },
              limits: { cpu: '100m', memory: '128Mi' },
            },
            volumeMounts: [{ name: 'tmp', mountPath: '/tmp' }],
          }],
          volumes: [{ name: 'tmp', emptyDir: {} }],
        },
      },
    },
  };
}

export function selfRolloutJobName(job: Record<string, unknown>): string {
  const metadata = job['metadata'] as Record<string, unknown> | undefined;
  const name = metadata?.['name'];
  if (typeof name !== 'string') throw new Error('Self-rollout Job has no name');
  return name;
}

export function selfRolloutHandoff(job: Record<string, unknown>, createdJson: string) {
  const expected = job as { metadata: { name: string; namespace: string; annotations: Record<string, string> };
    spec: { template: { spec: { containers: Array<{ name: string; image: string; env: Array<{ name: string; value: string }> }> } } } };
  const created: unknown = JSON.parse(createdJson);
  if (!created || typeof created !== 'object') throw new Error('Created rollout Job identity is unavailable');
  const observed = created as { apiVersion?: string; kind?: string;
    metadata?: { name?: string; namespace?: string; uid?: string; annotations?: Record<string, string> };
    spec?: { template?: { spec?: { containers?: Array<{ name?: string; image?: string;
      env?: Array<{ name?: string; value?: string }> }> } } } };
  const metadata = observed.metadata;
  const correlationId = expected.metadata.annotations['korenet.cloud/correlation-id'];
  if (observed.apiVersion !== 'batch/v1' || observed.kind !== 'Job'
    || metadata?.name !== expected.metadata.name || metadata.namespace !== expected.metadata.namespace
    || !metadata.uid || !/^[a-f0-9]{8}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{4}-[a-f0-9]{12}$/i.test(metadata.uid)
    || metadata.annotations?.['korenet.cloud/correlation-id'] !== correlationId)
    throw new Error('Created rollout Job identity does not match the approved handoff');
  const expectedContainer = expected.spec.template.spec.containers[0];
  const observedContainer = observed.spec?.template?.spec?.containers?.find(container => container.name === expectedContainer.name);
  if (observedContainer?.image !== expectedContainer.image || !expectedContainer.env.every(entry =>
    observedContainer.env?.some(value => value.name === entry.name && value.value === entry.value)))
    throw new Error('Created rollout Job scope differs from the approved handoff');
  const env = new Map(expectedContainer.env.map(entry => [entry.name, entry.value]));
  return { schema: 'korenet.executor-rollout-handoff/v1', correlationId,
    job: { name: metadata.name, namespace: metadata.namespace, uid: metadata.uid },
    target: { namespace: env.get('TARGET_NAMESPACE'), deployment: env.get('TARGET_DEPLOYMENT'),
      container: env.get('TARGET_CONTAINER'), image: env.get('TARGET_IMAGE') },
    previousImage: env.get('PREVIOUS_IMAGE'), outcomeVerified: false, retryAllowed: false };
}
