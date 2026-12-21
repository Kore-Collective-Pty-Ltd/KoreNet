namespace KoreNet.EdgeNode.Configuration;

public sealed class BankConfiguration
{
    public required string Code { get; init; }
    public required string Name { get; init; }
    public required string SwiftBic { get; init; }
    public required string SarbLicense { get; init; }
    public required string Tier { get; init; }
}

public sealed class EdgeNodeConfiguration
{
    public required CentralClusterConfig CentralCluster { get; init; }
    public required TransactionRelayConfig TransactionRelay { get; init; }
    public required DataSovereigntyConfig DataSovereignty { get; init; }
}

public sealed class CentralClusterConfig
{
    public required string Endpoint { get; init; }
    public required string GrpcEndpoint { get; init; }
    public required string TunnelType { get; init; }
    public int HeartbeatIntervalSeconds { get; init; } = 30;
}

public sealed class TransactionRelayConfig
{
    public int MaxTpsPerBank { get; init; } = 10000;
    public int BatchSize { get; init; } = 100;
    public int RetryAttempts { get; init; } = 3;
    public int TimeoutMs { get; init; } = 5000;
    public bool Iso20022Enabled { get; init; } = true;
    public bool SwiftEnabled { get; init; } = true;
}

public sealed class DataSovereigntyConfig
{
    public bool EncryptionAtRest { get; init; } = true;
    public bool EncryptionInTransit { get; init; } = true;
    public int KeyRotationHours { get; init; } = 24;
    public string DataClassification { get; init; } = "confidential";
    public bool CrossBorderBlocked { get; init; } = true;
    public string DataResidency { get; init; } = "ZA";
}

public sealed class ComplianceConfiguration
{
    public bool SarbEnabled { get; init; } = true;
    public bool PopiaEnabled { get; init; } = true;
    public string DataResidency { get; init; } = "ZA";
    public int AuditRetentionDays { get; init; } = 1825;
    public bool RealTimeReporting { get; init; } = true;
    public string ReportingEndpoint { get; init; } = "https://reporting.sarb.gov.za/api/v2";
}
