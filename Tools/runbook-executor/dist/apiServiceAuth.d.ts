export declare const DEFAULT_API_JWT_SIGNING_KEY_FILE = "/mnt/runbook-executor-kv/KORENET_TENANT_PROVISIONING_SIGNING_KEY";
export declare const API_SERVICE_TOKEN_TTL_SECONDS = 300;
export declare function mintKoreNetApiServiceToken(secret: string, nowSeconds?: number): string;
export declare function resolveApiServiceToken(apiToken: string | undefined, signingKeyFile: string, errorLabel: string): string;
//# sourceMappingURL=apiServiceAuth.d.ts.map