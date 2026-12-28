export type VaultApiBases = {
  /** KoreNet .NET API: fabric vault balance and, until it has shared storage, vault operations. */
  api: string;
  /** Serves the SQL-backed vault-manager routes. */
  manager: string;
};

export function resolveVaultApiBases(env: Record<string, string | undefined>): VaultApiBases {
  const trim = (url: string) => url.replace(/\/+$/, '');
  const api = trim(env['KORENET_API_URL'] || 'https://api.korenet.cloud');
  return { api, manager: trim(env['KOREVAULTS_MANAGER_API_URL'] || api) };
}
