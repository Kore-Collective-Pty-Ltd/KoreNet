import { X509Certificate } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { createSecureContext } from 'node:tls';

// Projected Secrets rotate in place. Never reuse a TLS session or fall back
// to an anonymous request after a missing file, bad pair or failed rotation.
export function readClientTls(env: NodeJS.ProcessEnv = process.env) {
  const certFile = env.KORENET_CLIENT_CERT_FILE;
  const keyFile = env.KORENET_CLIENT_KEY_FILE;
  if (!certFile || !keyFile) throw new Error('ULL requires a client certificate and key');

  try {
    const cert = readFileSync(certFile);
    const key = readFileSync(keyFile);
    const leaf = new X509Certificate(cert);
    const now = Date.now();
    if (!(Date.parse(leaf.validFrom) <= now && now < Date.parse(leaf.validTo))) {
      throw new Error('Invalid certificate validity period');
    }
    // ClientAuth EKU, when restricted by the issuer.
    if (leaf.ca || (leaf.keyUsage && !leaf.keyUsage.includes('1.3.6.1.5.5.7.3.2'))) {
      throw new Error('Not a client certificate');
    }
    const options = {
      cert, key, rejectUnauthorized: true, agent: false as const,
      ...(env.KORENET_CA_FILE ? { ca: readFileSync(env.KORENET_CA_FILE) } : {}),
    };
    createSecureContext(options); // Also validates that the private key matches.
    return options;
  } catch {
    throw new Error('ULL client TLS material unavailable or invalid');
  }
}
