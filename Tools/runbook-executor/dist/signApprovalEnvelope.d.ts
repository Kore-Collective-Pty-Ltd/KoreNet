import type { TokenCredential } from '@azure/core-auth';
import { type ApprovalEnvelope } from './approvalEnvelope';
export type SignerInput = {
    keyId: string;
    authorityId: string;
    authorityRole: string;
    sourceChannel: string;
    runbookId: string;
    correlationId: string;
    parameters: Record<string, unknown>;
    issuedAt: Date;
    lifetimeSeconds: number;
    nonce: string;
};
export declare function signApprovalEnvelope(input: SignerInput, credential?: TokenCredential): Promise<ApprovalEnvelope>;
export declare function buildUnsignedApprovalEnvelope(input: SignerInput): Omit<ApprovalEnvelope, 'signature'>;
//# sourceMappingURL=signApprovalEnvelope.d.ts.map