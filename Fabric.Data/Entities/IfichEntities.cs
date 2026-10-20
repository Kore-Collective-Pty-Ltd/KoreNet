using System.ComponentModel.DataAnnotations;
using System.ComponentModel.DataAnnotations.Schema;

namespace Fabric.Data.Entities;

/// <summary>
/// Generic durable state entry for IFICH.Module — replaces the static
/// ConcurrentDictionary stores in the IFICH services. Each record type is
/// stored as a JSON payload under (StoreName, EntryKey); queries go through
/// IfichStateIndexes or full-store scans (same semantics as the dictionaries
/// they replace).
/// </summary>
[Table("IfichStateEntries")]
public class IfichStateEntryEntity
{
    /// <summary>Logical store name, e.g. "guarantee", "evidence", "finality".</summary>
    [Required][MaxLength(64)]
    public string StoreName { get; set; } = string.Empty;

    /// <summary>Record key within the store (the former dictionary key).</summary>
    [Required][MaxLength(160)]
    public string EntryKey { get; set; } = string.Empty;

    public string PayloadJson { get; set; } = "{}";

    public DateTime CreatedAtUtc { get; set; }
    public DateTime UpdatedAtUtc { get; set; }
}

/// <summary>
/// Secondary index row mapping (StoreName, IndexName, IndexValue) → EntryKey.
/// Replaces the *ByKoreId / *ByParticipant dictionary indexes — a logical
/// "multi-value index" over IfichStateEntries.
/// </summary>
[Table("IfichStateIndexes")]
public class IfichStateIndexEntity
{
    [Required][MaxLength(64)]
    public string StoreName { get; set; } = string.Empty;

    [Required][MaxLength(64)]
    public string IndexName { get; set; } = string.Empty;

    [Required][MaxLength(160)]
    public string IndexValue { get; set; } = string.Empty;

    [Required][MaxLength(160)]
    public string EntryKey { get; set; } = string.Empty;
}

/// <summary>
/// Durable monotonic sequence counter — replaces the static long sequence
/// fields (_currentSequence, _guaranteeSequence, ...) which reset per pod.
/// Incremented under a row lock so values stay unique across replicas.
/// </summary>
[Table("IfichSequences")]
public class IfichSequenceEntity
{
    [Key][MaxLength(64)]
    public string SequenceName { get; set; } = string.Empty;

    public long Value { get; set; }
}
