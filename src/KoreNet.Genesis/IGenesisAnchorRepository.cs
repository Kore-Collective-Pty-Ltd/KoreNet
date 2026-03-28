using KoreNet.Genesis.Models;

namespace KoreNet.Genesis;

/// <summary>
/// Repository interface for Genesis Anchor persistence.
/// INSERT-only operations - no updates or deletes allowed (append-only).
/// Version: 7777.7.7 - Phase 1 Genesis Anchoring
/// </summary>
public interface IGenesisAnchorRepository
{
    /// <summary>
    /// Inserts a new anchor record. This is the only write operation allowed.
    /// </summary>
    Task InsertAnchorAsync(GenesisAnchorRecord anchor, CancellationToken ct = default);

    /// <summary>
    /// Gets the current (most recent ANCHORED) epoch.
    /// </summary>
    Task<GenesisAnchorRecord?> GetCurrentEpochAsync(CancellationToken ct = default);

    /// <summary>
    /// Gets an epoch by its ID.
    /// </summary>
    Task<GenesisAnchorRecord?> GetEpochByIdAsync(string epochId, CancellationToken ct = default);

    /// <summary>
    /// Gets the epoch history (most recent first).
    /// </summary>
    Task<List<GenesisAnchorRecord>> GetEpochHistoryAsync(int limit = 100, CancellationToken ct = default);

    /// <summary>
    /// Marks an epoch as superseded (state change only, no deletion).
    /// </summary>
    Task MarkEpochSupersededAsync(string epochId, CancellationToken ct = default);

    /// <summary>
    /// Updates the state and seal fields of an epoch record.
    /// Used for ANCHORED → VERIFIED and VERIFIED → SEALED transitions.
    /// </summary>
    Task UpdateEpochStateAsync(GenesisAnchorRecord anchor, CancellationToken ct = default);

    /// <summary>
    /// Inserts an audit log entry.
    /// </summary>
    Task InsertAuditLogAsync(GenesisAuditLogEntry entry, CancellationToken ct = default);
}

/// <summary>
/// Audit log entry for genesis operations.
/// </summary>
public class GenesisAuditLogEntry
{
    public long Id { get; set; }
    public string AuditId { get; set; } = string.Empty;
    public string EpochId { get; set; } = string.Empty;
    public string OperationType { get; set; } = string.Empty;
    public string OperatorId { get; set; } = string.Empty;
    public DateTime TimestampUtc { get; set; } = DateTime.UtcNow;
    public string Details { get; set; } = string.Empty;
    public string Hash { get; set; } = string.Empty;
    public string? PreviousAuditHash { get; set; }
}
