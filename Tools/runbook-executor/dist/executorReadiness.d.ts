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
export declare function createExecutorReadiness(dependencies: Dependencies): () => Promise<ReadinessResult>;
export {};
//# sourceMappingURL=executorReadiness.d.ts.map