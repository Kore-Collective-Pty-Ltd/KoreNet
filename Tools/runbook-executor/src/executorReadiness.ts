export type ReadinessStage = 'configuration' | 'approval-replay' | 'executor-persistence';
export type ReadinessResult = {
  ready: boolean;
  correlationId: string;
  failedStage?: ReadinessStage;
  failure?: 'dependency-failed' | 'deadline-exceeded';
};

type Dependencies = {
  correlationId(): string;
  configuration(): Promise<void>;
  approvalReplay(): Promise<void>;
  persistence(): Promise<void>;
  reportFailure(result: ReadinessResult): Promise<void>;
  reportDeliveryFailure(result: ReadinessResult): void;
  budgetMs?: number;
  cacheMs?: number;
  now?: () => number;
};

export function createExecutorReadiness(dependencies: Dependencies): () => Promise<ReadinessResult> {
  const budgetMs = dependencies.budgetMs ?? 750;
  const cacheMs = dependencies.cacheMs ?? 5_000;
  // The budget is a per-probe ceiling, not an SLO: cross-region persistence
  // dependencies legitimately sit above 1s RTT (observed ~0.7-1.1s from the
  // executor cluster to korenet-sql-san-prod). 60s keeps the bound honest
  // without wedging pods on a marginal deadline.
  if (!Number.isFinite(budgetMs) || budgetMs <= 0 || budgetMs > 60_000
    || !Number.isFinite(cacheMs) || cacheMs < 0) {
    throw new Error('Readiness requires a positive deadline bounded at 60s and nonnegative cache lifetime');
  }
  const now = dependencies.now ?? Date.now;
  let active: Promise<ReadinessResult> | undefined;
  let cached: { result: ReadinessResult; completedAt: number } | undefined;

  return () => {
    if (active) return active;
    if (cached && now() - cached.completedAt < cacheMs) return Promise.resolve(cached.result);
    const correlationId = dependencies.correlationId();
    let stage: ReadinessStage = 'configuration';
    let timedOut = false;
    let timer: ReturnType<typeof setTimeout>;
    const operation = (async (): Promise<ReadinessResult> => {
      try {
        await dependencies.configuration();
        if (timedOut) return { ready: false, correlationId, failedStage: stage, failure: 'deadline-exceeded' };
        stage = 'approval-replay';
        await dependencies.approvalReplay();
        if (timedOut) return { ready: false, correlationId, failedStage: stage, failure: 'deadline-exceeded' };
        stage = 'executor-persistence';
        await dependencies.persistence();
        return { ready: true, correlationId };
      } catch {
        return { ready: false, correlationId, failedStage: stage, failure: 'dependency-failed' };
      }
    })();
    const deadline = new Promise<ReadinessResult>(resolve => {
      timer = setTimeout(() => {
        timedOut = true;
        resolve({ ready: false, correlationId, failedStage: stage, failure: 'deadline-exceeded' });
      }, budgetMs);
    });
    const probe = Promise.race([operation, deadline]).then(result => {
      clearTimeout(timer);
      cached = { result, completedAt: now() };
      if (!result.ready) {
        void Promise.resolve().then(() => dependencies.reportFailure(result))
          .catch(() => dependencies.reportDeliveryFailure(result));
      }
      return result;
    });
    active = probe;
    // A deadline does not cancel an SDK operation. Keep the single-flight slot
    // occupied until it settles; late completion cannot promote a timed-out probe.
    void operation.then(async () => {
      await probe;
      if (active === probe) active = undefined;
    });
    return probe;
  };
}
