export type SerializedRunbookError = {
    name: string;
    message: string;
    code?: unknown;
    status?: unknown;
    statusCode?: unknown;
};
export declare function serializeRunbookErrorChain(error: unknown): SerializedRunbookError[];
export declare function createRunbookFailureResult(runbookId: string, correlationId: string, severity: string, error: unknown): {
    isError: true;
    content: Array<{
        type: 'text';
        text: string;
    }>;
};
//# sourceMappingURL=runbookFailureResult.d.ts.map