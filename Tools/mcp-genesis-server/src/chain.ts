import { createHash } from 'node:crypto';

/** SHA-256 hex over the UTF-8 bytes of `input`. */
export function sha256(input: string): string {
  return createHash('sha256').update(input, 'utf8').digest('hex');
}

/**
 * Canonical anchor content hash. MUST match the SQL genesis seed formula in
 * db/azure-sql/158_genesis.sql (byte-identical to the original PostgreSQL
 * formula): sha256(`${height}|${type}|${subject}|${payloadHash}|${prevHash}`).
 */
export function anchorContentHash(height: number | bigint, type: string, subject: string, payloadHash: string, prevHash: string): string {
  return sha256(`${height}|${type}|${subject}|${payloadHash}|${prevHash}`);
}

/** Block-0 seed values every deployment agrees on. */
export const GENESIS_SEED = (() => {
  const payloadHash = sha256('KORENET_GENESIS_BLOCK_07');
  const prevHash = sha256('');
  return {
    blockHeight: 0,
    anchorType: 'genesis',
    subjectRef: 'GENESIS_BLOCK_07',
    payloadHash,
    prevHash,
    contentHash: anchorContentHash(0, 'genesis', 'GENESIS_BLOCK_07', payloadHash, prevHash),
  };
})();
