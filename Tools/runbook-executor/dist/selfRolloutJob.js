"use strict";
Object.defineProperty(exports, "__esModule", { value: true });
exports.buildSelfRolloutJob = buildSelfRolloutJob;
exports.selfRolloutJobName = selfRolloutJobName;
const DNS_LABEL = /^[a-z0-9](?:[-a-z0-9]{0,61}[a-z0-9])?$/;
const EXECUTOR_IMAGE = /^korenetsacr\.azurecr\.io\/mcp\/runbook-executor@sha256:[a-f0-9]{64}$/;
const ROLLOUT_SCRIPT = `
set -eu
sleep "$HANDOFF_DELAY_SECONDS"
LEASE_NAME="runbook-executor-deploy-lock"

# executor-deploy-guard admits writes to the executor Deployment only while
# the coordination.k8s.io Lease is held and the deployment carries
# deploy.korenet/lock-holder equal to the live holderIdentity. Acquire the
# lease first, stamp every write with the holder annotation, release on exit.
acquire_lease() {
  deadline=$(( $(date +%s) + 240 ))
  while [ "$(date +%s)" -lt "$deadline" ]; do
    current="$(kubectl -n "$TARGET_NAMESPACE" get lease "$LEASE_NAME" -o jsonpath='{.spec.holderIdentity}' 2>/dev/null || true)"
    if [ -z "$current" ]; then
      now="$(date -u +%Y-%m-%dT%H:%M:%S.%6NZ)"
      if printf '{"apiVersion":"coordination.k8s.io/v1","kind":"Lease","metadata":{"name":"%s","namespace":"%s"},"spec":{"holderIdentity":"%s","leaseDurationSeconds":600,"renewTime":"%s"}}' "$LEASE_NAME" "$TARGET_NAMESPACE" "$DEPLOY_LOCK_HOLDER" "$now" | kubectl create -f - >/dev/null 2>&1; then
        return 0
      fi
      sleep 5
      continue
    fi
    if [ "$current" = "$DEPLOY_LOCK_HOLDER" ]; then
      return 0
    fi
    renew="$(kubectl -n "$TARGET_NAMESPACE" get lease "$LEASE_NAME" -o jsonpath='{.spec.renewTime}' 2>/dev/null || true)"
    duration="$(kubectl -n "$TARGET_NAMESPACE" get lease "$LEASE_NAME" -o jsonpath='{.spec.leaseDurationSeconds}' 2>/dev/null || true)"
    [ -n "$duration" ] || duration=600
    renew_epoch=0
    if [ -n "$renew" ]; then
      renew_epoch="$(date -u -d "$renew" +%s 2>/dev/null || echo 0)"
    fi
    if [ $(( $(date -u +%s) - renew_epoch )) -ge "$duration" ]; then
      now="$(date -u +%Y-%m-%dT%H:%M:%S.%6NZ)"
      if kubectl -n "$TARGET_NAMESPACE" patch lease "$LEASE_NAME" --type=merge -p "$(printf '{"spec":{"holderIdentity":"%s","leaseDurationSeconds":600,"renewTime":"%s"}}' "$DEPLOY_LOCK_HOLDER" "$now")" >/dev/null 2>&1; then
        return 0
      fi
    fi
    sleep 10
  done
  echo "deploy lock lease not acquired within budget" >&2
  return 1
}

release_lease() {
  current="$(kubectl -n "$TARGET_NAMESPACE" get lease "$LEASE_NAME" -o jsonpath='{.spec.holderIdentity}' 2>/dev/null || true)"
  if [ "$current" = "$DEPLOY_LOCK_HOLDER" ]; then
    kubectl -n "$TARGET_NAMESPACE" delete lease "$LEASE_NAME" >/dev/null 2>&1 || true
  fi
}
trap release_lease EXIT

# Single atomic strategic patch: lock-holder annotation + pod image +
# restart marker (null removes the annotation, matching prior behavior).
write_deployment() {
  marker_json='null'
  if [ -n "$2" ]; then
    marker_json="\\"$2\\""
  fi
  kubectl -n "$TARGET_NAMESPACE" patch "deployment/$TARGET_DEPLOYMENT" --type=strategic -p "$(printf '{"metadata":{"annotations":{"deploy.korenet/lock-holder":"%s"}},"spec":{"template":{"metadata":{"annotations":{"korenet.cloud/self-rollout-id":%s}},"spec":{"containers":[{"name":"%s","image":"%s"}]}}}}' "$DEPLOY_LOCK_HOLDER" "$marker_json" "$TARGET_CONTAINER" "$1")" >/dev/null
}

rollback() {
  write_deployment "$PREVIOUS_IMAGE" "$PREVIOUS_RESTART_MARKER" || true
  kubectl -n "$TARGET_NAMESPACE" rollout status "deployment/$TARGET_DEPLOYMENT" --timeout=900s || true
}
rollout_failed() {
  rollback
  exit 1
}

acquire_lease || exit 1
write_deployment "$TARGET_IMAGE" "$CORRELATION_ID" || rollout_failed
kubectl -n "$TARGET_NAMESPACE" rollout status "deployment/$TARGET_DEPLOYMENT" --timeout=900s || rollout_failed
ACTUAL_IMAGE="$(kubectl -n "$TARGET_NAMESPACE" get deployment "$TARGET_DEPLOYMENT" -o "jsonpath={.spec.template.spec.containers[?(@.name=='$TARGET_CONTAINER')].image}")"
test "$ACTUAL_IMAGE" = "$TARGET_IMAGE" || rollout_failed
ACTUAL_RESTART_MARKER="$(kubectl -n "$TARGET_NAMESPACE" get deployment "$TARGET_DEPLOYMENT" -o "jsonpath={.spec.template.metadata.annotations.korenet\\.cloud/self-rollout-id}")"
test "$ACTUAL_RESTART_MARKER" = "$CORRELATION_ID" || rollout_failed
printf 'rollout verified: %s\n' "$ACTUAL_IMAGE"
`.trim();
function assertDnsLabel(value, field) {
    if (!DNS_LABEL.test(value))
        throw new Error(`${field} must be a Kubernetes DNS label`);
}
function buildSelfRolloutJob(input) {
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
            activeDeadlineSeconds: 600,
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
                                {
                                    name: 'DEPLOY_LOCK_HOLDER',
                                    value: `system:serviceaccount:${input.namespace}:mcp-runbook-executor-sa:${input.correlationId}`,
                                },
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
function selfRolloutJobName(job) {
    const metadata = job['metadata'];
    const name = metadata?.['name'];
    if (typeof name !== 'string')
        throw new Error('Self-rollout Job has no name');
    return name;
}
//# sourceMappingURL=selfRolloutJob.js.map