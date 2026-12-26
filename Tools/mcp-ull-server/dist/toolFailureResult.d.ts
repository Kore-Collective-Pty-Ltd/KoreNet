export type SerializedToolError = {
    name: string;
    message: string;
    code?: unknown;
    status?: unknown;
    statusCode?: unknown;
};
export declare function serializeToolErrorChain(error: unknown): SerializedToolError[];
export declare function createToolFailureResult(operation: string, correlationId: string, context: Record<string, unknown>, error: unknown): {
    isError: true;
    content: {
        type: "text";
        text: string;
    }[];
};
//# sourceMappingURL=toolFailureResult.d.ts.map
