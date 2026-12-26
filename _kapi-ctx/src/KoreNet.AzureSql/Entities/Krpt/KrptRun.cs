namespace KoreNet.AzureSql.Entities.Krpt;

/// <summary>
/// A KRPT vault instruction and its authorisation state.
/// </summary>
/// <remarks>
/// Replaces the <c>ConcurrentDictionary</c> in
/// <c>Common.Fabric/Services/OmegaUltraKrptService.cs</c> — one of the 53
/// services §0.6 found running with no persistence, where a restart discarded
/// every record.
/// </remarks>
public sealed class KrptRun
{
    public long RunPk { get; set; }

    public string KrptId { get; set; } = null!;
    public string Version { get; set; } = "v1.0.0";
    public string Issuer { get; set; } = null!;

    public string VaultId { get; set; } = null!;

    /// <summary>visibility_sweep, transfer, mint, burn or dissolve.</summary>
    public string InstructionType { get; set; } = null!;

    public decimal Amount { get; set; }
    public string Currency { get; set; } = null!;
    public string? TargetVaultId { get; set; }
    public string OperationReference { get; set; } = null!;

    /// <summary>Signatures required before this may execute.</summary>
    public int SignatureThreshold { get; set; }

    /// <summary>
    /// DRAFT, AWAITING_SIGNATURES, AUTHORISED, EXECUTED, EXPIRED or REJECTED.
    /// </summary>
    public string Status { get; set; } = KrptStatus.Draft;

    public DateTimeOffset CreatedAt { get; set; }
    public DateTimeOffset? ExpiresAt { get; set; }
    public DateTimeOffset? ExecutedAt { get; set; }

    public string CorrelationId { get; set; } = null!;
    public string? Detail { get; set; }

    public ICollection<KrptSignature> Signatures { get; set; } = new List<KrptSignature>();
}

/// <summary>One signature actually collected. Never pre-populated.</summary>
/// <remarks>
/// The in-memory model defaulted its signer list to four names, so an unsigned
/// record read as fully signed. Here a signature exists only once someone
/// supplies one.
/// </remarks>
public sealed class KrptSignature
{
    public long SignaturePk { get; set; }
    public long RunPk { get; set; }

    public string Signer { get; set; } = null!;
    public string SignerRole { get; set; } = null!;

    /// <summary>HUMAN or AUTOMATED. An automated signature is not a human approval.</summary>
    public string SignerKind { get; set; } = null!;

    public string SignatureValue { get; set; } = null!;
    public DateTimeOffset SignedAt { get; set; }

    public KrptRun Run { get; set; } = null!;
}

public static class KrptStatus
{
    public const string Draft = "DRAFT";
    public const string AwaitingSignatures = "AWAITING_SIGNATURES";
    public const string Authorised = "AUTHORISED";
    public const string Executed = "EXECUTED";
    public const string Expired = "EXPIRED";
    public const string Rejected = "REJECTED";

    public static readonly IReadOnlyList<string> All =
        [Draft, AwaitingSignatures, Authorised, Executed, Rejected, Expired];

    /// <summary>States that assert the signature threshold was met.</summary>
    public static readonly IReadOnlyList<string> RequireThreshold = [Authorised, Executed];

    public static string SqlInList() => string.Join(",", All.Select(s => $"'{s}'"));

    public static string SqlThresholdList() =>
        string.Join(",", RequireThreshold.Select(s => $"'{s}'"));
}

public static class SignerKind
{
    public const string Human = "HUMAN";
    public const string Automated = "AUTOMATED";

    public static readonly IReadOnlyList<string> All = [Human, Automated];

    public static string SqlInList() => string.Join(",", All.Select(s => $"'{s}'"));
}
