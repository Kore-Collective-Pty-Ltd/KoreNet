import fs from 'node:fs';
import path from 'node:path';

import { dispatchPlatformRolloutRunbook, PLATFORM_ROLLOUT_RUNBOOK_ID } from './platformRolloutRunbook';

describe('Platform control-plane rollout runbook', () => {
  const source = fs.readFileSync(path.join(__dirname, 'index.ts'), 'utf8');
  const handler = fs.readFileSync(path.join(__dirname, 'platformRolloutRunbook.ts'), 'utf8');
  const dockerfile = fs.readFileSync(path.resolve(__dirname, '..', 'Dockerfile'), 'utf8');
  const rolloutScript = fs.readFileSync(
    path.resolve(__dirname, '..', '..', '..', 'Scripts', 'rb_control_planes_rollout_001.py'),
    'utf8',
  );
  const watchdogRelease = fs.readFileSync(
    path.resolve(__dirname, '..', '..', '..', 'Infrastructure', 'helm', 'releases', 'watchdog.yaml'),
    'utf8',
  );

  test('registers and dispatches an enabled HIGH non-money runbook', () => {
    expect(source).toContain('runbookId: PLATFORM_ROLLOUT_RUNBOOK_ID');
    expect(source).toContain("RUNBOOK_DISABLE_PLATFORM_ROLLOUT");
    expect(source).toContain("requiredParams: ['platformImage', 'watchdogImage', 'executionIntentObject']");
    expect(source).toContain('movesMoney: false');
    expect(source).toContain('implementationStatus: \'READY\'');
    expect(source).toContain('runbookId === PLATFORM_ROLLOUT_RUNBOOK_ID');
    expect(source).toContain('dispatchPlatformRolloutRunbook(corrId, runbookId, parameters)');
  });

  test('fails closed on mutable or wrong-repository images', () => {
    const common = {
      executionIntentObject: {
        runbookId: PLATFORM_ROLLOUT_RUNBOOK_ID,
        requestedAction: 'COMPLETE_CONTROL_PLANES',
        verificationOnly: false,
      },
    };
    expect(dispatchPlatformRolloutRunbook('correlation', PLATFORM_ROLLOUT_RUNBOOK_ID, {
      ...common,
      platformImage: 'korenetsacr.azurecr.io/platform/korenet-platform:latest',
      watchdogImage: `korenetsacr.azurecr.io/watchdog@sha256:${'a'.repeat(64)}`,
    }).status).toBe('FAILED');
    expect(handler).toContain('COMPLETE_CONTROL_PLANES');
  });

  test('packages manifests, Helm owner, runbook spec, and rollout script', () => {
    expect(dockerfile).toContain('COPY Scripts/rb_control_planes_rollout_001.py');
    expect(dockerfile).toContain('COPY deploy/k8s/korenet-platform.yaml');
    const chartFiles = [
      'Chart.yaml',
      'values.yaml',
      'templates/_helpers.tpl',
      'templates/deployment.yaml',
      'templates/ingress.yaml',
      'templates/service.yaml',
      'templates/serviceaccount.yaml',
    ];
    for (const chartFile of chartFiles) {
      expect(dockerfile).toContain(
        `COPY Infrastructure/helm/korenet-umbrella/charts/watchdog/${chartFile}`,
      );
    }
    expect(dockerfile).toContain('FROM node:20-alpine AS payload-assembler');
    expect(dockerfile).toContain('COPY --from=payload-assembler /payload/ ./');
    const runtimeSection = dockerfile.split('FROM node:20-bookworm-slim AS runtime')[1];
    const runtimeLayerInstructions = runtimeSection
      .split('\n')
      .filter((line) => /^(RUN|COPY|ADD) /.test(line));
    expect(runtimeLayerInstructions.length).toBeLessThan(110);
    expect(runtimeSection).not.toContain(
      'COPY Infrastructure/helm/korenet-umbrella/charts/watchdog/Chart.yaml',
    );
    expect(dockerfile).not.toMatch(
      /^COPY Infrastructure\/helm\/korenet-umbrella\/charts\/watchdog \.\/Infrastructure/m,
    );
    expect(dockerfile).toContain('COPY docs/runbooks/RB-PLATFORM-ROLLOUT-001.yaml');
  });

  test('pins Watchdog dry-run and live apply operations to the korenet namespace', () => {
    expect(rolloutScript).toMatch(
      /\["kubectl", "-n", WATCHDOG_NAMESPACE, "apply", "--dry-run=server", "-f", "-"\]/,
    );
    expect(rolloutScript).toMatch(
      /\["kubectl", "-n", WATCHDOG_NAMESPACE, "apply", "-f", "-"\]/,
    );
    expect(watchdogRelease).toMatch(/service:\r?\n  type: ClusterIP\r?\n  port: 8080\r?\n/);
  });
});
