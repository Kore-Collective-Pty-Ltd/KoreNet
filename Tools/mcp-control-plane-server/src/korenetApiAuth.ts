import { createHmac } from 'node:crypto';

export type KoreNetApiAuthOptions = {
  bearer?: string;
  jwtSecret?: string;
  issuer?: string;
  audience?: string;
  subject?: string;
  acquireEntraToken: () => Promise<string>;
};

function base64Url(input: string): string {
  return Buffer.from(input).toString('base64url');
}

export function mintKoreNetJwt(
  secret: string,
  issuer = 'korenet.cloud',
  audience = 'api.korenet.cloud',
  subject = 'mcp-control-plane-observability',
  now = Math.floor(Date.now() / 1000),
): string {
  const header = base64Url(JSON.stringify({ alg: 'HS256', typ: 'JWT' }));
  const payload = base64Url(JSON.stringify({
    sub: subject,
    iss: issuer,
    aud: audience,
    role: 'observer',
    iat: now,
    nbf: now,
    exp: now + 300,
  }));
  const signature = createHmac('sha256', secret)
    .update(`${header}.${payload}`)
    .digest('base64url');
  return `${header}.${payload}.${signature}`;
}

export async function getKoreNetApiBearer(options: KoreNetApiAuthOptions): Promise<string> {
  if (options.bearer?.trim()) return options.bearer.trim();
  if (options.jwtSecret?.trim()) {
    return mintKoreNetJwt(
      options.jwtSecret,
      options.issuer,
      options.audience,
      options.subject,
    );
  }
  const token = await options.acquireEntraToken();
  if (!token) throw new Error('Failed to acquire KoreNet API bearer token');
  return token;
}