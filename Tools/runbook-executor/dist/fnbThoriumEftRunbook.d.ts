import { executePreparedFnbEft, type FnbEftResult, type PreparedFnbEft } from './fnbR1EftRunbook';
export declare const FNB_THORIUM_EFT_RUNBOOK_ID = "RB-FNB-THORIUM-EFT-001";
export declare function prepareThoriumEft(parameters: unknown, env: NodeJS.ProcessEnv, now?: Date): PreparedFnbEft;
export type FnbThoriumEftResult = FnbEftResult<typeof FNB_THORIUM_EFT_RUNBOOK_ID>;
export declare function executeThoriumEft(options: Parameters<typeof executePreparedFnbEft>[0]): Promise<FnbThoriumEftResult>;
//# sourceMappingURL=fnbThoriumEftRunbook.d.ts.map