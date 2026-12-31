import { createHash } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { isAbsolute } from 'node:path';
import { TextDecoder } from 'node:util';

export interface VerifiedAuthorityRegistrySource {
  value: string;
  sha256: string;
}

/**
 * Reader for the explicitly enabled authority-convergence overlay.
 * Mirrors the signer's pinned UTF-8 registry contract. Never falls back to
 * the legacy inline registry: a missing pin/file or a changed projection is
 * a readiness and execution failure. The existing envelope parser continues
 * to validate entries and roles; this module grants no authority.
 */
export function readAuthorityRegistrySource(
  env: NodeJS.ProcessEnv = process.env,
): VerifiedAuthorityRegistrySource {
  const registryPath = env.KORENET_TRUSTED_AUTHORITY_REGISTRY_FILE;
  const expected = env.KORENET_AUTHORITY_REGISTRY_SHA256;
  if (!registryPath || !isAbsolute(registryPath) || !expected || !/^[a-f0-9]{64}$/.test(expected)) {
    throw new Error('AUTHORITY_REGISTRY_SOURCE_NOT_CONFIGURED');
  }

  let bytes: Buffer;
  try {
    // Whole-directory mount: re-read every time; no cached or fallback value.
    bytes = readFileSync(registryPath);
  } catch {
    throw new Error('AUTHORITY_REGISTRY_SOURCE_UNAVAILABLE');
  }
  const sha256 = createHash('sha256').update(bytes).digest('hex');
  if (sha256 !== expected) {
    throw new Error('AUTHORITY_REGISTRY_REVISION_MISMATCH');
  }

  let value: string;
  try {
    // Preserve the exact valid UTF-8 text (including any BOM) that was hashed.
    value = new TextDecoder('utf-8', { fatal: true, ignoreBOM: true }).decode(bytes);
    const parsed: unknown = JSON.parse(value);
    if (!Array.isArray(parsed) || parsed.length === 0) throw new Error('Invalid registry shape');
  } catch {
    // Never expose registry content through a parser or filesystem error.
    throw new Error('AUTHORITY_REGISTRY_SOURCE_INVALID');
  }
  return { value, sha256 };
}
