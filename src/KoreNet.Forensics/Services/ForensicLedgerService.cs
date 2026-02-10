using System.Security.Cryptography;
using System.Text;
using Microsoft.Extensions.Logging;
using KoreNet.Forensics.Enums;
using KoreNet.Forensics.Models;

namespace KoreNet.Forensics.Services;

/// <summary>
/// Service for the append-only forensic ledger.
/// Once entries are created, they cannot be modified or deleted.
/// Language is neutral and regulator-safe.
/// </summary>
public class ForensicLedgerService : IForensicLedgerService
{
    private readonly ILogger<ForensicLedgerService> _logger;
    private readonly IForensicLedgerRepository _repository;
    private readonly IMerkleProofService _merkleService;
    private readonly object _appendLock = new();

    public ForensicLedgerService(
        ILogger<ForensicLedgerService> logger,
        IForensicLedgerRepository repository,
        IMerkleProofService merkleService)
    {
        _logger = logger;
        _repository = repository;
        _merkleService = merkleService;
    }

    public async Task<CreateLedgerEntryResult> CreateEntryAsync(
        CreateLedgerEntryRequest request,
        CancellationToken ct = default)
    {
        var result = new CreateLedgerEntryResult();

        try
        {
            lock (_appendLock)
            {
                var entryId = GenerateEntryId();
                var lickTimestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();

                var previousHash = GetLatestEntryHashAsync(ct).GetAwaiter().GetResult();

                var entry = new ForensicLedgerEntry
                {
                    EntryId = entryId,
                    EpochId = request.EpochId,
                    TransactionId = request.TransactionId,
                    VaultId = request.VaultId,
                    KoreId = request.KoreId,
                    AnomalyId = request.AnomalyId,
                    EventType = request.EventType,
                    Severity = request.Severity,
                    Description = SanitizeDescription(request.Description),
                    ExpectedState = request.ExpectedState,
                    ActualState = request.ActualState,
                    ExpectedValue = request.ExpectedValue,
                    ActualValue = request.ActualValue,
                    Currency = request.Currency,
                    EventTimestampUtc = request.EventTimestampUtc ?? DateTime.UtcNow,
                    RecordedAtUtc = DateTime.UtcNow,
                    RecordedBy = request.RecordedBy,
                    PreviousEntryHash = previousHash,
                    LickTimestamp = lickTimestamp,
                    LickSignature = lickTimestamp.ToString(),
                    Metadata = request.Metadata ?? new Dictionary<string, string>(),
                    Evidence = request.Evidence ?? new Dictionary<string, string>()
                };

                entry.EntryHash = _merkleService.ComputeChainHash(entry, previousHash ?? "GENESIS");

                _repository.InsertEntryAsync(entry, ct).GetAwaiter().GetResult();

                result.Success = true;
                result.EntryId = entryId;
                result.EntryHash = entry.EntryHash;

                _logger.LogInformation(
                    "FORENSIC_LEDGER: Created entry {EntryId} for {EventType}, hash {EntryHash}",
                    entryId, request.EventType, entry.EntryHash);
            }

            return result;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "FORENSIC_LEDGER: Failed to create entry");

            result.Success = false;
            result.ErrorCode = "ENTRY_CREATION_FAILED";
            result.ErrorMessage = ex.Message;
            return result;
        }
    }

    public async Task<ForensicLedgerEntry?> GetEntryAsync(string entryId, CancellationToken ct = default)
    {
        return await _repository.GetEntryByIdAsync(entryId, ct);
    }

    public async Task<List<ForensicLedgerEntry>> GetEntriesForTransactionAsync(
        string transactionId,
        CancellationToken ct = default)
    {
        return await _repository.GetEntriesForTransactionAsync(transactionId, ct);
    }

    public async Task<List<ForensicLedgerEntry>> GetEntriesForVaultAsync(
        string vaultId,
        CancellationToken ct = default)
    {
        return await _repository.GetEntriesForVaultAsync(vaultId, ct);
    }

    public async Task<List<ForensicLedgerEntry>> GetEntriesForAnomalyAsync(
        string anomalyId,
        CancellationToken ct = default)
    {
        return await _repository.GetEntriesForAnomalyAsync(anomalyId, ct);
    }

    public async Task<List<ForensicLedgerEntry>> GetEntriesByTimeRangeAsync(
        DateTime startUtc,
        DateTime endUtc,
        CancellationToken ct = default)
    {
        return await _repository.GetEntriesByTimeRangeAsync(startUtc, endUtc, ct);
    }

    public async Task<bool> VerifyLedgerIntegrityAsync(CancellationToken ct = default)
    {
        try
        {
            var entries = await _repository.GetAllEntriesAsync(ct);
            if (entries.Count == 0)
            {
                return true;
            }

            entries = entries.OrderBy(e => e.RecordedAtUtc).ToList();

            string? previousHash = null;
            foreach (var entry in entries)
            {
                var expectedHash = _merkleService.ComputeChainHash(entry, previousHash ?? "GENESIS");
                if (entry.EntryHash != expectedHash)
                {
                    _logger.LogWarning(
                        "FORENSIC_LEDGER: Integrity check failed at entry {EntryId}, expected {Expected}, got {Actual}",
                        entry.EntryId, expectedHash, entry.EntryHash);
                    return false;
                }

                if (entry.PreviousEntryHash != previousHash)
                {
                    _logger.LogWarning(
                        "FORENSIC_LEDGER: Chain link broken at entry {EntryId}",
                        entry.EntryId);
                    return false;
                }

                previousHash = entry.EntryHash;
            }

            _logger.LogInformation("FORENSIC_LEDGER: Integrity check passed for {Count} entries", entries.Count);
            return true;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "FORENSIC_LEDGER: Integrity check failed with exception");
            return false;
        }
    }

    public async Task<string?> GetLatestEntryHashAsync(CancellationToken ct = default)
    {
        var latestEntry = await _repository.GetLatestEntryAsync(ct);
        return latestEntry?.EntryHash;
    }

    private string GenerateEntryId()
    {
        var timestamp = DateTime.UtcNow.ToString("yyyyMMddHHmmss");
        var random = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..8].ToUpper();
        return $"FLE-{timestamp}-{random}";
    }

    private string SanitizeDescription(string description)
    {
        if (string.IsNullOrEmpty(description))
        {
            return description;
        }

        var sanitized = description
            .Replace("fraud", "anomaly")
            .Replace("Fraud", "Anomaly")
            .Replace("FRAUD", "ANOMALY")
            .Replace("theft", "unauthorized movement")
            .Replace("Theft", "Unauthorized movement")
            .Replace("THEFT", "UNAUTHORIZED MOVEMENT")
            .Replace("steal", "move without authorization")
            .Replace("Steal", "Move without authorization")
            .Replace("stolen", "moved without authorization")
            .Replace("Stolen", "Moved without authorization")
            .Replace("criminal", "irregular")
            .Replace("Criminal", "Irregular")
            .Replace("illegal", "non-compliant")
            .Replace("Illegal", "Non-compliant");

        return sanitized;
    }
}

