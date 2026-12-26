import { executeFnbR1Eft } from './fnbR1EftRunbook';
import type { ExecutorPersistence } from './executorPersistence';
type Store = Pick<ExecutorPersistence, 'assertReady' | 'claim' | 'finish' | 'claimOperation' | 'putArtifact'>;
type Options = {
    parameters: Record<string, unknown>;
    correlationId: string;
    authorityId: string;
    acceptanceReceipt: unknown;
    persistence: Store;
    env: NodeJS.ProcessEnv;
};
export declare function executePersistedFnbR1(options: Options, execute?: typeof executeFnbR1Eft): Promise<import("./fnbR1EftRunbook").FnbR1EftResult>;
export {};
//# sourceMappingURL=fnbR1PersistedExecution.d.ts.map