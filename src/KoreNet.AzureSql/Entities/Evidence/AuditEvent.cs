namespace KoreNet.AzureSql.Entities.Evidence;

/// <summary>
/// An append-only audit event, hash-chained to its predecessor.
/// </summary>
/// <remarks>
/// <see cref="EntryHash"/> covers the event plus <see cref="PreviousHash"/>, so
/// removing or altering a record breaks every hash after it. An audit trail that
/// can be edited proves only what someone was last willing to say.
/// </remarks>
public sealed class AuditEvent
{
    public long EventPk { get; set; }

    /// <summary>Caller-supplied identity, unique. Makes a retried emit idempotent.</summary>
    public string EventId { get; set; } = null!;

    public string EventType { get; set; } = null!;
    public string EntityType { get; set; } = null!;
    public string EntityId { get; set; } = null!;
    public string Action { get; set; } = null!;

    /// <summary>Who or what acted. Not nullable — an unattributed event is not an audit record.</summary>
    public string Actor { get; set; } = null!;

    public string CorrelationId { get; set; } = null!;
    public string? Uetr { get; set; }
    public string? KoreId { get; set; }

    /// <summary>When the thing happened, as reported by the actor.</summary>
    public DateTimeOffset OccurredAt { get; set; }

    /// <summary>When this store received it. Set by the database.</summary>
    public DateTimeOffset RecordedAt { get; set; }

    public string? Detail { get; set; }

    /// <summary>Hash of the preceding event. Null only for the first.</summary>
    public string? PreviousHash { get; set; }

    /// <summary>SHA-256 over this event's fields and <see cref="PreviousHash"/>.</summary>
    public string EntryHash { get; set; } = null!;
}
