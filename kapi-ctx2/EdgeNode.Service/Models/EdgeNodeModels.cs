namespace KoreNet.EdgeNode.Models;

public sealed record TransactionRelayRequest
{
    public required string TransactionId { get; init; }
    public required string SourceBank { get; init; }
    public required string DestinationBank { get; init; }
    public required decimal Amount { get; init; }
    public required string Currency { get; init; }
    public required string Uetr { get; init; }
    public required string Trn { get; init; }
    public string? Iso20022Message { get; init; }
    public string? SwiftMt103 { get; init; }
    public required DateTimeOffset Timestamp { get; init; }
    public Dictionary<string, string> Metadata { get; init; } = new();
}

public sealed record TransactionRelayResponse
{
    public required string TransactionId { get; init; }
    public required string Status { get; init; }
    public required string EdgeNodeId { get; init; }
    public required string BankCode { get; init; }
    public DateTimeOffset ProcessedAt { get; init; }
    public ComplianceResult? Compliance { get; init; }
    public string? CentralClusterAck { get; init; }
}

public sealed record ComplianceResult
{
    public required bool Passed { get; init; }
    public required string SarbStatus { get; init; }
    public required string PopiaStatus { get; init; }
    public required string AmlStatus { get; init; }
    public List<string> Flags { get; init; } = new();
    public required DateTimeOffset ValidatedAt { get; init; }
    public required string ValidatorNodeId { get; init; }
}

public sealed record EdgeNodeStatus
{
    public required string NodeId { get; init; }
    public required string BankCode { get; init; }
    public required string BankName { get; init; }
    public required string Region { get; init; }
    public required string Status { get; init; }
    public required DateTimeOffset LastHeartbeat { get; init; }
    public required TunnelStatus Tunnel { get; init; }
    public required NodeMetrics Metrics { get; init; }
    public required ComplianceStatus Compliance { get; init; }
}

public sealed record TunnelStatus
{
    public required string Type { get; init; }
    public required bool Connected { get; init; }
    public required double LatencyMs { get; init; }
    public required DateTimeOffset LastHandshake { get; init; }
    public required long BytesSent { get; init; }
    public required long BytesReceived { get; init; }
}

public sealed record NodeMetrics
{
    public required double CpuUsagePercent { get; init; }
    public required double MemoryUsagePercent { get; init; }
    public required long TransactionsProcessed { get; init; }
    public required long TransactionsFailed { get; init; }
    public required double AverageLatencyMs { get; init; }
    public required double CurrentTps { get; init; }
    public required DateTimeOffset CollectedAt { get; init; }
}

public sealed record ComplianceStatus
{
    public required bool SarbCompliant { get; init; }
    public required bool PopiaCompliant { get; init; }
    public required DateTimeOffset LastAuditAt { get; init; }
    public required int PendingReports { get; init; }
    public required DateTimeOffset NextReportDue { get; init; }
}

public sealed record HeartbeatMessage
{
    public required string NodeId { get; init; }
    public required string BankCode { get; init; }
    public required DateTimeOffset Timestamp { get; init; }
    public required string Version { get; init; }
    public required NodeMetrics Metrics { get; init; }
    public required ComplianceStatus Compliance { get; init; }
}

public sealed record DataSovereigntyAuditEntry
{
    public required string EntryId { get; init; }
    public required string Action { get; init; }
    public required string DataClassification { get; init; }
    public required string SourceRegion { get; init; }
    public string? DestinationRegion { get; init; }
    public required bool Allowed { get; init; }
    public string? BlockReason { get; init; }
    public required DateTimeOffset Timestamp { get; init; }
    public required string OperatorId { get; init; }
}
