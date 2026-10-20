import { buildSelfRolloutJob, selfRolloutJobName, selfRolloutHandoff } from './selfRolloutJob';
import fs from 'node:fs';
import path from 'node:path';

const DIGEST_A = `korenetsacr.azurecr.io/mcp/runbook-executor@sha256:${'a'.repeat(64)}`;
const DIGEST_B = `korenetsacr.azurecr.io/mcp/runbook-executor@sha256:${'b'.repeat(64)}`;

function build() {
  return buildSelfRolloutJob({
    correlationId: '5cfe564e-404c-4a19-b73e-421d8fb91758',
    namespace: 'korenet-copilot',
    deployment: 'mcp-runbook-executor',
    container: 'mcp-runbook-executor',
    previousImage: DIGEST_A,
    previousRestartMarker: '11111111-1111-4111-8111-111111111111',
    targetImage: DIGEST_B,
  });
}

describe('executor self-rollout Job', () => {
  it('can retain the observed legacy repository digest for exact rollback without allowing it as a new target', () => {
    const previousImage = `korenetsacr.azurecr.io/mcp-runbook-executor@sha256:${'c'.repeat(64)}`;
    const input = {
      correlationId: '5cfe564e-404c-4a19-b73e-421d8fb91758',
      namespace: 'korenet-copilot', deployment: 'mcp-runbook-executor',
      container: 'mcp-runbook-executor', previousImage,
      previousRestartMarker: '', targetImage: DIGEST_B,
    };
    const job = buildSelfRolloutJob(input);
    const document = JSON.stringify(job);
    expect(document).toContain(previousImage);
    expect(() => buildSelfRolloutJob({ ...input, targetImage: previousImage })).toThrow();
    expect(() => buildSelfRolloutJob({
      ...input, previousImage: `outside.example/mcp-runbook-executor@sha256:${'c'.repeat(64)}`,
    })).toThrow();
  });

  it('treats a created detached rollout Job as an accepted handoff', () => {
    const source = fs.readFileSync(path.join(__dirname, 'index.ts'), 'utf8');
    expect(source).toContain("if (!['ACCEPTED', 'COMPLETED'].includes(dispatched.status))");
  });

  it('delegates verification and rollback to a hardened, expiring Job', () => {
    const job = build() as any;
    const spec = job.spec.template.spec;
    const container = spec.containers[0];
    const script = container.command[2];

    expect(job.apiVersion).toBe('batch/v1');
    expect(selfRolloutJobName(job)).toBe('executor-rollout-5cfe564e-404');
    expect(job.metadata.annotations['korenet.cloud/correlation-id']).toBe(
      '5cfe564e-404c-4a19-b73e-421d8fb91758',
    );
    expect(job.spec).toMatchObject({
      backoffLimit: 0,
      activeDeadlineSeconds: 2000,
      ttlSecondsAfterFinished: 86400,
    });
    expect(spec).toMatchObject({
      restartPolicy: 'Never',
      serviceAccountName: 'mcp-runbook-executor-sa',
      automountServiceAccountToken: true,
      securityContext: {
        runAsNonRoot: true,
        runAsUser: 1000,
        runAsGroup: 1000,
        seccompProfile: { type: 'RuntimeDefault' },
      },
    });
    expect(container.image).toBe(DIGEST_A);
    expect(container.securityContext).toEqual({
      allowPrivilegeEscalation: false,
      readOnlyRootFilesystem: true,
      capabilities: { drop: ['ALL'] },
    });
    expect(container.env).toContainEqual({
      name: 'HANDOFF_DELAY_SECONDS',
      value: '20',
    });
    expect(script).toContain('sleep "$HANDOFF_DELAY_SECONDS"');
    expect(script).not.toContain('trap rollback ERR');
    expect(script).toContain('rollout_failed()');
    expect(script).toContain('apply_image "$TARGET_IMAGE" || rollout_failed');
    expect(script).toContain('deploy.korenet/lock-holder');
    expect(script).toContain('acquire_lease || { echo "deploy lock not acquired');
    expect(script).toContain('wait_for_lease_visibility()');
    expect(script).toContain('create_lease && wait_for_lease_visibility');
    expect(script).toContain('claim_lease && wait_for_lease_visibility');
    expect(script).toContain('LOCK_HOLDER="self-rollout:$CORRELATION_ID"');
    expect(script).toContain('trap release_lease EXIT');
    expect(script).toContain('apply_image "$PREVIOUS_IMAGE"');
    expect(script).toContain('korenet.cloud/self-rollout-id');
    expect(script).toContain('"$CORRELATION_ID"');
    expect(script).toContain('restore_restart_marker');
    expect(script).toContain('rollout status');
    expect(script).toContain('test "$ACTUAL_IMAGE" = "$TARGET_IMAGE" || rollout_failed');
    expect(script).toContain('test "$ACTUAL_RESTART_MARKER" = "$CORRELATION_ID" || rollout_failed');
    expect(container.env).toContainEqual({
      name: 'PREVIOUS_RESTART_MARKER',
      value: '11111111-1111-4111-8111-111111111111',
    });
    expect(container.env).toContainEqual({
      name: 'CORRELATION_ID',
      value: '5cfe564e-404c-4a19-b73e-421d8fb91758',
    });
    expect(container.env).toContainEqual({
      name: 'DEPLOY_LOCK',
      value: 'runbook-executor-deploy-lock',
    });
    expect(spec.affinity).toEqual({
      podAffinity: {
        requiredDuringSchedulingIgnoredDuringExecution: [{
          labelSelector: {
            matchExpressions: [{
              key: 'app',
              operator: 'In',
              values: ['mcp-runbook-executor'],
            }],
          },
          topologyKey: 'kubernetes.io/hostname',
        }],
      },
    });
  });

  it.each([
    ['mutable previous image', { previousImage: 'korenetsacr.azurecr.io/mcp/runbook-executor:latest' }],
    ['mutable target image', { targetImage: 'korenetsacr.azurecr.io/mcp/runbook-executor:latest' }],
    ['invalid namespace', { namespace: 'KORENET_COPILOT' }],
    ['invalid previous restart marker', { previousRestartMarker: 'not-a-uuid' }],
    ['invalid correlation ID', { correlationId: 'not-a-uuid' }],
  ])('rejects %s', (_label, override) => {
    expect(() => buildSelfRolloutJob({
      correlationId: '5cfe564e-404c-4a19-b73e-421d8fb91758',
      namespace: 'korenet-copilot',
      deployment: 'mcp-runbook-executor',
      container: 'mcp-runbook-executor',
      previousImage: DIGEST_A,
      previousRestartMarker: '',
      targetImage: DIGEST_B,
      ...override,
    })).toThrow();
  });
  it('retains a structured UID-bound handoff without pretending accepted work is complete', () => {
    const job = build();
    const uid = '11111111-1111-4111-8111-111111111111';
    const created = { ...job, metadata: { ...(job.metadata as object), uid } };
    const handoff = selfRolloutHandoff(job, JSON.stringify(created));
    expect(handoff.job.uid).toBe(uid);
    expect(handoff.target.image).toBe(DIGEST_B);
    expect(handoff.previousImage).toBe(DIGEST_A);
    expect(handoff.outcomeVerified).toBe(false);
    expect(handoff.retryAllowed).toBe(false);
    for (const metadata of [{ ...created.metadata, uid: undefined }, { ...created.metadata, namespace: 'other' },
      { ...created.metadata, annotations: { 'korenet.cloud/correlation-id': uid } }])
      expect(() => selfRolloutHandoff(job, JSON.stringify({ ...created, metadata }))).toThrow();
    const altered = JSON.parse(JSON.stringify(created));
    altered.spec.template.spec.containers[0].image = DIGEST_B;
    expect(() => selfRolloutHandoff(job, JSON.stringify(altered))).toThrow('scope');
  });
});
