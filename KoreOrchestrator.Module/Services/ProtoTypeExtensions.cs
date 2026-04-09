namespace Fabric.Data.Protos.Omniversal;

// Partial class extensions to add convenience properties to proto-generated types

public sealed partial class SettlementOrderRequest
{
    // Aliases for proto fields
    public string BeneficiaryBic { get => BeneficiaryBankBic; set => BeneficiaryBankBic = value; }
    public string OrderingAccount { get => OriginatorAccount; set => OriginatorAccount = value; }
    
    // Additional properties not in proto
    public string OrderingBic { get; set; } = "";
    public string OrderingIban { get; set; } = "";
    public string BeneficiaryIban { get; set; } = "";
    public string BeneficiaryRoutingNumber { get; set; } = "";
    public string BeneficiaryBranchCode { get; set; } = "";
    public string BeneficiaryCountry { get; set; } = "";
    public string RemittanceInfo { get; set; } = "";
}

public sealed partial class SettlementOrderResponse
{
    // Additional properties not in proto
    public bool Success { get; set; }
    public string SettlementStatus { get; set; } = "";
    public string BankReference { get; set; } = "";
    public string Rail { get; set; } = "";
}

public sealed partial class RouterDecisionRequest
{
    // Additional properties not in proto
    public string Source { get; set; } = "";
    public string Destination { get; set; } = "";
    public string Currency { get; set; } = "";
    public string TransactionType { get; set; } = "";
}

public sealed partial class RouterDecisionResponse
{
    // Additional properties not in proto
    public string RouteId { get; set; } = "";
    public string Status { get; set; } = "";
    public string SelectedRoute { get; set; } = "";
    public decimal EstimatedCost { get; set; }
    public string EstimatedTime { get; set; } = "";
}

public sealed partial class KIPResyncResponse
{
    // Additional properties not in proto
    public string FinalPackPdfPath { get; set; } = "";
    public string ReportPackPath { get; set; } = "";
}

public sealed partial class ReportPackRequest
{
    // Additional properties not in proto
    public string CorrelationId { get; set; } = "";
    public string ReportType { get; set; } = "";
    public bool IncludeCompliance { get; set; }
    public bool IncludeNotarization { get; set; }
    // IncludeDigitalNotarization already exists in proto
}

public sealed partial class ReportRequest
{
    // Additional properties not in proto  
    public string ReportId { get; set; } = "";
    public string ReportType { get; set; } = "";
    public string Format { get; set; } = "PDF";
    public DateTime PeriodStart { get; set; } = DateTime.UtcNow.AddDays(-30);
    public DateTime PeriodEnd { get; set; } = DateTime.UtcNow;
}

public sealed partial class PasaRailCrossingStatus
{
    // Additional properties not in proto
    public string CrossingId { get; set; } = "";
    public string Direction { get; set; } = "";
    public string RailType { get; set; } = "";
    public long CrossingTimestamp { get; set; } = 0;
}

public sealed partial class ULLBroadcastRequest
{
    // Additional properties not in proto
    public string OperationId { get; set; } = "";
    public string TreasuryId { get; set; } = "";
}

public sealed partial class ULLBroadcastResponse
{
    // Additional result properties
    public string Status { get; set; } = "";
    public string Duration { get; set; } = "";
    public int TotalTargets { get; set; }
    public List<object> TargetResults { get; set; } = new();
}
