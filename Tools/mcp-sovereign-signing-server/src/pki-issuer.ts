/**
 * PKI issuer — signs supplied client-certificate CSRs off a configured issuing
 * CA (e.g. the KoreNet mTLS CA G3 held in the cert-manager namespace).
 *
 * SECURITY / INFRASTRUCTURE ONLY. This module issues X.509 client certificates;
 * it moves no money, mutates no ledger, vault or customer-visible state, and
 * never returns private-key material. The CA private key is read from a
 * Key Vault/CSI-mounted file path given by environment — never inlined, never
 * logged, never emitted in tool output.
 *
 * Fail-closed contract:
 *   - signing requires PKI_ISSUER_ENABLED === 'true',
 *   - PKI_ISSUER_CA_CERT_FILE + PKI_ISSUER_CA_KEY_FILE must be readable,
 *   - PKI_ISSUER_EXPECTED_CA_SKI must match the CA's actual Subject Key
 *     Identifier or signing is refused (prevents re-issue off the wrong CA),
 *   - only leaf CSRs are signed: a CSR carrying basicConstraints CA:TRUE is
 *     rejected, and issued certs are forced to CA:FALSE + clientAuth EKU,
 *   - validity is capped at PKI_ISSUER_MAX_DAYS (default 825).
 */

