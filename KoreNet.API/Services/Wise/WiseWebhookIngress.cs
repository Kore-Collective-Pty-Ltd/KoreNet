using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using global::Common.Fabric.Audit;

namespace KoreNet.API.Services.Wise;

public sealed record WiseIngressResult(int StatusCode, object Body);

/// <summary>
/// Receives a Wise webhook delivery: verifies the RSA signature over the raw
/// body, writes a durable receipt and only then acknowledges. No financial
/// processing happens here; <see cref="WiseWebhookProcessingWorker"/> applies
/// stored receipts asynchronously.
///
/// A signed delivery is acknowledged once stored, even when it will later be
/// quarantined, so Wise does not retry something a retry cannot fix. Anything
/// that fails before the receipt is durable returns 503 so Wise retries.
/// </summary>
public sealed class WiseWebhookIngress
{
    public const int MaxBodyBytes = 64 * 1024;

    private readonly WiseWebhookSignatureVerifier _verifier;
    private readonly IWiseWebhookReceiptStore _store;
    private readonly IAuditTrail _auditTrail;
    private readonly ILogger<WiseWebhookIngress> _logger;

    public WiseWebhookIngress(
        WiseWebhookSignatureVerifier verifier,
        IWiseWebhookReceiptStore store,
        IAuditTrail auditTrail,
        ILogger<WiseWebhookIngress> logger)
    {
        _verifier = verifier;
        _store = store;
        _auditTrail = auditTrail;
        _logger = logger;
    }

    public async Task<WiseIngressResult> ReceiveAsync(
        byte[] rawBody, string? signature, string? deliveryId, bool isTestNotification, CancellationToken ct = default)
    {
        if (rawBody.Length == 0)
            return new(400, new { error = "Empty payload" });
        if (rawBody.Length > MaxBodyBytes)
            return new(413, new { error = "Payload too large" });

        if (!_verifier.IsConfigured)
        {
            _logger.LogError("Wise webhook public key is not configured (Wise:WebhookPublicKeyPem); refusing delivery");
            return new(503, new { error = "Webhook verification not configured" });
        }

        var sha = Convert.ToHexString(SHA256.HashData(rawBody)).ToLowerInvariant();

        if (string.IsNullOrWhiteSpace(signature) || !_verifier.Verify(rawBody, signature))
        {
            _logger.LogWarning("Wise webhook rejected: missing or invalid {Header}", WiseWebhookSignatureVerifier.SignatureHeader);
            await _auditTrail.LogAsync("WiseWebhookSignatureRejected", new
            {
                payloadSha256 = sha,
                payloadLength = rawBody.Length,
                signaturePresent = !string.IsNullOrWhiteSpace(signature),
                deliveryId = Truncate(deliveryId, 100),
                timestamp = DateTime.UtcNow,
            });
            return new(401, new { error = "Invalid signature" });
        }

        var receipt = new WiseWebhookReceipt
        {
            DeliveryId = Truncate(deliveryId, 100),
            PayloadSha256 = sha,
            SignatureVerified = true,
            IsTest = isTestNotification,
            RawBody = Encoding.UTF8.GetString(rawBody),
        };

        try
        {
            using var doc = JsonDocument.Parse(rawBody);
            if (doc.RootElement.ValueKind != JsonValueKind.Object)
                throw new JsonException("Root is not an object");
            WiseWebhookEventParser.Populate(receipt, doc.RootElement);
        }
        catch (JsonException)
        {
            receipt.Status = WiseWebhookReceiptStatus.Quarantined;
            receipt.StatusReason = "MALFORMED_JSON";
        }

        WiseWebhookRecordResult recorded;
        try
        {
            recorded = await _store.RecordAsync(receipt, ct);
        }
        catch (Exception ex) when (ex is not OperationCanceledException)
        {
            _logger.LogError(ex, "Wise webhook receipt could not be stored; returning 503 so Wise retries");
            return new(503, new { error = "Receipt not stored" });
        }

        await _auditTrail.LogAsync(recorded.IsDuplicate ? "WiseWebhookDuplicate" : "WiseWebhookReceived", new
        {
            receiptId = recorded.ReceiptId,
            receipt.DeliveryId,
            receipt.EventType,
            payloadSha256 = sha,
            status = recorded.Status,
            timestamp = DateTime.UtcNow,
        });

        return new(200, new
        {
            received = true,
            duplicate = recorded.IsDuplicate,
            receiptId = recorded.ReceiptId,
            status = recorded.Status,
        });
    }

    private static string? Truncate(string? value, int max) =>
        value is null ? null : value.Length <= max ? value : value[..max];
}
