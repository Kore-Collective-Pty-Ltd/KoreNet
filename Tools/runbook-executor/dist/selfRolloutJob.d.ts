export type SelfRolloutJobInput = {
    correlationId: string;
    namespace: string;
    deployment: string;
    container: string;
    previousImage: string;
    previousRestartMarker: string;
    targetImage: string;
};
export declare function buildSelfRolloutJob(input: SelfRolloutJobInput): Record<string, unknown>;
export declare function selfRolloutJobName(job: Record<string, unknown>): string;
//# sourceMappingURL=selfRolloutJob.d.ts.map