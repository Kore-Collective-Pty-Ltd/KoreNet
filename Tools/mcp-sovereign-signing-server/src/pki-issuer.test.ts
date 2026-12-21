import { execFileSync } from 'node:child_process';
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { X509Certificate } from 'node:crypto';
import { pkiGetIssuerIdentity, pkiIssueClientCertificate, pkiIssuerConfig } from './pki-issuer';

const hasOpenssl = (() => {
  try {
    execFileSync('openssl', ['version'], { stdio: 'pipe' });
    return true;
  } catch {
    return false;
  }
})();

const describeOpenssl = hasOpenssl ? describe : describe.skip;

function sh(cmd: string, args: string[]): string {
  return execFileSync(cmd, args, { encoding: 'utf8' });
}

describeOpenssl('pki-issuer', () => {
  let work: string;
  let caCert: string;
  let caKey: string;
  let caSki: string;
  let leafKey: string;
  let leafCsr: string;
  let caCsr: string;
  const envBackup: Record<string, string | undefined> = {};
  const ENV_KEYS = [
    'PKI_ISSUER_ENABLED',
    'PKI_ISSUER_CA_CERT_FILE',
    'PKI_ISSUER_CA_KEY_FILE',
    'PKI_ISSUER_EXPECTED_CA_SKI',
    'PKI_ISSUER_MAX_DAYS',
  ];

  beforeAll(() => {
    for (const k of ENV_KEYS) envBackup[k] = process.env[k];
    work = mkdtempSync(join(tmpdir(), 'pki-issuer-test-'));
    caCert = join(work, 'ca.crt');
    caKey = join(work, 'ca.key');
    caCsr = join(work, 'ca.csr');
    leafKey = join(work, 'leaf.key');
    leafCsr = join(work, 'leaf.csr');

    sh('openssl', ['genrsa', '-out', caKey, '2048']);
    sh('openssl', [
      'req', '-new', '-x509', '-key', caKey, '-out', caCert, '-days', '30', '-sha256',
      '-subj', '/C=ZA/O=Kore Collective (Pty) Ltd/OU=Sovereign PKI/CN=Test mTLS CA',
      '-addext', 'basicConstraints=critical,CA:TRUE',
      '-addext', 'keyUsage=critical,keyCertSign,cRLSign',
      '-addext', 'subjectKeyIdentifier=hash',
    ]);
    const skiOut = sh('openssl', ['x509', '-in', caCert, '-noout', '-ext', 'subjectKeyIdentifier']);
    caSki = (skiOut.match(/[0-9A-Fa-f]{2}(?::[0-9A-Fa-f]{2}){15,}/) as RegExpMatchArray)[0].toUpperCase();

    sh('openssl', ['genrsa', '-out', leafKey, '2048']);
    sh('openssl', [
      'req', '-new', '-key', leafKey, '-out', leafCsr,
      '-subj', '/C=ZA/O=Kore Collective Pty Ltd/OU=KoreNet Service Agents/CN=unit-test@korenet.cloud',
    ]);
    const caCsrPath = join(work, 'ca-request.csr');
    sh('openssl', [
      'req', '-new', '-key', caKey, '-out', caCsrPath,
      '-subj', '/C=ZA/O=Kore Collective (Pty) Ltd/OU=Sovereign PKI/CN=Test mTLS CA CA:TRUE',
    ]);
    caCsr = execFileSync('cat', [caCsrPath], { encoding: 'utf8' });
  });

  afterAll(() => {
    for (const k of ENV_KEYS) {
      if (envBackup[k] === undefined) delete process.env[k];
      else process.env[k] = envBackup[k];
    }
    rmSync(work, { recursive: true, force: true });
  });

  function setIssuerEnv(overrides: Partial<Record<(typeof ENV_KEYS)[number], string>> = {}) {
    process.env['PKI_ISSUER_ENABLED'] = 'true';
    process.env['PKI_ISSUER_CA_CERT_FILE'] = caCert;
    process.env['PKI_ISSUER_CA_KEY_FILE'] = caKey;
    process.env['PKI_ISSUER_EXPECTED_CA_SKI'] = caSki;
    for (const [k, v] of Object.entries(overrides)) {
      if (v === undefined) delete process.env[k];
      else process.env[k] = v;
    }
  }

  test('config reports disabled by default', () => {
    delete process.env['PKI_ISSUER_ENABLED'];
    expect(pkiIssuerConfig().enabled).toBe(false);
  });

  test('getIssuerIdentity returns CA subject, SKI and fingerprint without key material', async () => {
    setIssuerEnv();
    const id = await pkiGetIssuerIdentity();
    expect(id.configured).toBe(true);
    expect(id.enabled).toBe(true);
    expect(id.ca?.subject).toContain('Test mTLS CA');
    expect(id.ca?.ski?.toUpperCase()).toBe(caSki);
    expect(id.skiMatches).toBe(true);
    expect(JSON.stringify(id)).not.toContain('PRIVATE KEY');
  });

  test('dry-run validates a leaf CSR without signing', async () => {
    setIssuerEnv();
    const csr = execFileSync('cat', [leafCsr], { encoding: 'utf8' });
    const result = await pkiIssueClientCertificate(csr, { dryRun: true });
    expect(result.dryRun).toBe(true);
    expect(result.csrValid).toBe(true);
    expect(result.csrSubject).toContain('unit-test@korenet.cloud');
    expect(result.issued).toBeUndefined();
  });

  test('issues a verifiable client certificate when enabled', async () => {
    setIssuerEnv();
    const csr = execFileSync('cat', [leafCsr], { encoding: 'utf8' });
    const result = await pkiIssueClientCertificate(csr, { days: 30, dryRun: false });
    expect(result.dryRun).toBe(false);
    const issued = result.issued!;
    expect(issued.subject).toContain('unit-test@korenet.cloud');
    expect(issued.caSki).toBe(caSki);
    const cert = new X509Certificate(issued.certificatePem);
    const ca = new X509Certificate(execFileSync('cat', [caCert], { encoding: 'utf8' }));
    expect(cert.verify(ca.publicKey)).toBe(true);
    // Issued cert must chain to the test CA.
    writeFileSync(join(work, 'issued.crt'), issued.certificatePem);
    const verify = sh('openssl', ['verify', '-CAfile', caCert, join(work, 'issued.crt')]);
    expect(verify).toContain('OK');
    const ext = sh('openssl', ['x509', '-in', join(work, 'issued.crt'), '-noout', '-ext', 'extendedKeyUsage,basicConstraints']);
    expect(ext).toContain('TLS Web Client Authentication');
    expect(ext).toContain('CA:FALSE');
  });

  test('refuses to sign when PKI_ISSUER_ENABLED is not true', async () => {
    setIssuerEnv({ PKI_ISSUER_ENABLED: 'false' });
    const csr = execFileSync('cat', [leafCsr], { encoding: 'utf8' });
    await expect(pkiIssueClientCertificate(csr, { dryRun: false })).rejects.toThrow(/disabled/);
  });

  test('refuses to sign when the CA SKI guard mismatches', async () => {
    setIssuerEnv({ PKI_ISSUER_EXPECTED_CA_SKI: '00:11:22:33:44:55:66:77:88:99:AA:BB:CC:DD:EE:FF:00:11:22:33' });
    const csr = execFileSync('cat', [leafCsr], { encoding: 'utf8' });
    await expect(pkiIssueClientCertificate(csr, { dryRun: false })).rejects.toThrow(/SKI guard failed/);
  });

  test('rejects a CA:TRUE certificate request', async () => {
    setIssuerEnv();
    await expect(pkiIssueClientCertificate(caCsr, { dryRun: true })).rejects.toThrow(/CA certificate request/);
  });

  test('rejects malformed CSR input', async () => {
    setIssuerEnv();
    await expect(pkiIssueClientCertificate('not a pem', { dryRun: true })).rejects.toThrow(/PEM-encoded/);
  });

  test('caps validity at PKI_ISSUER_MAX_DAYS', async () => {
    setIssuerEnv({ PKI_ISSUER_MAX_DAYS: '30' });
    const csr = execFileSync('cat', [leafCsr], { encoding: 'utf8' });
    await expect(pkiIssueClientCertificate(csr, { days: 365, dryRun: true })).rejects.toThrow(/between 1 and 30/);
  });
});
