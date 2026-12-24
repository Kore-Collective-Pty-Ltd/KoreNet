using System.Net.Http.Json;
using System.Text.Json.Serialization;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Finality;

/// <summary>
/// Consumer contract for PCF's Payment Finality Vector
/// (<c>payment-finality-vector.v1</c>, served by payment-confirmation-fabric at
/// <c>GET /payments/{paymentId}/finality-vector</c>). PCF is the only producer;
/// consumers read it and must not derive finality from internal flags.
/// </summary>
public sealed record PaymentFinalityVector(
    [property: JsonPropertyName("schemaVersion")] string SchemaVersion,
    [property: JsonPropertyName("vectorId")] string VectorId,
    [property: JsonPropertyName("paymentId")] string PaymentId,
    [property: JsonPropertyName("uetr")] string? Uetr,
    [property: JsonPropertyName("convergenceState")] string ConvergenceState,
    [property: JsonPropertyName("finalityState")] string FinalityState,
    [property: JsonPropertyName("final")] bool Final,
    [property: JsonPropertyName("dimensions")] IReadOnlyDictionary<string, FinalityDimension> Dimensions,
    [property: JsonPropertyName("escalations")] IReadOnlyList<string> Escalations);

public sealed record FinalityDimension(
    [property: JsonPropertyName("status")] string Status,
    [property: JsonPropertyName("evidenceReferences")] IReadOnlyList<string> EvidenceReferences,
    [property: JsonPropertyName("sourceAuthority")] string? SourceAuthority,
    [property: JsonPropertyName("timestamp")] string? Timestamp,
    [property: JsonPropertyName("verificationOutcome")] string VerificationOutcome,
    [property: JsonPropertyName("assurance")] string Assurance,
    [property: JsonPropertyName("outstandingConditions")] IReadOnlyList<string> OutstandingConditions);

/// <summary>Result of a vector lookup. <see cref="Vector"/> is null whenever PCF could not answer.</summary>
public sealed record PaymentFinalityLookup(PaymentFinalityVector? Vector, string? Unavailable)
{
    public static PaymentFinalityLookup Failed(string reason) => new(null, reason);
}

/// <summary>Fail-closed decisions over a vector. A missing vector or dimension is never a pass.</summary>
public static class PaymentFinalityPolicy
{
    public const string SchemaVersion = "payment-finality-vector.v1";
    public const string LiquidityAvailability = "liquidityAvailability";
    public const string BeneficiaryCredit = "beneficiaryCredit";
    private const string Verified = "VERIFIED";
    private static readonly string[] RequiredDimensions =
    {
        "instructionValidity", "instructionAcceptance", "bankProcessing",
        "interbankSettlement", BeneficiaryCredit, "ledgerReconciliation",
        LiquidityAvailability, "evidenceAuthenticity", "complianceAuthorization",
        "finalityAssessment"
    };

    public static bool IsFinal(PaymentFinalityVector? v) =>
        v is not null && v.SchemaVersion == SchemaVersion && v.Final && v.FinalityState == "FINAL"
        && v.ConvergenceState == "DELIVERY_FINAL" && v.Dimensions is not null
        && RequiredDimensions.All(d => IsVerified(v, d))
        && v.Dimensions.Values.All(d => d is not null && d.Status == Verified && d.VerificationOutcome == "PASS");

    public static bool IsVerified(PaymentFinalityVector? v, string dimension) =>
        v is not null && v.SchemaVersion == SchemaVersion && v.Dimensions is not null
        && v.Dimensions.TryGetValue(dimension, out var d) && d is not null
        && d.Status == Verified && d.VerificationOutcome == "PASS"
        && d.OutstandingConditions is { Count: 0 }
        && (dimension != "evidenceAuthenticity" || d.EvidenceReferences is { Count: > 0 });

    /// <summary>Spendability requires credit, availability, authenticated provenance and authorization.</summary>
    public static bool IsLiquiditySpendable(PaymentFinalityVector? v) =>
        IsVerified(v, BeneficiaryCredit) && IsVerified(v, LiquidityAvailability)
        && IsVerified(v, "evidenceAuthenticity") && IsVerified(v, "complianceAuthorization")
        && v!.FinalityState is ("FINAL" or "NOT_FINAL")
        && v.Dimensions.Values.All(d => d is not null && d.Status is not ("DISPUTED" or "REFUTED" or "RESTRICTED"));

    public static IReadOnlyList<string> OutstandingConditions(PaymentFinalityVector? v, string dimension) =>
        v is not null && v.Dimensions.TryGetValue(dimension, out var d)
            ? d.OutstandingConditions
            : new[] { v is null ? "finality vector unavailable" : $"dimension {dimension} missing from vector" };
}

public interface IPaymentFinalityVectorClient
{
    Task<PaymentFinalityLookup> GetAsync(string paymentId, CancellationToken cancellationToken = default);
}

/// <summary>Read-only HTTP client for PCF. Any transport, status or schema failure returns <see cref="PaymentFinalityLookup.Failed"/>.</summary>
public sealed class PaymentFinalityVectorClient(HttpClient http, ILogger<PaymentFinalityVectorClient> logger)
    : IPaymentFinalityVectorClient
{
    public const string ConfigurationKey = "PaymentConfirmationFabric:BaseUrl";
    public const string DefaultBaseUrl = "http://payment-confirmation-fabric.default.svc.cluster.local:8080";

    public async Task<PaymentFinalityLookup> GetAsync(string paymentId, CancellationToken cancellationToken = default)
    {
        if (string.IsNullOrWhiteSpace(paymentId))
            return PaymentFinalityLookup.Failed("paymentId required");
        try
        {
            using var resp = await http.GetAsync(
                $"payments/{Uri.EscapeDataString(paymentId)}/finality-vector", cancellationToken);
            if (!resp.IsSuccessStatusCode)
                return PaymentFinalityLookup.Failed($"PCF returned {(int)resp.StatusCode}");
            var vector = await resp.Content.ReadFromJsonAsync<PaymentFinalityVector>(cancellationToken);
            if (vector is null || vector.SchemaVersion != PaymentFinalityPolicy.SchemaVersion || vector.Dimensions is null
                || !string.Equals(vector.PaymentId, paymentId, StringComparison.Ordinal))
                return PaymentFinalityLookup.Failed("unrecognised schema or mismatched payment identity");
            return new PaymentFinalityLookup(vector, null);
        }
        catch (Exception ex) when (ex is HttpRequestException or TaskCanceledException or System.Text.Json.JsonException or NotSupportedException)
        {
            logger.LogWarning(ex, "Payment finality vector unavailable for {PaymentId}", paymentId);
            return PaymentFinalityLookup.Failed("PCF unreachable or response unreadable");
        }
    }
}
