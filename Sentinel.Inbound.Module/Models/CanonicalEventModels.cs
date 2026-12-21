using System;
using System.Text.Json.Serialization;
using System.Security.Cryptography;

namespace Sentinel.Inbound.Module.Models;

/// <summary>
/// Canonical event schema: sentinel.inbound.signal.v1
/// Normalized schema for all inbound settlement signals.
/// </summary>
public class InboundSignalEvent
{
    [JsonPropertyName("eventId")]
    public string EventId { get; set; } = Guid.NewGuid().ToString();

    [JsonPropertyName("source")]
    public string Source { get; set; } = "KORENET_TRACE";

    [JsonPropertyName("occurredAtUtc")]
    public DateTime OccurredAtUtc { get; set; } = DateTime.UtcNow;

    [JsonPropertyName("koreId")]
    public string KoreId { get; set; } = string.Empty;

    [JsonPropertyName("uetr")]
    public string? Uetr { get; set; }

    [JsonPropertyName("trn")]
    public string? Trn { get; set; }

    [JsonPropertyName("amount")]
    public AmountInfo Amount { get; set; } = new();

    [JsonPropertyName("beneficiary")]
    public BeneficiaryInfo Beneficiary { get; set; } = new();

    [JsonPropertyName("signals")]
    public SignalFlags Signals { get; set; } = new();

    [JsonPropertyName("classificationHints")]
    public ClassificationHints ClassificationHints { get; set; } = new();

    [JsonPropertyName("raw")]
    public RawPayload Raw { get; set; } = new();
}

public class AmountInfo
{
    [JsonPropertyName("currency")]
    public string Currency { get; set; } = string.Empty;

    [JsonPropertyName("value")]
    public decimal Value { get; set; }
}

public class BeneficiaryInfo
{
    [JsonPropertyName("name")]
    public string? Name { get; set; }

    [JsonPropertyName("account")]
    public string? Account { get; set; }

    [JsonPropertyName("iban")]
    public string? Iban { get; set; }

    [JsonPropertyName("bank")]
    public string? Bank { get; set; }

    [JsonPropertyName("bic")]
    public string? Bic { get; set; }
}

public class SignalFlags
{
    [JsonPropertyName("settlementConfirmed")]
    public bool SettlementConfirmed { get; set; }

    [JsonPropertyName("ledgerPosted")]
    public bool LedgerPosted { get; set; }

    [JsonPropertyName("rejectReturned")]
    public bool RejectReturned { get; set; }

    [JsonPropertyName("freezeNoticeServed")]
    public bool FreezeNoticeServed { get; set; }

    [JsonPropertyName("opsConfirmedReceived")]
    public bool OpsConfirmedReceived { get; set; }
}

public class ClassificationHints
{
    [JsonPropertyName("isTreasuryOrLargeValue")]
    public bool IsTreasuryOrLargeValue { get; set; }

    [JsonPropertyName("isSameBankTreasury")]
    public bool IsSameBankTreasury { get; set; }
}

public class RawPayload
{
    [JsonPropertyName("payload")]
    public object? Payload { get; set; }
}

/// <summary>
/// Narrative entry schema: sentinel.narrative.v1
/// </summary>
public class NarrativeEntry
{
    [JsonPropertyName("narrativeId")]
    public string NarrativeId { get; set; } = Guid.NewGuid().ToString();

    [JsonPropertyName("incidentId")]
    public long IncidentId { get; set; }

    [JsonPropertyName("koreId")]
    public string KoreId { get; set; } = string.Empty;

    [JsonPropertyName("source")]
    public string Source { get; set; } = string.Empty;

    [JsonPropertyName("actor")]
    public ActorInfo Actor { get; set; } = new();

    [JsonPropertyName("bankBrand")]
    public string BankBrand { get; set; } = "OTHER";

    [JsonPropertyName("capturedAtUtc")]
    public DateTime CapturedAtUtc { get; set; } = DateTime.UtcNow;

