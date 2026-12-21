import fs from 'node:fs';
import path from 'node:path';

describe('CryptoHost service image repair runbook', () => {
  const source = fs.readFileSync(path.join(__dirname, 'index.ts'), 'utf8');
  const start = source.indexOf(
    'function dispatchCryptoHostServiceImageRepairRunbook(',
  );
  const end = source.indexOf(
    'function dispatchPnrGoLiveRouteRepairRunbook(',
    start,
  );
  const implementation = source.slice(start, end);

  it('restricts rollout to the public CryptoHost deployment and immutable image repository', () => {
    expect(implementation).toContain(
      'korenetsacr\\.azurecr\\.io\\/cryptohost@sha256',
    );
    expect(implementation).toContain("namespace !== 'default'");
    expect(implementation).toContain("deployment !== 'korenet-cryptohost'");
    expect(implementation).toContain("container !== 'cryptohost'");
  });

  it('uses the canonical public health contract', () => {
    expect(implementation).toContain('https://cryptohost.korenet.cloud/health');
    expect(implementation).toContain("body.status !== 'healthy'");
    expect(implementation).toContain("body.service !== 'cryptohost-service'");
  });

  it('captures and restores the exact prior image on failure', () => {
    expect(implementation).toContain('const previousImageProc = spawnSync(');
    expect(implementation).toContain('`${container}=${previousImage}`');
    expect(implementation).toContain('autoRollbackOnFailure: true');
  });

  it('does not delegate to the API-only rollout dispatcher', () => {
    expect(implementation).not.toContain(
      'dispatchApiDeploymentRolloutRunbook(',
    );
  });
});
