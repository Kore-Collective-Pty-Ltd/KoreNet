import { createHash } from 'node:crypto';
import { z } from 'zod';

export type JsonValue = string | number | boolean | null | JsonValue[] | { [key: string]: JsonValue };
const jsonValue: z.ZodType<JsonValue> = z.lazy(() => z.union([
  z.string(), z.number().finite(), z.boolean(), z.null(), z.array(jsonValue), z.record(jsonValue),
]));

export const approvalRequestSchema = z.object({
  runbookId: z.string().regex(/^RB-[A-Z0-9][A-Z0-9-]*$/),
  correlationId: z.string().uuid(),
  parameters: z.record(jsonValue),
  parametersSha256: z.string().regex(/^[a-f0-9]{64}$/),
  lifetimeSeconds: z.number().int().min(1).max(300).default(240),
}).strict();
export type ApprovalRequest = z.infer<typeof approvalRequestSchema>;

export interface ApprovalEnvelope {
  version: 1;
  algorithm: 'RS256';
  authorityId: string;
  authorityRole: string;
  sourceChannel: string;
  runbookId: string;
  correlationId: string;
  parametersSha256: string;
  nonce: string;
  issuedAt: string;
  expiresAt: string;
  signature: string;
}

// Executor wire canonicalization: serialize sorted keys directly so numeric
// property names are not reordered again by JSON.stringify.
export function approvalCanonicalize(value: unknown): string {
  if (value === null || typeof value === 'string' || typeof value === 'boolean') return JSON.stringify(value);
  if (typeof value === 'number' && Number.isFinite(value)) return JSON.stringify(value);
  if (Array.isArray(value)) return `[${value.map(approvalCanonicalize).join(',')}]`;
  if (typeof value === 'object' && value !== null) {
    const record = value as Record<string, unknown>;
    return `{${Object.keys(record).sort().filter(key => record[key] !== undefined)
      .map(key => `${JSON.stringify(key)}:${approvalCanonicalize(record[key])}`).join(',')}}`;
  }
  throw new Error('Unsupported approval JSON value');
}

export function approvalHash(value: unknown): string {
  return createHash('sha256').update(approvalCanonicalize(value), 'utf8').digest('hex');
}