    [JsonPropertyName("channel")]
    public string Channel { get; set; } = string.Empty;

    [JsonPropertyName("text")]
    public string Text { get; set; } = string.Empty;
}

public class ActorInfo
{
    [JsonPropertyName("name")]
    public string? Name { get; set; }

    [JsonPropertyName("role")]
    public string? Role { get; set; }
}

/// <summary>
/// Incident status enumeration.
/// </summary>
public static class IncidentStatus
{
    public const string Pending = "PENDING";
    public const string Armed = "ARMED";
    public const string Monitoring = "MONITORING";
    public const string Violation = "VIOLATION";
    public const string L1Escalated = "L1_ESCALATED";
    public const string L2Escalated = "L2_ESCALATED";
    public const string RegulatorPackReady = "REGULATOR_PACK_READY";
    public const string ResolvedPosted = "RESOLVED_POSTED";
    public const string ResolvedRejected = "RESOLVED_REJECTED";
    public const string ResolvedFrozen = "RESOLVED_FROZEN";
    public const string Closed = "CLOSED";
}

/// <summary>
/// Signal sources enumeration.
/// </summary>
public static class SignalSource
{
    public const string Swift = "SWIFT";
    public const string Sepa = "SEPA";
    public const string Fedwire = "FEDWIRE";
    public const string BankOps = "BANK_OPS";
    public const string KorenetTrace = "KORENET_TRACE";
    public const string Manual = "MANUAL";
}

/// <summary>
/// Bank brand enumeration.
/// </summary>
public static class BankBrand
{
    public const string Fnb = "FNB";
    public const string Absa = "ABSA";
    public const string StandardBank = "STANDARD_BANK";
    public const string Nedbank = "NEDBANK";
    public const string Capitec = "CAPITEC";
    public const string Investec = "INVESTEC";
    public const string Hsbc = "HSBC";
    public const string Barclays = "BARCLAYS";
    public const string WellsFargo = "WELLS_FARGO";
    public const string BankOfAmerica = "BOA";
    public const string BnpParibas = "BNP_PARIBAS";
    public const string Ubs = "UBS";
    public const string Ing = "ING";
    public const string Deutsche = "DEUTSCHE";
    public const string AbnAmro = "ABN_AMRO";
    public const string Jpm = "JPM";
    public const string Citi = "CITI";
    public const string Bni = "BNI";
    public const string Other = "OTHER";

    public static string ResolveBankBrand(string? bankName, string? bic)
    {
        if (!string.IsNullOrEmpty(bic))
        {
            var bicPrefix = bic.Length >= 4 ? bic[..4].ToUpperInvariant() : bic.ToUpperInvariant();
            return bicPrefix switch
            {
                "FIRN" => Fnb,
                "FNBS" => Fnb,
                "ZAFN" => Fnb,
                "ABSA" => Absa,
                "SBZA" => StandardBank,
                "NEDS" => Nedbank,
                "CABL" => Capitec,
                "IVES" => Investec,
                "HSBC" => Hsbc,
                "BARC" => Barclays,
                "WFBI" => WellsFargo,
                "BOFA" => BankOfAmerica,
                "BNPA" => BnpParibas,
                "UBSW" => Ubs,
                "INGB" => Ing,
                "DEUT" => Deutsche,
                "ABNA" => AbnAmro,
                "CHAS" => Jpm,
                "CITI" => Citi,
                "BNIN" => Bni,
                _ => ResolveFromBankName(bankName)
            };
        }
        return ResolveFromBankName(bankName);
    }

