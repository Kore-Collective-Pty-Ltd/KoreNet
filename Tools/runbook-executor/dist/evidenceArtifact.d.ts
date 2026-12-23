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
export declare class EvidenceNotFoundError extends Error {
}
export declare function evidenceDirectory(): string;
export declare function resolveEvidencePath(digest: string): string;
export declare function normalizeEvidenceDigest(value: unknown, name: string): string;
/**
 * Resolve, hash-check and parse a sealed evidence artifact.
 * Throws EvidenceNotFoundError when absent, Error on hash mismatch or
 * non-object JSON — both fail closed.
 */
export declare function verifyEvidenceArtifact(digest: string): VerifiedEvidenceArtifact;
/**
 * An artifact attests a claim only when it carries the claim's own key set.
 * `verdict` / `status` / `outcome` values are compared case-insensitively.
 * Anything else is an attestation mismatch, never a silent pass.
 */
export declare function artifactAttests(artifact: Record<string, unknown>, claimKey: string, claimValue: string, verdictValues: readonly string[]): boolean;
//# sourceMappingURL=evidenceArtifact.d.ts.map