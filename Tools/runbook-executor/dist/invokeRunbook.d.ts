import type { ApprovalEnvelope } from './approvalEnvelope';
export declare function safeJson(value: unknown): string | undefined;
export declare function errorDetail(error: unknown): Record<string, unknown>;
export declare function buildErrorChain(error: unknown): Record<string, unknown>[];
export declare function formatErrorReport(error: unknown): string;
export declare function throwIfRunbookToolError(result: unknown): void;
export declare function loadApprovalEnvelopeFile(filePath: string): ApprovalEnvelope;
//# sourceMappingURL=invokeRunbook.d.ts.map