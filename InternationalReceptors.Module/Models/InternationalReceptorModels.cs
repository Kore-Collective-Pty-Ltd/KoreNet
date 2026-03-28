using System;
using System.Collections.Generic;

namespace InternationalReceptors.Module.Models;

public enum ReceptorDirection
{
    INBOUND,
    OUTBOUND
}

public enum ReceptorRail
{
    SWIFT,
    SEPA,
    Fedwire,
    TARGET2,
    CHAPS,
    FPS,
    Blockchain,
    RTGS,
    ACH
}

public enum FundDeliveryStatus
{
    PENDING,
    RECEIVED,
    VALIDATED,
    COMPLIANCE_CHECK,
    DEBITED,
    DELIVERED,
    SETTLED,
    FAILED,
    REJECTED
}

public enum TriggerType
{
    MT103_RECEIVED,
    MT202_RECEIVED,
    MT910_CREDIT_ADVICE,
    MT950_STATEMENT,
    CAMT053_STATEMENT,
    CAMT054_DEBIT_CREDIT,
    PACS008_PAYMENT,
    FEDWIRE_IMAD,
    TARGET2_SETTLEMENT,
    BLOCKCHAIN_CONFIRMATION,
    WEBHOOK_CALLBACK,
    MANUAL_TRIGGER
}

public class InternationalFundSignal
{
    public string SignalId { get; set; } = Guid.NewGuid().ToString("N");
    public string KoreId { get; set; } = string.Empty;
    public string? Uetr { get; set; }
    public string? Trn { get; set; }
    public ReceptorDirection Direction { get; set; }
    public ReceptorRail Rail { get; set; }
    public TriggerType TriggerType { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string? ValueDate { get; set; }
    public OriginatorInfo Originator { get; set; } = new();
    public BeneficiaryInfo Beneficiary { get; set; } = new();
    public CorrespondentInfo? Correspondent { get; set; }
    public SignalFlags Flags { get; set; } = new();
    public Dictionary<string, object?> Metadata { get; set; } = new();
    public string? RawPayload { get; set; }
    public DateTime OccurredAtUtc { get; set; } = DateTime.UtcNow;
    public DateTime ReceivedAtUtc { get; set; } = DateTime.UtcNow;
}

public class OriginatorInfo
{
    public string? Name { get; set; }
    public string? Account { get; set; }
    public string? Iban { get; set; }
    public string? Bic { get; set; }
    public string? Bank { get; set; }
    public string? Country { get; set; }
}

public class BeneficiaryInfo
{
    public string? Name { get; set; }
    public string? Account { get; set; }
    public string? Iban { get; set; }
    public string? Bic { get; set; }
    public string? Bank { get; set; }
    public string? Country { get; set; }
    public string? VaultId { get; set; }
}

public class CorrespondentInfo
{
    public string? Name { get; set; }
    public string? Bic { get; set; }
    public string? Account { get; set; }
    public string? Country { get; set; }
}

public class SignalFlags
{
    public bool SettlementConfirmed { get; set; }
    public bool ComplianceCleared { get; set; }
    public bool SanctionsScreened { get; set; }
    public bool AmlCleared { get; set; }
    public bool TravelRuleCompliant { get; set; }
    public bool FatfCompliant { get; set; }
    public bool DebitAuthorized { get; set; }
    public bool AckReceived { get; set; }
}

public class ReceptorProcessingResult
{
    public bool Success { get; set; }
    public string? ReceptorId { get; set; }
    public string? KoreId { get; set; }
    public ReceptorDirection Direction { get; set; }
    public FundDeliveryStatus DeliveryStatus { get; set; }
    public string? DeliveryAccount { get; set; }
    public decimal? Amount { get; set; }
    public string? Currency { get; set; }
    public string? Rail { get; set; }
    public string? TriggerType { get; set; }
    public DateTime? ProcessedAtUtc { get; set; }
    public string? ErrorMessage { get; set; }
    public DebitDeliveryResult? DebitDelivery { get; set; }
    public ComplianceResult? Compliance { get; set; }
}

public class DebitDeliveryResult
{
    public bool Executed { get; set; }
    public string? DebitReference { get; set; }
    public string? DebitAccount { get; set; }
    public string? CreditAccount { get; set; }
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string Status { get; set; } = string.Empty;
    public DateTime? ExecutedAtUtc { get; set; }
    public string? SettlementRail { get; set; }
    public string? UetrTrace { get; set; }
}

public class ComplianceResult
{
    public bool Passed { get; set; }
    public bool SanctionsCleared { get; set; }
    public bool AmlCleared { get; set; }
    public bool TravelRuleCompliant { get; set; }
    public bool FatfCompliant { get; set; }
    public string? RiskClassification { get; set; }
    public List<string> Flags { get; set; } = new();
}

public class ReceptorPortConfig
{
    public string PortId { get; set; } = string.Empty;
    public string Name { get; set; } = string.Empty;
    public ReceptorDirection Direction { get; set; }
    public ReceptorRail Rail { get; set; }
    public bool Enabled { get; set; }
    public string? Endpoint { get; set; }
    public int? Port { get; set; }
    public string? Protocol { get; set; }
    public List<string> SupportedCurrencies { get; set; } = new();
    public List<string> SupportedCountries { get; set; } = new();
}

public class ReceptorStatusResponse
{
    public string ServiceName { get; set; } = "international-receptors";
    public string Version { get; set; } = "77777.7.7";
    public string Status { get; set; } = "healthy";
    public int ActiveInboundPorts { get; set; }
    public int ActiveOutboundPorts { get; set; }
    public List<ReceptorPortConfig> Ports { get; set; } = new();
    public Dictionary<string, object> Metrics { get; set; } = new();
    public DateTime Timestamp { get; set; } = DateTime.UtcNow;
}

public class DebitDeliveryRequest
{
    public string KoreId { get; set; } = string.Empty;
    public string? Uetr { get; set; }
    public string DebitAccount { get; set; } = string.Empty;
    public string CreditAccount { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string? Rail { get; set; }
    public string? Narrative { get; set; }
    public string? RemittanceInfo { get; set; }
    public BeneficiaryInfo? Beneficiary { get; set; }
}

public class BulkReceptorRequest
{
    public List<InternationalFundSignal> Signals { get; set; } = new();
    public string? BatchId { get; set; }
    public string? Source { get; set; }
}

public class BulkReceptorResponse
{
    public bool Success { get; set; }
    public string? BatchId { get; set; }
    public int TotalProcessed { get; set; }
    public int SuccessCount { get; set; }
    public int FailureCount { get; set; }
    public List<ReceptorProcessingResult> Results { get; set; } = new();
}