import { execFile } from 'node:child_process';
import { createHash, X509Certificate } from 'node:crypto';
import { mkdtempSync, readFileSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { promisify } from 'node:util';

const execFileAsync = promisify(execFile);

export interface PkiIssuerConfig {
  enabled: boolean;
  caCertFile?: string;
  caKeyFile?: string;
  expectedCaSki?: string;
  maxDays: number;
}

export interface CaIdentity {
  subject: string;
  issuer: string;
  fingerprintSha256: string;
  ski?: string;
  notAfter?: string;
}

export interface IssuedCertificate {
  certificatePem: string;
  sha256: string;
  subject: string;
  issuer: string;
  notAfter: string;
  days: number;
  caSki: string;
}

const SKI_RE = /([0-9A-Fa-f]{2}(?::[0-9A-Fa-f]{2}){15,})/;

function openssl(args: string[]): Promise<{ stdout: string; stderr: string }> {
  return execFileAsync('openssl', args, { timeout: 30_000, maxBuffer: 4 * 1024 * 1024 })
    .then(({ stdout, stderr }) => ({ stdout: stdout.toString(), stderr: stderr.toString() }))
    .catch((err: unknown) => {
      const e = err as { stderr?: string; message?: string };
      throw new Error(`openssl ${args[0]} failed: ${(e.stderr || e.message || String(err)).slice(0, 500)}`);
    });
}

export function pkiIssuerConfig(): PkiIssuerConfig {
  const maxDays = parseInt(process.env['PKI_ISSUER_MAX_DAYS'] ?? '825', 10);
  return {
    enabled: process.env['PKI_ISSUER_ENABLED'] === 'true',
    caCertFile: process.env['PKI_ISSUER_CA_CERT_FILE'],
    caKeyFile: process.env['PKI_ISSUER_CA_KEY_FILE'],
    expectedCaSki: process.env['PKI_ISSUER_EXPECTED_CA_SKI'],
    maxDays: Number.isFinite(maxDays) && maxDays > 0 ? maxDays : 825,
  };
}

function requireCaFiles(cfg: PkiIssuerConfig): { caCertFile: string; caKeyFile: string } {
  if (!cfg.caCertFile || !cfg.caKeyFile) {
    throw new Error('PKI issuer CA material not configured: set PKI_ISSUER_CA_CERT_FILE and PKI_ISSUER_CA_KEY_FILE (Key Vault/CSI-mounted paths, never inline)');
  }
  return { caCertFile: cfg.caCertFile, caKeyFile: cfg.caKeyFile };
}

async function certSki(certFile: string): Promise<string | undefined> {
  const { stdout } = await openssl(['x509', '-in', certFile, '-noout', '-ext', 'subjectKeyIdentifier']);
  const match = stdout.match(SKI_RE);
  return match ? match[1].toUpperCase() : undefined;
}

export async function pkiGetIssuerIdentity(): Promise<{
  correlationId?: string;
  enabled: boolean;
  configured: boolean;
  ca?: CaIdentity;
  expectedCaSki?: string;
  skiMatches?: boolean;
}> {
  const cfg = pkiIssuerConfig();
  const base = { enabled: cfg.enabled, expectedCaSki: cfg.expectedCaSki };
  if (!cfg.caCertFile) return { ...base, configured: false };
  try {
    const pem = readFileSync(cfg.caCertFile, 'utf8');
    const cert = new X509Certificate(pem);
    const ski = await certSki(cfg.caCertFile).catch(() => undefined);
    const ca: CaIdentity = {
      subject: cert.subject,
      issuer: cert.issuer,
      fingerprintSha256: cert.fingerprint256,
      ski,
      notAfter: cert.validTo,
    };
    return {
      ...base,
      configured: Boolean(cfg.caKeyFile),
      ca,
      skiMatches: cfg.expectedCaSki && ski ? ski === cfg.expectedCaSki.toUpperCase() : undefined,
    };
  } catch {
    return { ...base, configured: false, ca: undefined };
  }
}

async function assertCaGuard(cfg: PkiIssuerConfig, caCertFile: string): Promise<string> {
  if (!cfg.expectedCaSki) {
    throw new Error('PKI_ISSUER_EXPECTED_CA_SKI is required for signing (fail-closed CA guard)');
  }
  const ski = await certSki(caCertFile);
  if (!ski) throw new Error('Unable to read CA Subject Key Identifier');
  if (ski !== cfg.expectedCaSki.toUpperCase()) {
    throw new Error(`CA SKI guard failed: CA SKI ${ski} != expected ${cfg.expectedCaSki.toUpperCase()}. Refusing to sign off a non-designated CA.`);
  }
  return ski;
}

const LEAF_EXTENSIONS = `[v3_leaf]
basicConstraints = critical, CA:FALSE
keyUsage = critical, digitalSignature, keyEncipherment
extendedKeyUsage = clientAuth
subjectKeyIdentifier = hash
`;

/**
 * Validate a PEM CSR and sign it off the configured CA. Fails closed on any
 * guard violation. Returns the public certificate only — never key material.
 */
export async function pkiIssueClientCertificate(
  csrPem: string,
  options: { days?: number; dryRun?: boolean } = {},
): Promise<{ dryRun: boolean; csrSubject?: string; csrValid?: boolean; issued?: IssuedCertificate }> {
  const cfg = pkiIssuerConfig();
  const { caCertFile, caKeyFile } = requireCaFiles(cfg);
  const days = options.days ?? 365;
  if (!Number.isInteger(days) || days < 1 || days > cfg.maxDays) {
    throw new Error(`days must be an integer between 1 and ${cfg.maxDays}`);
  }
  if (!csrPem.includes('BEGIN CERTIFICATE REQUEST')) {
    throw new Error('csrPem must contain a PEM-encoded certificate request');
  }

  const work = mkdtempSync(join(tmpdir(), 'pki-issue-'));
  try {
    const csrPath = join(work, 'leaf.csr');
    const extPath = join(work, 'leaf-ext.cnf');
    writeFileSync(csrPath, csrPem);
    writeFileSync(extPath, LEAF_EXTENSIONS);

    const verify = await openssl(['req', '-in', csrPath, '-noout', '-verify']);
    if (!/verify OK/i.test(verify.stdout)) {
      throw new Error('CSR self-signature verification failed');
    }
    const subjectOut = await openssl(['req', '-in', csrPath, '-noout', '-subject']);
    const csrSubject = subjectOut.stdout.trim();

    const text = await openssl(['req', '-in', csrPath, '-noout', '-text']);
    if (/CA\s*:\s*TRUE/i.test(text.stdout) || /Certificate Sign/i.test(text.stdout)) {
      throw new Error('Refusing to sign a CA certificate request — leaf client certificates only');
    }

    if (options.dryRun !== false) {
      return { dryRun: true, csrSubject, csrValid: true };
    }

    if (!cfg.enabled) {
      throw new Error('PKI issuer is disabled: set PKI_ISSUER_ENABLED=true to permit signing');
    }
    const caSki = await assertCaGuard(cfg, caCertFile);

    const certPath = join(work, 'leaf.crt');
    await openssl([
      'x509', '-req', '-in', csrPath,
      '-CA', caCertFile, '-CAkey', caKeyFile, '-CAcreateserial',
      '-days', String(days), '-sha256',
      '-extfile', extPath, '-extensions', 'v3_leaf',
      '-out', certPath,
    ]);

    await openssl(['verify', '-CAfile', caCertFile, certPath]);
    const certPem = readFileSync(certPath, 'utf8');
    const cert = new X509Certificate(certPem);
    return {
      dryRun: false,
      csrSubject,
      csrValid: true,
      issued: {
        certificatePem: certPem,
        sha256: createHash('sha256').update(certPem).digest('hex'),
        subject: cert.subject,
        issuer: cert.issuer,
        notAfter: cert.validTo,
        days,
        caSki,
      },
    };
  } finally {
    rmSync(work, { recursive: true, force: true });
  }
}
