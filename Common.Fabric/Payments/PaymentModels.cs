namespace Common.Fabric.Payments
{
    public enum PaymentMethod
    {
        StripeCard,
        WiseGbp,
        WiseEuroAccount,
        AkoPayPayout
    }

    public sealed record PaymentRequest(
        PaymentMethod Method,
        string FromAccount,
        string ToAccount,
        decimal Amount,
        string Currency,
        string? Description = null,
        string? CustomerEmail = null,
        string? Trn = null,
        string? Uetr = null
    );

    public sealed record PaymentResult(
        bool Success,
        string TransactionId,
        string Message,
        string? Provider = null,
        string? Reference = null
    );
}
