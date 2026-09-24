namespace KoreNet.Sentinel.Worker.Models;

public enum ConvergenceStage
{
    INITIATED = 0,
    ACK_RECEIVED = 1,
    POSTED = 2,
    SPENDABLE = 3,
    DESTINATION_CREDITED = 4
}

public class ConvergenceTransaction
{
    public Guid KoreId { get; set; }
    public string CorrelationId { get; set; } = string.Empty;
    public string SwiftBic { get; set; } = string.Empty;
    public string Country { get; set; } = string.Empty;
    public ConvergenceStage CurrentStage { get; set; }
    public DateTime StageEnteredAt { get; set; }
    public DateTime LastStageChangeAt { get; set; }
    public string? HoldReason { get; set; }
    public DateTime? HoldStartedAt { get; set; }
    public string? CurrentCustodyHop { get; set; }
    public string DestinationAccount { get; set; } = string.Empty;
    public string DestinationBank { get; set; } = string.Empty;
    public string BeneficiaryName { get; set; } = string.Empty;
    public string BeneficiaryAccount { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public bool IsSpendable { get; set; }
    public bool HasLegalHold { get; set; }
    public bool IsDestinationCredited { get; set; }
    public bool IsEscalated { get; set; }

    public bool HasValidHold => !string.IsNullOrEmpty(HoldReason);

    public bool IsTerminal => CurrentStage == ConvergenceStage.DESTINATION_CREDITED;
}
