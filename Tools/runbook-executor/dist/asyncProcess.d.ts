export interface AsyncProcessResult {
    status: 'COMPLETED' | 'FAILED';
    exitCode: number | null;
    stdoutTail: string;
    stderrTail: string;
}
interface AsyncProcessOptions {
    cwd: string;
    env: NodeJS.ProcessEnv;
    timeoutMs: number;
    stdoutMaximumLength?: number;
    stderrMaximumLength?: number;
}
export declare function runAsyncProcess(command: string, args: string[], options: AsyncProcessOptions): Promise<AsyncProcessResult>;
export {};
//# sourceMappingURL=asyncProcess.d.ts.map