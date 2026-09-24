namespace Rails.Module.Services;

/// <summary>
/// Shared interface for payment rails orchestration (SARB RTGS, PASA, SWIFT gpi, cross-border).
/// Defined in Common.Fabric to avoid circular dependency between Common.Fabric and Rails.Module.
/// </summary>
public interface IRailsService
{
    Task<RailResult> InitiateRtgsPaymentAsync(RtgsPaymentRequest request, CancellationToken ct = default);
    Task<RailResult> InitiatePasaPaymentAsync(PasaPaymentRequest request, CancellationToken ct = default);
    Task<RailResult> InitiateSwiftPaymentAsync(SwiftPaymentRequest request, CancellationToken ct = default);
    Task<RailResult> InitiateCrossBorderPaymentAsync(CrossBorderPaymentRequest request, CancellationToken ct = default);
    Task<RailResult> GetPaymentStatusAsync(string paymentId, CancellationToken ct = default);
    Task<List<RailEntity>> QueryPaymentsAsync(RailQuery query, CancellationToken ct = default);
    Task<CorridorResult> GetCorridorAsync(string sourceCountry, string destinationCountry, CancellationToken ct = default);
    Task<List<CorridorEntity>> GetAllCorridorsAsync(CancellationToken ct = default);
    Task<RailResult> SettlePaymentAsync(string paymentId, string lickSignature, CancellationToken ct = default);
    Task<RailResult> ReversePaymentAsync(string paymentId, string reason, string lickSignature, CancellationToken ct = default);
    Task<RailHealthResult> GetRailHealthAsync(string railType, CancellationToken ct = default);
    Task<bool> GetHealthAsync();
}

public record RtgsPaymentRequest(string Uetr, string SourceBankBic, string DestinationBankBic, string SourceAccountId, string DestinationAccountId, decimal Amount, string Currency, string Reference, string LickSignature);
public record PasaPaymentRequest(string Uetr, string SourceBankBic, string DestinationBankBic, string SourceAccountId, string DestinationAccountId, decimal Amount, string Currency, string Reference, string PaymentStream, string LickSignature);
public record SwiftPaymentRequest(string Uetr, string SourceBankBic, string DestinationBankBic, string SourceAccountId, string DestinationAccountId, decimal Amount, string Currency, string Reference, string MessageType, string? IntermediaryBic, string LickSignature);
public record CrossBorderPaymentRequest(string Uetr, string SourceCountry, string DestinationCountry, string SourceBankBic, string DestinationBankBic, string SourceAccountId, string DestinationAccountId, decimal Amount, string SourceCurrency, string DestinationCurrency, string Reference, string LickSignature);
public record RailQuery(string? RailType, string? Status, string? SourceBankBic, string? DestinationBankBic, int Limit = 100);
public record RailResult(bool Success, string PaymentId, string RailType, string Status, string? TransactionHash, string? Uetr, decimal Amount, string Currency, DateTime Timestamp, string? Error);
public record RailEntity(string PaymentId, string RailType, string SourceBankBic, string DestinationBankBic, decimal Amount, string Currency, string Status, string? Uetr, DateTime CreatedAt);
public record CorridorResult(bool Success, string SourceCountry, string DestinationCountry, List<string> AvailableRails, string PreferredRail, decimal? FxRate, string? Error);
public record CorridorEntity(string CorridorId, string SourceCountry, string DestinationCountry, List<string> AvailableRails, string PreferredRail, string Status);
public record RailHealthResult(bool Success, string RailType, string Status, int Latency, DateTime LastChecked, string? Error);
