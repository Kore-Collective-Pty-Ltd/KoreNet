import type { TokenCredential } from '@azure/identity';

export type ShiAuthOptions = {
  bearer?: string;
  entraScope?: string;
  credential: TokenCredential;
};

export function hasShiAuthConfiguration(options: Pick<ShiAuthOptions, 'bearer' | 'entraScope'>): boolean {
  return Boolean(options.bearer?.trim() || options.entraScope?.trim());
}

export async function getShiBearerToken(options: ShiAuthOptions): Promise<string> {
  const bearer = options.bearer?.trim();
  if (bearer) return bearer;

  const entraScope = options.entraScope?.trim();
  if (!entraScope) {
    throw new Error(
      'SHI authentication is not configured: set SHI_API_BEARER to an RS256 token ' +
        'issued for SHI, or SHI_API_SCOPE when SHI trusts the workload identity issuer.',
    );
  }

  const tokenResponse = await options.credential.getToken(entraScope);
  if (!tokenResponse?.token) {
    throw new Error(`Workload Identity returned no token for SHI_API_SCOPE=${entraScope}`);
  }
  return tokenResponse.token;
}