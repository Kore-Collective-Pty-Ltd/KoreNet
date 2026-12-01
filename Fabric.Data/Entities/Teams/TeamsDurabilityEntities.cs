namespace Fabric.Data.Entities.Teams
{
    /// <summary>
    /// Durable outbox row mirroring each <see cref="TeamsAuditLogEntity"/> insert so
    /// approval notifications can be retried against Service Bus / the Teams webhook
    /// after the audit write commits. Migrated from KoreNet.Teams' private context —
    /// fluent mapping lives in <c>TeamsApprovalOutboxEntryConfiguration</c> because the
    /// table shares its primary key with the audit row (1:1, no new key generated).
    /// </summary>
    public sealed class TeamsApprovalOutboxEntry
    {
        public Guid Id { get; set; }
        public Guid CorrelationId { get; set; }
        public string EventType { get; set; } = "";
        public bool IsError { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime NextAttemptAt { get; set; }
        public bool BusDelivered { get; set; }
        public bool TeamsDelivered { get; set; }
        public int Attempts { get; set; }
        public string? LastError { get; set; }
    }

    /// <summary>
    /// Single-use adaptive-card nonce (SHA-256 of the card nonce). The raw table was
    /// previously maintained by PostgreSQL-only SQL in KoreNet.Teams; it is now a
    /// first-class entity so the schema travels with the shared context.
    /// </summary>
    public sealed class TeamsCardNonceEntity
    {
        public string NonceSha256 { get; set; } = "";
        public DateTime ExpiresAt { get; set; }
    }
}
