using KoreNet.Forensics.Enums;
using KoreNet.Forensics.Models;

namespace KoreNet.Forensics.Services;

/// <summary>
/// Service interface for the append-only forensic ledger.
/// Entries cannot be modified or deleted once created.
/// </summary>
public interface IForensicLedgerService
{
    /// <summary>
    /// Creates a new entry in the append-only ledger.
    /// </summary>
    Task<CreateLedgerEntryResult> CreateEntryAsync(CreateLedgerEntryRequest request, CancellationToken ct = default);

    /// <summary>
    /// Gets an entry by ID.
    /// </summary>
    Task<ForensicLedgerEntry?> GetEntryAsync(string entryId, CancellationToken ct = default);

    /// <summary>
    /// Gets all entries for a transaction.
    /// </summary>
    Task<List<ForensicLedgerEntry>> GetEntriesForTransactionAsync(string transactionId, CancellationToken ct = default);

    /// <summary>
    /// Gets all entries for a vault.
    /// </summary>
    Task<List<ForensicLedgerEntry>> GetEntriesForVaultAsync(string vaultId, CancellationToken ct = default);

    /// <summary>
    /// Gets all entries for an anomaly.
    /// </summary>
    Task<List<ForensicLedgerEntry>> GetEntriesForAnomalyAsync(string anomalyId, CancellationToken ct = default);

    /// <summary>
    /// Gets entries within a time range.
    /// </summary>
    Task<List<ForensicLedgerEntry>> GetEntriesByTimeRangeAsync(DateTime startUtc, DateTime endUtc, CancellationToken ct = default);

    /// <summary>
    /// Verifies the integrity of the ledger chain.
    /// </summary>
    Task<bool> VerifyLedgerIntegrityAsync(CancellationToken ct = default);

    /// <summary>
    /// Gets the latest entry hash for chain linking.
    /// </summary>
    Task<string?> GetLatestEntryHashAsync(CancellationToken ct = default);
}

/// <summary>
/// Service interface for generating evidence bundles.
/// Generates forensics-report.pdf, event-timeline.json, and hash-proof.txt.
/// </summary>
public interface IEvidenceBundleGeneratorService
{
    /// <summary>
    /// Generates a complete evidence bundle.
    /// </summary>
    Task<GenerateEvidenceBundleResult> GenerateBundleAsync(GenerateEvidenceBundleRequest request, CancellationToken ct = default);

    /// <summary>
    /// Gets an evidence bundle by ID.
    /// </summary>
    Task<EvidenceBundle?> GetBundleAsync(string bundleId, CancellationToken ct = default);

    /// <summary>
    /// Gets all bundles for a case.
    /// </summary>
    Task<List<EvidenceBundle>> GetBundlesForCaseAsync(string caseId, CancellationToken ct = default);

    /// <summary>
    /// Gets all bundles for an anomaly.
    /// </summary>
    Task<List<EvidenceBundle>> GetBundlesForAnomalyAsync(string anomalyId, CancellationToken ct = default);

    /// <summary>
    /// Seals an evidence bundle (makes it immutable).
    /// </summary>
    Task<bool> SealBundleAsync(string bundleId, string sealedBy, CancellationToken ct = default);

    /// <summary>
    /// Generates the forensics-report.pdf component.
    /// </summary>
    Task<byte[]> GenerateForensicsReportPdfAsync(ForensicsReport report, CancellationToken ct = default);

    /// <summary>
    /// Generates the event-timeline.json component.
    /// </summary>
    Task<byte[]> GenerateEventTimelineJsonAsync(EventTimeline timeline, CancellationToken ct = default);

    /// <summary>
    /// Generates the hash-proof.txt component.
    /// </summary>
    Task<byte[]> GenerateHashProofTxtAsync(HashProofDocument document, CancellationToken ct = default);
}

/// <summary>
/// Service interface for Merkle tree hash proofs.
/// </summary>
public interface IMerkleProofService
{
    /// <summary>
    /// Computes the Merkle root for a set of entries.
    /// </summary>
    Task<string> ComputeMerkleRootAsync(List<ForensicLedgerEntry> entries, CancellationToken ct = default);

    /// <summary>
    /// Generates a Merkle proof for a specific entry.
    /// </summary>
    Task<HashProof> GenerateMerkleProofAsync(string entryId, List<ForensicLedgerEntry> entries, CancellationToken ct = default);

    /// <summary>
    /// Verifies a Merkle proof.
    /// </summary>
    Task<bool> VerifyMerkleProofAsync(HashProof proof, string merkleRoot, CancellationToken ct = default);

    /// <summary>
    /// Computes a hash for an entry.
    /// </summary>
    string ComputeEntryHash(ForensicLedgerEntry entry);

    /// <summary>
    /// Computes a chain hash linking to previous entry.
    /// </summary>
    string ComputeChainHash(ForensicLedgerEntry entry, string previousHash);
}

/// <summary>
/// Repository interface for forensic ledger entries.
/// </summary>
public interface IForensicLedgerRepository
{
    Task InsertEntryAsync(ForensicLedgerEntry entry, CancellationToken ct = default);
    Task<ForensicLedgerEntry?> GetEntryByIdAsync(string entryId, CancellationToken ct = default);
    Task<List<ForensicLedgerEntry>> GetEntriesForTransactionAsync(string transactionId, CancellationToken ct = default);
    Task<List<ForensicLedgerEntry>> GetEntriesForVaultAsync(string vaultId, CancellationToken ct = default);
    Task<List<ForensicLedgerEntry>> GetEntriesForAnomalyAsync(string anomalyId, CancellationToken ct = default);
    Task<List<ForensicLedgerEntry>> GetEntriesByTimeRangeAsync(DateTime startUtc, DateTime endUtc, CancellationToken ct = default);
    Task<ForensicLedgerEntry?> GetLatestEntryAsync(CancellationToken ct = default);
    Task<List<ForensicLedgerEntry>> GetAllEntriesAsync(CancellationToken ct = default);
}

/// <summary>
/// Repository interface for evidence bundles.
/// </summary>
public interface IEvidenceBundleRepository
{
    Task InsertBundleAsync(EvidenceBundle bundle, CancellationToken ct = default);
    Task UpdateBundleAsync(EvidenceBundle bundle, CancellationToken ct = default);
    Task<EvidenceBundle?> GetBundleByIdAsync(string bundleId, CancellationToken ct = default);
    Task<List<EvidenceBundle>> GetBundlesForCaseAsync(string caseId, CancellationToken ct = default);
    Task<List<EvidenceBundle>> GetBundlesForAnomalyAsync(string anomalyId, CancellationToken ct = default);
}
