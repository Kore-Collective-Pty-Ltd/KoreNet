import { readFile } from 'node:fs/promises';

export type AcmTokenProviderOptions = {
  explicitBearer?: string;
  issuanceUrl: string;
  subject: string;
  audience: string;
  timeoutMs: number;
  /** Projected ServiceAccount token (audience jwt-issuance) proving this caller to the issuer. */
  callerTokenFile: string;
};

export async function getAcmBearerToken(options: AcmTokenProviderOptions): Promise<string> {
  if (options.explicitBearer) return options.explicitBearer;

  let callerToken: string;
  try {
    callerToken = (await readFile(options.callerTokenFile, 'utf8')).trim();
  } catch (err) {
    throw new Error(`JWT issuance caller token unreadable at ${options.callerTokenFile}: ${err instanceof Error ? err.message : String(err)}`);
  }
  if (!callerToken) throw new Error(`JWT issuance caller token empty at ${options.callerTokenFile}`);

  const response = await fetch(`${options.issuanceUrl.replace(/\/+$/, '')}/auth/token`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', Accept: 'application/json', Authorization: `Bearer ${callerToken}` },
    body: JSON.stringify({
      subject: options.subject,
      role: 'assist',
      expiresInSeconds: 300,
      audience: options.audience,
    }),
    signal: AbortSignal.timeout(options.timeoutMs),
  });
  const text = await response.text();
  if (!response.ok) {
    throw new Error(`JWT issuance failed with HTTP ${response.status}: ${text.slice(0, 500)}`);
  }

  const body = JSON.parse(text) as {
    access_token?: unknown;
    claims?: { aud?: unknown; iss?: unknown };
  };
  if (typeof body.access_token !== 'string' || !body.access_token) {
    throw new Error('JWT issuance response did not contain access_token');
  }
  if (body.claims?.aud !== options.audience || body.claims?.iss !== 'https://auth.korenet.cloud') {
    throw new Error(
      `JWT issuance returned unexpected claims: iss=${String(body.claims?.iss)} aud=${String(body.claims?.aud)}`,
    );
  }
  return body.access_token;
}
