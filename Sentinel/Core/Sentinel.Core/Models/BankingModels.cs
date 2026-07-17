using System;
using System.Collections.Generic;

namespace Sentinel.Core.Models;

public class BankingRequest
{
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string SourceAccount { get; set; } = string.Empty;
    public string DestinationAccount { get; set; } = string.Empty;
    public string BeneficiaryName { get; set; } = string.Empty;
    public string Reference { get; set; } = string.Empty;
}

public class QuantumBankingRequest : BankingRequest
{
    public bool RequireQuantumEncryption { get; set; } = true;
    public string EncryptionLevel { get; set; } = "Military_Grade";
}

public class SWIFTRequest
{
    public string SWIFTCode { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string OrderingCustomer { get; set; } = string.Empty;
    public string BeneficiaryCustomer { get; set; } = string.Empty;
    public string BeneficiaryBank { get; set; } = string.Empty;
    public string RemittanceInfo { get; set; } = string.Empty;
}

public class SEPARequest
{
    public decimal Amount { get; set; }
    public string SourceIBAN { get; set; } = string.Empty;
    public string DestinationIBAN { get; set; } = string.Empty;
    public string BeneficiaryName { get; set; } = string.Empty;
    public string Reference { get; set; } = string.Empty;
    public bool InstantPayment { get; set; }
}

public class BankTransferResult
{
    public bool Success { get; set; }
    public string? TransferId { get; set; }
    public string Bank { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public string? EncryptionProtocol { get; set; }
    public DateTime ProcessedTimestamp { get; set; }
    public DateTime EstimatedSettlement { get; set; }
    public bool QuantumSecured { get; set; }
    public string? Reason { get; set; }
}

public class SWIFTTransferResult
{
    public bool Success { get; set; }
    public string MT103Reference { get; set; } = string.Empty;
    public string SWIFTCode { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public string Currency { get; set; } = string.Empty;
    public DateTime ProcessedTimestamp { get; set; }
    public DateTime EstimatedSettlement { get; set; }
    public List<string> IntermediaryBanks { get; set; } = new();
}

public class SEPATransferResult
{
    public bool Success { get; set; }
    public string SEPAReference { get; set; } = string.Empty;
    public string IBAN { get; set; } = string.Empty;
    public decimal Amount { get; set; }
    public DateTime ProcessedTimestamp { get; set; }
    public DateTime EstimatedSettlement { get; set; }
    public bool InstantSEPA { get; set; }
}

public class BalanceCheckResult
{
    public bool Success { get; set; }
    public string AccountNumber { get; set; } = string.Empty;
    public string BankCode { get; set; } = string.Empty;
    public decimal AvailableBalance { get; set; }
    public string Currency { get; set; } = string.Empty;
    public DateTime CheckedTimestamp { get; set; }
}

public class QuantumEncryptionResult
{
    public bool Success { get; set; }
    public string Algorithm { get; set; } = string.Empty;
    public string EncryptionLevel { get; set; } = string.Empty;
}
