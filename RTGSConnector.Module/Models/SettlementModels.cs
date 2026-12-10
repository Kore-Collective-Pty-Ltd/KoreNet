using System.ComponentModel.DataAnnotations;

namespace RTGSConnector.Module.Models;

/// <summary>
/// APO pipeline state for any settlement instruction.
/// VISIBLE     — instruction accepted, not yet cleared.
/// DEPENDABLE  — rail acknowledged receipt.
/// AVAILABLE   — rail reported clearance.
/// SPENDABLE   — independently verified beneficiary-account credit and availability; crossing alone is insufficient.
/// </summary>
public enum ApoState { VISIBLE, DEPENDABLE, AVAILABLE, SPENDABLE, FAILED, UNKNOWN }

/// <summary>Settlement rail family.</summary>
public enum SettlementRail { SARB_RTGS_SAMOS, PASA_UNIVERSAL }

/// <summary>ISO 20022 payment purpose code subset used by SARB RTGS.</summary>
public enum PaymentPurpose { TREA, INTC, CASH, INTE, SALA, CORT, SUPP, TAXS, OTHR }

public record SarbRtgsRequest(
    [Required] string Uetr,                     // UUID, ISO 20022 end-to-end
    [Required] string DebtorName,
    [Required] string DebtorBic,                // ISO 9362 (e.g. SBZAZAJJ)
    [Required] string DebtorAccount,
    [Required] string CreditorName,
    [Required] string CreditorBic,              // ISO 9362
    [Required] string CreditorAccount,
    [Required] string BranchCode,               // 6-digit SA branch
    [Required] decimal Amount,
    [Required] string Currency,                 // ISO 4217; typically "ZAR"
    [Required] PaymentPurpose Purpose,
    string? RemittanceInformation = null,
    string? NostroAccount = null,
    string? LickSignature = null,
    string? RequestingIdentity = null           // e.g. "bryan@korenet.cloud"
);

public record SarbRtgsResponse(
    string Uetr,
    string SamosReference,                      // SAMOS-assigned transaction id
    ApoState State,
    string? Pacs002StatusCode,                  // ISO 20022 pacs.002 ACSP/ACSC/RJCT
    DateTime SettledAt,
    string? RejectReason = null
);

public record PasaSettlementRequest(
    [Required] string Uetr,
    [Required] string DebtorName,
    [Required] string DebtorBic,
    [Required] string DebtorAccount,
    [Required] string CreditorName,
    [Required] string CreditorBic,
    [Required] string CreditorAccount,
    [Required] string BranchCode,
    [Required] decimal Amount,
    [Required] string Currency,
    [Required] string NodeDeskId,               // PASA node desk identifier
    string? RemittanceInformation = null,
    string? LickSignature = null,
    string? RequestingIdentity = null
);

public record PasaSettlementResponse(
    string Uetr,
    string PasaReference,
    ApoState State,
    bool NodeDeskCrossed,                       // transport observation only; not evidence of beneficiary credit
    DateTime CrossedAt,
    string? RejectReason = null
);

public record SettlementRecord(
    string Uetr,
    SettlementRail Rail,
    decimal Amount,
    string Currency,
    ApoState State,
    string? RailReference,
    DateTime CreatedAt,
    DateTime UpdatedAt,
    string PayloadJson
);
