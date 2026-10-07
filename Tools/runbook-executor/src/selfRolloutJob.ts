const DNS_LABEL = /^[a-z0-9](?:[-a-z0-9]{0,61}[a-z0-9])?$/;
const EXECUTOR_IMAGE = /^korenetsacr\.azurecr\.io\/mcp\/runbook-executor@sha256:[a-f0-9]{64}$/;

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
restore_restart_marker() {
  if [ -n "$PREVIOUS_RESTART_MARKER" ]; then
    kubectl -n "$TARGET_NAMESPACE" patch "deployment/$TARGET_DEPLOYMENT" --type=merge -p "$(printf '{"spec":{"template":{"metadata":{"annotations":{"korenet.cloud/self-rollout-id":"%s"}}}}}' "$PREVIOUS_RESTART_MARKER")"
  else
    kubectl -n "$TARGET_NAMESPACE" patch "deployment/$TARGET_DEPLOYMENT" --type=json -p='[{"op":"remove","path":"/spec/template/metadata/annotations/korenet.cloud~1self-rollout-id"}]' || true
  fi
}
rollback() {
  kubectl -n "$TARGET_NAMESPACE" set image "deployment/$TARGET_DEPLOYMENT" "$TARGET_CONTAINER=$PREVIOUS_IMAGE"
  restore_restart_marker
  kubectl -n "$TARGET_NAMESPACE" rollout status "deployment/$TARGET_DEPLOYMENT" --timeout=900s
}
rollout_failed() {
  rollback
  exit 1
}
kubectl -n "$TARGET_NAMESPACE" set image "deployment/$TARGET_DEPLOYMENT" "$TARGET_CONTAINER=$TARGET_IMAGE" || rollout_failed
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
  if (!EXECUTOR_IMAGE.test(input.previousImage)) {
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
      ttlSecondsAfterFinished: 600,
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
