using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Messaging;

namespace KoreNet.API.Services
{
    public class WiseWebhookService : IWiseWebhookService
    {
        private readonly IConfiguration _configuration;
        private readonly ILogger<WiseWebhookService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IMessageBus _messageBus;

        public WiseWebhookService(
            IConfiguration configuration,
            ILogger<WiseWebhookService> logger,
            IAuditTrail auditTrail,
            IMessageBus messageBus)
        {
            _configuration = configuration;
            _logger = logger;
            _auditTrail = auditTrail;
            _messageBus = messageBus;
        }

        public async Task<bool> ValidateSignatureAsync(string payload, string signature)
        {
            try
            {
                var disableSignatureValidation = _configuration.GetValue<bool>("Wise:DisableSignatureValidation", false);
                
                if (disableSignatureValidation)
                {
                    _logger.LogWarning("Wise webhook signature validation is DISABLED by configuration - accepting all requests without verification");
                    await _auditTrail.LogAsync("WiseWebhookSignatureValidationDisabled", new
                    {
                        timestamp = DateTime.UtcNow,
                        clientIp = "unknown", // Will be populated by controller if needed
                        warning = "Signature validation disabled - security risk"
                    });
                    return true;
                }

                var webhookSecret = _configuration["Wise:WebhookSecret"] 
                                 ?? Environment.GetEnvironmentVariable("WISE_WEBHOOK_SECRET");

                if (string.IsNullOrEmpty(webhookSecret))
                {
                    _logger.LogError("Wise webhook secret not configured (Wise:WebhookSecret / WISE_WEBHOOK_SECRET). Rejecting webhook to prevent unauthenticated processing.");
                    return false;
                }

                using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(webhookSecret));
                var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(payload));
                
                var expectedSignatureHex = BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant();
                var expectedSignatureBase64 = Convert.ToBase64String(hash);

                var isValidHex = CryptographicOperations.FixedTimeEquals(
                    Encoding.UTF8.GetBytes(signature.ToLowerInvariant()),
                    Encoding.UTF8.GetBytes(expectedSignatureHex)
                );

                var isValidBase64 = CryptographicOperations.FixedTimeEquals(
                    Encoding.UTF8.GetBytes(signature),
                    Encoding.UTF8.GetBytes(expectedSignatureBase64)
                );

                var isValid = isValidHex || isValidBase64;

                if (!isValid)
                {
                    _logger.LogWarning("Wise webhook signature validation failed");
                    await _auditTrail.LogAsync("WiseWebhookSignatureFailure", new
                    {
                        timestamp = DateTime.UtcNow,
                        providedSignature = signature.Substring(0, Math.Min(10, signature.Length)) + "...",
                        payloadLength = payload.Length
                    });
                }

