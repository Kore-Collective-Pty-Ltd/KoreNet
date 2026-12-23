import type { NcdPortalKubectlRunner, NcdPortalRolloutResult } from './ncdPortalRolloutRunbook';
export declare const NCD_SIDECAR_REPAIR_RUNBOOK_ID = "RB-NCD-SIDECAR-PORT-REPAIR-001";
export declare function ncdSidecarConnectionArgs(environment?: NodeJS.ProcessEnv, readNamespace?: () => string): string[];
export declare function dispatchNcdSidecarRepairRunbook(correlationId: string, confirmationPhrase: string, runbookId: string, parameters: Record<string, unknown>, runner?: NcdPortalKubectlRunner): NcdPortalRolloutResult;
export declare const SA_FNB_SIDECAR_REMOVAL_RUNBOOK_ID = "RB-SA-FNB-SIDECAR-REMOVAL-001";
export declare function dispatchSaFnbSidecarRemovalRunbook(correlationId: string, confirmationPhrase: string, runbookId: string, parameters: Record<string, unknown>, runner?: NcdPortalKubectlRunner): NcdPortalRolloutResult;
//# sourceMappingURL=ncdSidecarRepairRunbook.d.ts.map