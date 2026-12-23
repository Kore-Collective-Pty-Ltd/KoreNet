export declare function parseDexCliArgs(args: string[]): {
    readonly mode: "prepare" | "verify";
    readonly inputPath: string;
    readonly rpcPath: string;
};
declare function readJson(path: string): unknown;
type CliIo = {
    stdout(text: string): void;
    stderr(text: string): void;
};
/** stdout is a review bundle only; failures are structured stderr with nonzero exit. */
export declare function runDexPreparationCli(args: string[], io?: CliIo, dependencies?: {
    readJson: typeof readJson;
    fetcher: typeof fetch;
    clock: () => Date;
}): Promise<number>;
export {};
//# sourceMappingURL=prepareDexLiquiditySeedCli.d.ts.map