                return isValid;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error validating Wise webhook signature");
                return false;
            }
        }

        public async Task ProcessWebhookEventAsync(string eventType, JsonElement webhookData, string rawPayload)
        {
            try
            {
                _logger.LogInformation("Processing Wise webhook event type: {EventType}", eventType);

                switch (eventType?.ToLowerInvariant())
                {
                    case "transfers#state-change":
                        await HandleTransferStateChangeAsync(webhookData, rawPayload);
                        break;

                    case "balances#credit":
                        await HandleBalanceCreditAsync(webhookData, rawPayload);
                        break;

                    case "balances#debit":
                        await HandleBalanceDebitAsync(webhookData, rawPayload);
                        break;

                    default:
                        _logger.LogWarning("Unknown Wise webhook event type: {EventType}", eventType);
                        await HandleUnknownEventAsync(eventType, webhookData, rawPayload);
                        break;
                }

                await _auditTrail.LogAsync("WiseWebhookProcessed", new
                {
                    eventType,
                    timestamp = DateTime.UtcNow,
                    success = true
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing Wise webhook event: {EventType}", eventType);
                
                await _auditTrail.LogAsync("WiseWebhookProcessingError", new
                {
                    eventType,
                    error = ex.Message,
                    timestamp = DateTime.UtcNow
                });

                throw;
            }
        }

        private async Task HandleTransferStateChangeAsync(JsonElement webhookData, string rawPayload)
        {
            try
            {
                var transferId = webhookData.TryGetProperty("resource", out var resource) 
                              && resource.TryGetProperty("id", out var id) 
                    ? id.GetInt64() 
                    : webhookData.TryGetProperty("data", out var data) 
                              && data.TryGetProperty("resource", out var dataResource)
                              && dataResource.TryGetProperty("id", out var dataId)
                    ? dataId.GetInt64()
                    : 0;

                var currentState = webhookData.TryGetProperty("resource", out var res)
                                && res.TryGetProperty("status", out var status)
                    ? status.GetString()
                    : webhookData.TryGetProperty("data", out var dt)
                                && dt.TryGetProperty("current_state", out var state)
                    ? state.GetString()
                    : "unknown";

                _logger.LogInformation("Wise transfer {TransferId} state changed to: {State}", transferId, currentState);

                await _auditTrail.LogAsync("WiseTransferStateChange", new
                {
                    transferId,
                    currentState,
                    timestamp = DateTime.UtcNow,
                    rawPayload
                });

                await PublishEventWithFailoverAsync("wise.transfer.state_change", new
                {
                    transferId,
                    currentState,
                    timestamp = DateTime.UtcNow,
                    eventType = "transfers#state-change"
                });

                _logger.LogInformation("Successfully processed Wise transfer state change for transfer {TransferId}", transferId);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error handling Wise transfer state change");
                throw;
            }
        }

        private async Task HandleBalanceCreditAsync(JsonElement webhookData, string rawPayload)
        {
            try
            {
                var amount = webhookData.TryGetProperty("data", out var data)
                          && data.TryGetProperty("amount", out var amt)
                    ? amt.GetDecimal()
                    : webhookData.TryGetProperty("resource", out var resource)
                          && resource.TryGetProperty("amount", out var resAmt)
                    ? resAmt.GetDecimal()
                    : 0m;

                var currency = webhookData.TryGetProperty("data", out var dt)
                            && dt.TryGetProperty("currency", out var curr)
                    ? curr.GetString()
                    : webhookData.TryGetProperty("resource", out var res)
                            && res.TryGetProperty("currency", out var resCurr)
                    ? resCurr.GetString()
                    : "UNKNOWN";

                _logger.LogInformation("Wise balance credited: {Amount} {Currency}", amount, currency);

                await _auditTrail.LogAsync("WiseBalanceCredit", new
                {
                    amount,
                    currency,
                    timestamp = DateTime.UtcNow,
                    rawPayload
                });

                await PublishEventWithFailoverAsync("wise.balance.credit", new
                {
                    amount,
                    currency,
                    timestamp = DateTime.UtcNow,
                    eventType = "balances#credit"
                });

                _logger.LogInformation("Successfully processed Wise balance credit: {Amount} {Currency}", amount, currency);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error handling Wise balance credit");
                throw;
            }
        }

        private async Task HandleBalanceDebitAsync(JsonElement webhookData, string rawPayload)
        {
            try
            {
                var amount = webhookData.TryGetProperty("data", out var data)
                          && data.TryGetProperty("amount", out var amt)
                    ? amt.GetDecimal()
                    : webhookData.TryGetProperty("resource", out var resource)
                          && resource.TryGetProperty("amount", out var resAmt)
                    ? resAmt.GetDecimal()
                    : 0m;

                var currency = webhookData.TryGetProperty("data", out var dt)
                            && dt.TryGetProperty("currency", out var curr)
                    ? curr.GetString()
                    : webhookData.TryGetProperty("resource", out var res)
                            && res.TryGetProperty("currency", out var resCurr)
                    ? resCurr.GetString()
                    : "UNKNOWN";

                _logger.LogInformation("Wise balance debited: {Amount} {Currency}", amount, currency);

                await _auditTrail.LogAsync("WiseBalanceDebit", new
                {
                    amount,
                    currency,
                    timestamp = DateTime.UtcNow,
                    rawPayload
                });

                await PublishEventWithFailoverAsync("wise.balance.debit", new
                {
                    amount,
                    currency,
                    timestamp = DateTime.UtcNow,
                    eventType = "balances#debit"
                });

                _logger.LogInformation("Successfully processed Wise balance debit: {Amount} {Currency}", amount, currency);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error handling Wise balance debit");
                throw;
            }
        }

        private async Task HandleUnknownEventAsync(string eventType, JsonElement webhookData, string rawPayload)
        {
            _logger.LogWarning("Received unknown Wise webhook event type: {EventType}", eventType);

            await _auditTrail.LogAsync("WiseWebhookUnknownEvent", new
            {
                eventType,
                timestamp = DateTime.UtcNow,
                rawPayload
            });

            await PublishEventWithFailoverAsync("wise.unknown_event", new
            {
                eventType,
                timestamp = DateTime.UtcNow,
                data = webhookData
            });
        }

        private async Task PublishEventWithFailoverAsync(string eventName, object eventData)
        {
            const int maxRetries = 3;
            var baseDelay = TimeSpan.FromMilliseconds(200);

            for (int attempt = 1; attempt <= maxRetries; attempt++)
            {
                try
                {
                    await _messageBus.PublishAsync(eventName, eventData);
                    _logger.LogDebug("Published {EventName} to message bus (attempt {Attempt})", eventName, attempt);
                    return;
                }
                catch (Exception ex) when (attempt < maxRetries)
                {
                    var delay = baseDelay * Math.Pow(2, attempt - 1);
                    _logger.LogWarning(ex, "Message bus publish attempt {Attempt}/{MaxRetries} failed for {EventName}, retrying in {Delay}ms",
                        attempt, maxRetries, eventName, delay.TotalMilliseconds);
                    await Task.Delay(delay);
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "All {MaxRetries} message bus publish attempts failed for {EventName}, persisting to audit trail for recovery",
                        maxRetries, eventName);

                    await _auditTrail.LogAsync("WiseWebhookPublishFailover", new
                    {
                        eventName,
                        eventData,
                        failedAttempts = maxRetries,
                        timestamp = DateTime.UtcNow,
                        requiresManualReplay = true,
                        error = ex.Message
                    });

                    await _messageBus.PublishSecurityEventAsync("wise.publish.failure", new
                    {
                        eventName,
                        error = ex.Message,
                        timestamp = DateTime.UtcNow,
                        severity = "HIGH"
                    });
                }
            }
        }
    }
}
