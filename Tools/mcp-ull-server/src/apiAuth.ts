type ApiCredential = {
  getToken(scope: string): Promise<{ token: string; expiresOnTimestamp: number } | null>;
};

type Settings = Readonly<Record<string, string | undefined>>;

// The AKS deployment uses the existing projected service account identity.
// Never substitute a process bearer, interactive account or node identity.
export function resolveApiAuth(env: Settings) {
  const mode = env.ULL_API_AUTH_MODE;
  if (mode === 'workload-identity') {
    if (env.KORENET_API_BASE_URL !== 'https://api.korenet.cloud' ||
        env.KORENET_API_SCOPE !== 'api://korenet-production/.default') {
      throw new Error('ULL workload identity requires the production API origin and audience');
    }
    if (!env.AZURE_CLIENT_ID || !env.AZURE_TENANT_ID || !env.AZURE_FEDERATED_TOKEN_FILE) {
      throw new Error('ULL workload identity projection is incomplete');
    }
    return { workload: true, scope: env.KORENET_API_SCOPE, bearer: undefined };
  }
  if (mode !== undefined) throw new Error('Unknown ULL API authentication mode');
  return {
    workload: false,
    scope: env.KORENET_API_SCOPE ?? `${env.KORENET_API_BASE_URL}/.default`,
    bearer: env.KORENET_API_BEARER,
  };
}

export async function apiBearer(auth: ReturnType<typeof resolveApiAuth>, credential: ApiCredential) {
  if (!auth.workload && auth.bearer !== undefined) {
    if (!auth.bearer.trim()) throw new Error('Empty ULL API bearer');
    return auth.bearer;
  }
  const access = await credential.getToken(auth.scope).catch(() => {
    throw new Error('ULL API token acquisition failed');
  });
  if (!access?.token || !Number.isFinite(access.expiresOnTimestamp) ||
      access.expiresOnTimestamp <= Date.now()) {
    throw new Error('ULL API token missing or expired');
  }
  return access.token;
}

export function apiDenial(status: number, path: string): Error {
  const reason = status === 401 ? 'authentication rejected' : 'access denied';
  return Object.assign(new Error(`KoreNet API ${status} for ${path.split('?')[0]}: ${reason}`),
    { statusCode: status });
}
