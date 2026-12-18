using System;
using System.Collections.Generic;

namespace KoreNet.API.Services.Sovereign;

/// <summary>
/// Canonical signature gate identifiers for sovereign override attestation (operational only - not payment execution).
/// </summary>
public static class SovereignSignatureGateTypes
{
    public const string CeoCfoQuorum = "ceo_cfo_quorum";
    public const string FourSignatory = "four_signatory";
    public const string BankOfficers2OfN = "bank_officers_2ofn";
    public const string AdminApproval = "admin_approval";
    public const string BankOperations = "bank_operations";
    public const string BankSignatories = "bank_signatories";
    public const string RegulatorySarb = "regulatory_sarb";
    public const string KorenetTreasuryProcessAck = "korenet_treasury_process_ack";
    public const string Board = "board";

    public static readonly IReadOnlySet<string> All = new HashSet<string>(StringComparer.OrdinalIgnoreCase)
    {
        CeoCfoQuorum,
        FourSignatory,
        BankOfficers2OfN,
        AdminApproval,
        BankOperations,
        BankSignatories,
        RegulatorySarb,
        KorenetTreasuryProcessAck,
        Board,
    };

    public static readonly IReadOnlySet<string> OverrideAllowed = new HashSet<string>(StringComparer.OrdinalIgnoreCase)
    {
        CeoCfoQuorum,
        FourSignatory,
        BankOfficers2OfN,
        AdminApproval,
        BankOperations,
        BankSignatories,
        RegulatorySarb,
        KorenetTreasuryProcessAck,
    };

    public static bool IsKnown(string? gateType) =>
        !string.IsNullOrWhiteSpace(gateType) && All.Contains(gateType.Trim());

    public static bool AllowsOverride(string? gateType) =>
        IsKnown(gateType) && OverrideAllowed.Contains(gateType!.Trim());

    public static string Normalize(string gateType) => gateType.Trim().ToLowerInvariant();

    public static string Describe(string gateType) => Normalize(gateType) switch
    {
        CeoCfoQuorum => "CEO + CFO quorum (treasury / emergency payroll)",
        FourSignatory => "4-signatory sovereign tier (Vector Zulu / notarization)",
        BankOfficers2OfN => "2-of-N bank officers (welcome-pack templates)",
        AdminApproval => "admin_approval (BankOnboardingOrchestrationService step 6)",
        BankOperations => "Bank Operations human integration signoff",
        BankSignatories => "Bank Signatories mandate countersignature",
        RegulatorySarb => "Regulatory (SARB) filing confirmation",
        KorenetTreasuryProcessAck => "KoreNet Treasury process_ack (The Operator Ops)",
        Board => "Board corporate resolution (not applicable)",
        _ => gateType,
    };
}
