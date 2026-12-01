using System.Collections.Generic;

namespace Common.Fabric.Payments.Adapters.AkoPay
{
    /// <summary>AkoPay payout destination (bank transfer, wallet, mobile money).</summary>
    public sealed record AkoPayDestination(
        string Type,
        string Account,
        string? BankCode = null,
        string? Branch = null,
        string? AccountName = null,
        string? Currency = null
    );

    /// <summary>Outbound payout request to the AkoPay rail.</summary>
    public sealed record AkoPayPayoutRequest(
        string Reference,
        decimal Amount,
        string Currency,
        AkoPayDestination Destination,
        string? Description = null,
        string? IdempotencyKey = null,
        string? Uetr = null,
        string? KoreId = null,
        IDictionary<string, string>? Metadata = null
    );

    /// <summary>Normalized AkoPay payout result.</summary>
    public sealed record AkoPayPayoutResult(
        bool Success,
        string? PaymentId,
        string Status,
        string? Reference = null,
        string? ConfirmationNumber = null,
        string? Error = null,
        int? HttpStatus = null,
        string? RawBody = null
    );

    /// <summary>Beneficiary validation result.</summary>
    public sealed record AkoPayBeneficiaryResult(
        bool Valid,
        string Account,
        string? Message = null,
        IReadOnlyList<string>? Errors = null
    );

    /// <summary>Inbound webhook event normalized from an AkoPay callback.</summary>
    public sealed record AkoPayWebhookEvent(
        string EventType,
        string? PaymentId,
        string? Status,
        string? Reference,
        decimal? Amount,
        string? Currency,
        IReadOnlyDictionary<string, string>? Metadata = null,
        string? RawBody = null
    );
}
