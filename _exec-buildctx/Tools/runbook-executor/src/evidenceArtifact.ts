import { createHash } from 'node:crypto';
import { readFileSync, readdirSync } from 'node:fs';
import { join } from 'node:path';

/**
 * Shared sealed-evidence verification for in-process runbook verifiers.
 *
 * The contract matches genesisMasterSequenceRunbook / korechainGenesisResetRunbook:
 * callers supply a SHA-256 digest; the artifact is resolved under
 * KORENET_EVIDENCE_DIR as either `<digest>.json` or `<label>-<digest16>.json`,
 * re-hashed byte-exact, and parsed. A declared digest that does not match the
 * bytes is a tamper signal and fails closed by throwing.
 */

export type VerifiedEvidenceArtifact = {
  digest: string;
  path: string;
  sizeBytes: number;
  artifact: Record<string, unknown>;
};

export class EvidenceNotFoundError extends Error {}

export function evidenceDirectory(): string {
  const directory =
    process.env['KORENET_EVIDENCE_DIR'] ??
    process.env['KORENET_SOVEREIGN_EVIDENCE_DIR'] ??
    process.env['RUNBOOK_EVIDENCE_DIR'];
  if (!directory) {
    throw new Error(
      'an evidence directory is required to evaluate sealed evidence ' +
        '(KORENET_EVIDENCE_DIR / KORENET_SOVEREIGN_EVIDENCE_DIR / RUNBOOK_EVIDENCE_DIR)'
    );
  }
  return directory;
}

export function resolveEvidencePath(digest: string): string {
  const directory = evidenceDirectory();
  const literal = join(directory, `${digest}.json`);
  try {
    readFileSync(literal);
    return literal;
  } catch {
    const suffix = `-${digest.slice(0, 16)}.json`;
    const match = readdirSync(directory).find((name) => name.endsWith(suffix));
    if (!match) {
      throw new EvidenceNotFoundError(`no evidence file found for digest ${digest.slice(0, 16)}`);
    }
    return join(directory, match);
  }
}

export function normalizeEvidenceDigest(value: unknown, name: string): string {
  if (typeof value !== 'string' || !/^[a-fA-F0-9]{64}$/.test(value.trim())) {
    throw new Error(`${name} must be a 64-character hexadecimal SHA-256 digest`);
  }
  return value.trim().toLowerCase();
}

/**
 * Resolve, hash-check and parse a sealed evidence artifact.
 * Throws EvidenceNotFoundError when absent, Error on hash mismatch or
 * non-object JSON — both fail closed.
 */
export function verifyEvidenceArtifact(digest: string): VerifiedEvidenceArtifact {
  const path = resolveEvidencePath(digest);
  const buffer = readFileSync(path);
  const observed = createHash('sha256').update(buffer).digest('hex');
  if (observed !== digest) {
    throw new Error(
      `evidence hash mismatch for ${digest.slice(0, 16)}… — artifact bytes do not match declared digest`
    );
  }
  const artifact = JSON.parse(buffer.toString('utf8')) as unknown;
  if (typeof artifact !== 'object' || artifact === null || Array.isArray(artifact)) {
    throw new Error(`evidence artifact ${digest.slice(0, 16)}… is not a JSON object`);
  }
  return { digest, path, sizeBytes: buffer.length, artifact: artifact as Record<string, unknown> };
}

/**
 * An artifact attests a claim only when it carries the claim's own key set.
 * `verdict` / `status` / `outcome` values are compared case-insensitively.
 * Anything else is an attestation mismatch, never a silent pass.
 */
export function artifactAttests(
  artifact: Record<string, unknown>,
  claimKey: string,
  claimValue: string,
  verdictValues: readonly string[]
): boolean {
  const claimed = artifact[claimKey];
  if (claimed === undefined || claimed === null || String(claimed) !== claimValue) {
    return false;
  }
  const verdict =
    artifact['verdict'] ?? artifact['status'] ?? artifact['outcome'];
  if (typeof verdict !== 'string') {
    return false;
  }
  return verdictValues.some((value) => verdict.toUpperCase() === value);
}
