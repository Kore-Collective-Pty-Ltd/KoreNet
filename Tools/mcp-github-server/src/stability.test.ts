import {
  BoundedSessionRegistry,
  SampledCounter,
  createCachedReadinessProbe,
} from './stability';

describe('BoundedSessionRegistry', () => {
  it('expires idle sessions and closes their resources', async () => {
    let current = 1_000;
    const closed: string[] = [];
    const registry = new BoundedSessionRegistry(2, 100, () => current);
    await registry.add('one', {
      close: () => {
        closed.push('one');
      },
    });
    current = 1_101;

    expect(await registry.pruneExpired()).toBe(1);
    expect(closed).toEqual(['one']);
    expect(registry.size).toBe(0);
  });

  it('refreshes access time and rejects capacity overflow', async () => {
    let current = 1_000;
    const registry = new BoundedSessionRegistry(1, 100, () => current);
    await registry.add('one', { close: jest.fn() });
    current = 1_050;
    expect(registry.get('one')).toBeDefined();
    current = 1_101;
    expect(await registry.pruneExpired()).toBe(0);
    expect(() => registry.add('two', { close: jest.fn() })).toThrow(
      'MCP_SESSION_CAPACITY_EXCEEDED'
    );
  });
});

describe('SampledCounter', () => {
  it('emits once per interval with the suppressed count', () => {
    let current = 1_000;
    const counter = new SampledCounter(100, () => current);
    expect(counter.record()).toEqual({ emit: true, suppressed: 0 });
    expect(counter.record().emit).toBe(false);
    expect(counter.record().emit).toBe(false);
    current = 1_101;
    expect(counter.record()).toEqual({ emit: true, suppressed: 2 });
  });
});

describe('createCachedReadinessProbe', () => {
  it('caches successful GitHub auth checks', async () => {
    let current = 1_000;
    const probe = jest.fn(async () => undefined);
    const readiness = createCachedReadinessProbe(probe, 100, 1_000, () => current);

    expect((await readiness()).ready).toBe(true);
    expect((await readiness()).ready).toBe(true);
    expect(probe).toHaveBeenCalledTimes(1);
    current = 1_101;
    expect((await readiness()).ready).toBe(true);
    expect(probe).toHaveBeenCalledTimes(2);
  });

  it('returns a bounded failure instead of throwing', async () => {
    const readiness = createCachedReadinessProbe(
      async () => {
        throw new Error('Bad credentials');
      },
      100,
      1_000,
      () => 1_000
    );

    expect(await readiness()).toMatchObject({ ready: false, reason: 'Bad credentials' });
  });
});