/// <summary>
/// Service for Merkle tree hash proofs.
/// </summary>
public class MerkleProofService : IMerkleProofService
{
    private readonly ILogger<MerkleProofService> _logger;

    public MerkleProofService(ILogger<MerkleProofService> logger)
    {
        _logger = logger;
    }

    public async Task<string> ComputeMerkleRootAsync(
        List<ForensicLedgerEntry> entries,
        CancellationToken ct = default)
    {
        if (entries.Count == 0)
        {
            return ComputeHash("EMPTY_MERKLE_ROOT");
        }

        var hashes = entries.Select(e => e.EntryHash).ToList();

        while (hashes.Count > 1)
        {
            var newHashes = new List<string>();

            for (int i = 0; i < hashes.Count; i += 2)
            {
                if (i + 1 < hashes.Count)
                {
                    newHashes.Add(ComputeHash(hashes[i] + hashes[i + 1]));
                }
                else
                {
                    newHashes.Add(ComputeHash(hashes[i] + hashes[i]));
                }
            }

            hashes = newHashes;
        }

        return hashes[0];
    }

    public async Task<HashProof> GenerateMerkleProofAsync(
        string entryId,
        List<ForensicLedgerEntry> entries,
        CancellationToken ct = default)
    {
        var entry = entries.FirstOrDefault(e => e.EntryId == entryId);
        if (entry == null)
        {
            throw new InvalidOperationException($"Entry {entryId} not found");
        }

        var proofPath = new List<string>();
        var hashes = entries.Select(e => e.EntryHash).ToList();
        var index = entries.FindIndex(e => e.EntryId == entryId);

        while (hashes.Count > 1)
        {
            var newHashes = new List<string>();
            var newIndex = index / 2;

            for (int i = 0; i < hashes.Count; i += 2)
            {
                if (i + 1 < hashes.Count)
                {
                    if (i == index || i + 1 == index)
                    {
                        var siblingIndex = (i == index) ? i + 1 : i;
                        proofPath.Add(hashes[siblingIndex]);
                    }
                    newHashes.Add(ComputeHash(hashes[i] + hashes[i + 1]));
                }
                else
                {
                    if (i == index)
                    {
                        proofPath.Add(hashes[i]);
                    }
                    newHashes.Add(ComputeHash(hashes[i] + hashes[i]));
                }
            }

            hashes = newHashes;
            index = newIndex;
        }

        return new HashProof
        {
            ProofId = $"MP-{new Guid(RandomNumberGenerator.GetBytes(16)):N}"[..16].ToUpper(),
            ProofType = HashProofType.MerkleRoot,
            TargetId = entryId,
            TargetType = "ForensicLedgerEntry",
            Hash = entry.EntryHash,
            CreatedAtUtc = DateTime.UtcNow,
            Algorithm = "SHA256",
            MerkleProofPath = proofPath
        };
    }

    public async Task<bool> VerifyMerkleProofAsync(
        HashProof proof,
        string merkleRoot,
        CancellationToken ct = default)
    {
        var currentHash = proof.Hash;

        foreach (var siblingHash in proof.MerkleProofPath)
        {
            currentHash = ComputeHash(currentHash + siblingHash);
        }

        return currentHash == merkleRoot;
    }

    public string ComputeEntryHash(ForensicLedgerEntry entry)
    {
        var data = $"{entry.EntryId}:{entry.EpochId}:{entry.TransactionId}:{entry.VaultId}:" +
                   $"{entry.EventType}:{entry.Description}:{entry.EventTimestampUtc:O}:{entry.LickTimestamp}";
        return ComputeHash(data);
    }

    public string ComputeChainHash(ForensicLedgerEntry entry, string previousHash)
    {
        var entryHash = ComputeEntryHash(entry);
        return ComputeHash($"{previousHash}:{entryHash}");
    }

    private string ComputeHash(string data)
    {
        using var sha256 = SHA256.Create();
        var bytes = Encoding.UTF8.GetBytes(data);
        var hash = sha256.ComputeHash(bytes);
        return Convert.ToHexString(hash).ToLowerInvariant();
    }
}
