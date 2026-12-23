export declare const UUID_V4: RegExp;
export declare const SHA256: RegExp;
export declare const DECIMAL: RegExp;
export declare function sha256Hex(text: string): string;
export declare function requiredObject(value: unknown, name: string): Record<string, unknown>;
export declare function requiredString(value: unknown, name: string): string;
export declare function requiredEnv(name: string): string;
export type H2hTransportConfig = {
    envPrefix: string;
    apiBaseUrl: string;
    tokenEndpoint: string;
    paymentPath: string;
    scope: string;
    clientId: string;
    clientSecret: string;
    apiKey?: string;
    cfAccessClientId?: string;
    cfAccessClientSecret?: string;
    armed: boolean;
    trustedTopology: boolean;
    apNumber?: string;
    topologyReference?: string;
    transportCertificatePfxBase64?: string;
    transportCertificatePassword?: string;
    allowedHosts: string[];
    timeoutMs: number;
};
export type H2hConfigOptions = {
    scopeDefault: string;
    paymentPathDefault?: string;
    tokenEndpointEnv: string;
    armedEnv?: string;
};
export declare function loadH2hTransportConfig(envPrefix: string, opts: H2hConfigOptions): H2hTransportConfig;
export declare function validateEndpoint(raw: string, cfg: H2hTransportConfig, name: string): URL;
export declare function resolvePaymentUrl(cfg: H2hTransportConfig): URL;
export type HttpsRequestInput = {
    url: URL;
    method: 'POST';
    headers: Record<string, string>;
    body: string;
    pfx?: Buffer;
    passphrase?: string;
    timeoutMs: number;
};
export type HttpsRequestResult = {
    statusCode: number;
    body: string;
};
export type HttpsRequest = (input: HttpsRequestInput) => Promise<HttpsRequestResult>;
export declare const nodeHttpsRequest: HttpsRequest;
export declare function parseJsonBody(body: string, context: string): Record<string, unknown>;
export declare function acquireH2hAccessToken(cfg: H2hTransportConfig, request: HttpsRequest): Promise<string>;
export declare function submitH2hJson(cfg: H2hTransportConfig, request: HttpsRequest, payload: Record<string, unknown>, opts: {
    accessToken: string;
    correlationId: string;
    uetr: string;
    tenant: string;
}): Promise<Record<string, unknown>>;
//# sourceMappingURL=h2hTransport.d.ts.map