    private static string ResolveFromBankName(string? bankName)
    {
        if (string.IsNullOrEmpty(bankName)) return Other;
        var normalized = bankName.ToUpperInvariant();
        if (normalized.Contains("FIRST NATIONAL") || normalized.Contains("FNB")) return Fnb;
        if (normalized.Contains("ABSA")) return Absa;
        if (normalized.Contains("STANDARD BANK")) return StandardBank;
        if (normalized.Contains("NEDBANK")) return Nedbank;
        if (normalized.Contains("CAPITEC")) return Capitec;
        if (normalized.Contains("INVESTEC")) return Investec;
        if (normalized.Contains("HSBC")) return Hsbc;
        if (normalized.Contains("BARCLAYS")) return Barclays;
        if (normalized.Contains("WELLS FARGO")) return WellsFargo;
        if (normalized.Contains("BANK OF AMERICA") || normalized.Contains("BOFA")) return BankOfAmerica;
        if (normalized.Contains("BNP PARIBAS") || normalized.Contains("BNP")) return BnpParibas;
        if (normalized.Contains("UBS")) return Ubs;
        if (normalized.Contains("ING BANK") || normalized.Contains("ING ")) return Ing;
        if (normalized.Contains("DEUTSCHE")) return Deutsche;
        if (normalized.Contains("ABN AMRO")) return AbnAmro;
        if (normalized.Contains("JPMORGAN") || normalized.Contains("JP MORGAN") || normalized.Contains("CHASE")) return Jpm;
        if (normalized.Contains("CITIBANK") || normalized.Contains("CITI")) return Citi;
        if (normalized.Contains("BANK NEGARA INDONESIA") || normalized.Contains("BNI")) return Bni;
        return Other;
    }
}

/// <summary>
/// Narrative change types.
/// </summary>
public static class NarrativeChangeType
{
    public const string Rephrase = "REPHRASE";
    public const string Contradiction = "CONTRADICTION";
    public const string DenialAfterAcknowledge = "DENIAL_AFTER_ACKNOWLEDGE";
    public const string ScopeShift = "SCOPE_SHIFT";
    public const string DelayLoop = "DELAY_LOOP";
}

/// <summary>
/// Narrative channels.
/// </summary>
public static class NarrativeChannel
{
    public const string Phone = "PHONE";
    public const string Email = "EMAIL";
    public const string Chat = "CHAT";
    public const string Ticket = "TICKET";
    public const string AppNote = "APP_NOTE";
}

/// <summary>
/// Narrative sources.
/// </summary>
public static class NarrativeSource
{
    public const string BankOps = "BANK_OPS";
    public const string Rm = "RM";
    public const string Compliance = "COMPLIANCE";
    public const string System = "SYSTEM";
}

/// <summary>
/// Ledger types for inference.
/// </summary>
public static class LedgerType
{
    public const string IncomingPaymentsControl = "INCOMING_PAYMENTS_CONTROL_LEDGER";
    public const string Suspense = "SUSPENSE_ACCOUNT";
    public const string ComplianceHolding = "COMPLIANCE_HOLDING_LEDGER";
    public const string MemoShadow = "MEMO_SHADOW_LEDGER";
}

/// <summary>
/// Resolution types for incidents.
/// </summary>
public static class ResolutionType
{
    public const string FundsPostedToCustomerLedger = "FUNDS_POSTED_TO_CUSTOMER_LEDGER";
    public const string FundsFormallyRejectedAndReturned = "FUNDS_FORMALLY_REJECTED_AND_RETURNED";
    public const string FormalLegalFreezeIssuedAndServed = "FORMAL_LEGAL_FREEZE_ISSUED_AND_SERVED";
}

/// <summary>
/// Submission modes.
/// </summary>
public static class SubmissionMode
{
    public const string PrepareOnly = "PREPARE_ONLY";
    public const string SendEmail = "SEND_EMAIL";
    public const string SendWebhook = "SEND_WEBHOOK";
    public const string CreateTicket = "CREATE_TICKET";
}

/// <summary>
/// Submission status.
/// </summary>
public static class SubmissionStatus
{
    public const string Prepared = "PREPARED";
    public const string AwaitingAck = "AWAITING_ACK";
    public const string Submitted = "SUBMITTED";
    public const string Failed = "FAILED";
}
