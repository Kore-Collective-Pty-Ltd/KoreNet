import { readFileSync } from 'node:fs';

// Read the current projection for every request. The API validates the JWT.
// Neither a signing key nor a general-purpose gateway token belongs here.
export function readApiBearer(origin: string, file: string): string {
  if (origin !== 'https://api.korenet.cloud') {
    throw new Error('ULL read credential requires the approved API origin');
  }
  let value: string;
  try {
    value = readFileSync(file, 'utf8').trim();
  } catch {
    throw new Error('ULL API credential projection unavailable');
  }
  if (!/^[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+$/.test(value)) {
    throw new Error('ULL API credential projection invalid');
  }
  return value;
}

export function apiDenial(status: number, path: string): Error {
  const reason = status === 401 ? 'authentication rejected' : 'access denied';
  return Object.assign(new Error(`KoreNet API ${status} for ${path.split('?')[0]}: ${reason}`),
    { statusCode: status });
}
