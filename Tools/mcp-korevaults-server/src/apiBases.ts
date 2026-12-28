export type VaultApiBases = {
  /** Serves the fabric vault balance route. */
  balance: string;
  /** Serves the vault-manager and vault-operations routes. */
  manager: string;
};

export function resolveVaultApiBases(env: Record<string, string | undefined>): VaultApiBases {
  const trim = (url: string) => url.replace(/\/+$/, '');
  const balance = trim(env['KORENET_API_URL'] || 'https://api.korenet.cloud');
  return { balance, manager: trim(env['KOREVAULTS_MANAGER_API_URL'] || balance) };
}
