using KoreNet.API.Utilities;
using KoreNet.API.Models;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Security;
using global::Common.Fabric.Messaging;
using System.Text.Json;
using System.Security.Cryptography;
using System.Text;

namespace KoreNet.API.Services
{
    public class SettlementRelayService : ISettlementRelayService
    {
        private readonly IMessageBus _messageBus;
        private readonly IAuditTrail _auditTrail;
        private readonly IEncryptionService _encryptionService;
        private readonly ILogger<SettlementRelayService> _logger;
        private readonly Dictionary<string, SettlementEndpoint> _settlementEndpoints;
        private readonly HttpClient _httpClient;
        private readonly IVaultWithdrawalService _vaultWithdrawal;
        private readonly ITreasuryReservationService _reservation;

        public SettlementRelayService(
            IMessageBus messageBus,
            IAuditTrail auditTrail,
            IEncryptionService encryptionService,
            ILogger<SettlementRelayService> logger,
            HttpClient httpClient,
            IVaultWithdrawalService vaultWithdrawal,
            ITreasuryReservationService reservation)
        {
            _messageBus = messageBus;
            _auditTrail = auditTrail;
            _encryptionService = encryptionService;
            _logger = logger;
            _httpClient = httpClient;
            _vaultWithdrawal = vaultWithdrawal;
            _reservation = reservation;
            _settlementEndpoints = InitializeSettlementEndpoints();
        }

        public async Task RelayMessageAsync(SettlementMessage message)
        {
            try
            {
                await _auditTrail.LogAsync("settlement_message_relay", new
                {
                    message.Type,
                    message.Region,
                    message.PaymentId
                });

                await _messageBus.PublishAsync($"settlement.{message.Region}.{message.Type}", message);

                if (_settlementEndpoints.TryGetValue(message.Region, out var endpoint))
                {
                    await ForwardToExternalSettlementAsync(message, endpoint);
                }

                _logger.LogInformation("Settlement message relayed: {Type} for region {Region}",
                    message.Type, message.Region);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Settlement relay failed - continuing without relay (non-critical)");
            }
        }

        public async Task<bool> ValidateWebhookSignatureAsync(SettlementWebhookRequest request)
        {
            try
            {
                if (string.IsNullOrEmpty(request.Signature))
                {
                    _logger.LogWarning("Webhook signature missing");
                    return false;
                }

                var region = ExtractRegionFromPaymentId(request.PaymentId);

                if (!_settlementEndpoints.TryGetValue(region, out var endpoint))
                {
                    _logger.LogWarning("No settlement endpoint configured for region {Region}", region);
                    return false;
                }

                var payload = JsonSerializer.Serialize(new
                {
                    request.EventType,
                    request.PaymentId,
                    request.Status,
                    request.SettlementReference,
                    request.Timestamp
                }, new JsonSerializerOptions { PropertyNamingPolicy = JsonNamingPolicy.CamelCase });

                var isValid = ValidateHmacSignature(payload, request.Signature, endpoint.WebhookSecret);

                await _auditTrail.LogAsync("webhook_signature_validation", new
                {
                    request.PaymentId,
                    region,
                    isValid
                });

                return isValid;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error validating webhook signature");
                return false;
            }
        }

        public async Task ProcessIncomingSettlementAsync(SettlementWebhookRequest request)
        {
            try
            {
                await _auditTrail.LogAsync("incoming_settlement_processing", new
                {
                    request.EventType,
                    request.PaymentId,
                    request.Status,
                    hasBeneficiaryMetadata = request.Metadata?.ContainsKey("beneficiary_vault_id") == true
                });

                if (request.Metadata != null && 
                    request.Metadata.ContainsKey("beneficiary_vault_id") &&
                    request.Status == "completed" &&
                    request.Data != null)
                {
                    var vaultId = request.Metadata["beneficiary_vault_id"];
                    var beneficiaryAccount = request.Metadata.GetValueOrDefault("beneficiary_account", "");
                    var beneficiaryName = request.Metadata.GetValueOrDefault("beneficiary_name", "");
                    var currency = request.Metadata.GetValueOrDefault("beneficiary_currency", "USD");

                    decimal amount = 0;
                    if (request.Data is IDictionary<string, object> dataDict)
                    {
                        if (dataDict.ContainsKey("Amount"))
                        {
                            var amountValue = dataDict["Amount"];
                            if (amountValue is long amountLong)
                            {
                                amount = amountLong / 100m;
                            }
                            else if (amountValue is decimal amountDecimal)
                            {
                                amount = amountDecimal;
                            }
                        }
                        else if (dataDict.ContainsKey("amount"))
                        {
                            var amountValue = dataDict["amount"];
                            if (amountValue is long amountLong)
                            {
                                amount = amountLong / 100m;
                            }
                            else if (amountValue is decimal amountDecimal)
                            {
                                amount = amountDecimal;
                            }
                        }
                    }

                    if (amount > 0)
                    {
                        await _auditTrail.LogAsync("vault_withdrawal_triggered", new
                        {
                            vaultId = LogSanitizer.MaskVaultId(vaultId),
                            amount,
                            currency,
                            beneficiaryAccount = LogSanitizer.MaskAccountNumber(beneficiaryAccount),
                            beneficiaryName = LogSanitizer.MaskBeneficiaryName(beneficiaryName),
                            paymentId = LogSanitizer.SanitizeForLog(request.PaymentId)
                        });

                        // Resolve or auto-create a committed reservation.
                        // Preferred: the webhook's Metadata contains "reservation_id" set by the
                        // originating payment flow. Fallback: auto-prepare+commit using PaymentId
                        // as the idempotency key so webhook replays are safe.
                        var reservationId = request.Metadata?.GetValueOrDefault("reservation_id");

                        if (string.IsNullOrWhiteSpace(reservationId))
                        {
                            var idem = $"settlement-relay:{request.PaymentId}";
                            var cmd  = new PrepareReservationCommand(
                                VaultId        : vaultId,
                                Currency       : currency,
                                Amount         : amount,
                                IdempotencyKey : idem,
                                CorrelationId  : request.PaymentId);

                            var prep = await _reservation.PrepareReservationAsync(cmd);
                            await _reservation.CommitReservationAsync(
                                prep.Reservation.ReservationId, request.PaymentId);
                            reservationId = prep.Reservation.ReservationId;

                            _logger.LogInformation(
                                "SETTLEMENT_RELAY_AUTO_RESERVATION reservationId={ReservationId} paymentId={PaymentId}",
                                reservationId, LogSanitizer.SanitizeForLog(request.PaymentId));
                        }

                        var withdrawalResult = await _vaultWithdrawal.ExecuteWithdrawalAsync(
                            vaultId,
                            amount,
                            currency,
                            beneficiaryAccount,
                            beneficiaryName,
                            request.SettlementReference ?? request.PaymentId,
                            reservationId
                        );

                        if (withdrawalResult.Success)
                        {
                            await _auditTrail.LogAsync("vault_withdrawal_completed", new
                            {
                                transactionId = withdrawalResult.TransactionId,
                                vaultId = LogSanitizer.MaskVaultId(withdrawalResult.VaultId),
                                amount = withdrawalResult.Amount,
                                pdfPath = "[REDACTED]"
                            });

                            _logger.LogInformation(
                                "Vault withdrawal completed: {TransactionId} - {Amount} {Currency} from vault {MaskedVaultId}",
                                withdrawalResult.TransactionId,
                                withdrawalResult.Amount,
                                withdrawalResult.Currency,
                                LogSanitizer.MaskVaultId(withdrawalResult.VaultId)
                            );
                        }
                        else
                        {
                            _logger.LogError(
                                "Vault withdrawal failed: {SanitizedError} for vault {MaskedVaultId}",
                                LogSanitizer.SanitizeForLog(withdrawalResult.Error ?? "Unknown error"),
                                LogSanitizer.MaskVaultId(vaultId)
                            );
                        }
                    }
                }

                var settlementMessage = new SettlementMessage
                {
                    Type = $"webhook_{request.EventType}",
                    Region = ExtractRegionFromPaymentId(request.PaymentId),
                    PaymentId = request.PaymentId,
                    Timestamp = request.Timestamp,
                    Data = new
                    {
                        request.Status,
                        request.SettlementReference,
                        request.Data
                    }
                };

                await RelayMessageAsync(settlementMessage);
                await UpdatePaymentStatusFromWebhook(request);

                _logger.LogInformation("Processed incoming settlement webhook for payment {PaymentId}",
                    request.PaymentId);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing incoming settlement");
                throw;
            }
        }

        public async Task<SettlementStatus> GetSettlementStatusAsync(string settlementReference)
        {
            try
            {
                await _auditTrail.LogAsync("settlement_status_check", new { settlementReference });

                var region = ExtractRegionFromSettlementReference(settlementReference);

                if (!_settlementEndpoints.TryGetValue(region, out var endpoint) || !endpoint.IsActive)
                    throw new InvalidOperationException($"No active settlement endpoint for region '{region}' (reference: {settlementReference})");

                var request = new HttpRequestMessage(HttpMethod.Get, $"{endpoint.Url}/status/{Uri.EscapeDataString(settlementReference)}");
                request.Headers.Authorization = new System.Net.Http.Headers.AuthenticationHeaderValue("Bearer", endpoint.AuthToken);

                var response = await _httpClient.SendAsync(request);
                response.EnsureSuccessStatusCode();

                var result = await response.Content.ReadFromJsonAsync<SettlementStatus>();
                return result ?? throw new InvalidOperationException($"Empty settlement status response for reference {settlementReference}");
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting settlement status for {SettlementReference}", settlementReference);
                throw;
            }
        }

        public async Task RegisterSettlementEndpointAsync(string region, string endpointUrl, string authToken)
        {
            try
            {
                await _auditTrail.LogAsync("settlement_endpoint_registration", new { region, endpointUrl });

                var endpoint = new SettlementEndpoint
                {
                    Region = region,
                    Url = endpointUrl,
                    AuthToken = authToken,
                    WebhookSecret = GenerateWebhookSecret(),
                    IsActive = true,
                    RegisteredAt = DateTime.UtcNow
                };

                _settlementEndpoints[region] = endpoint;

                _logger.LogInformation("Registered settlement endpoint for region {Region}: {Url}",
                    region, endpointUrl);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error registering settlement endpoint");
                throw;
            }
        }

        private async Task ForwardToExternalSettlementAsync(SettlementMessage message, SettlementEndpoint endpoint)
        {
            try
            {
                var payload = JsonSerializer.Serialize(message, new JsonSerializerOptions
                {
                    PropertyNamingPolicy = JsonNamingPolicy.CamelCase
                });

                var request = new HttpRequestMessage(HttpMethod.Post, endpoint.Url)
                {
                    Content = new StringContent(payload, Encoding.UTF8, "application/json")
                };

                request.Headers.Add("Authorization", $"Bearer {endpoint.AuthToken}");
                request.Headers.Add("X-Settlement-Region", endpoint.Region);
                request.Headers.Add("X-Message-Type", message.Type);

                var response = await _httpClient.SendAsync(request);

                if (!response.IsSuccessStatusCode)
                {
                    _logger.LogWarning("Failed to forward settlement message to {Url}: {StatusCode}",
                        endpoint.Url, response.StatusCode);
                }
                else
                {
                    _logger.LogInformation("Successfully forwarded settlement message to {Region} endpoint",
                        endpoint.Region);
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error forwarding to external settlement");
                throw;
            }
        }

        private bool ValidateHmacSignature(string payload, string signature, string secret)
        {
            try
            {
                using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(secret));
                var computedHash = hmac.ComputeHash(Encoding.UTF8.GetBytes(payload));
                var computedSignature = Convert.ToBase64String(computedHash);

                // Constant-time compare — a plain string.Equals leaks timing.
                return CryptographicOperations.FixedTimeEquals(
                    Encoding.UTF8.GetBytes(signature.Trim()),
                    Encoding.UTF8.GetBytes(computedSignature));
            }
            catch
            {
                return false;
            }
        }

        private string ExtractRegionFromPaymentId(string paymentId)
        {
            if (paymentId.StartsWith("uk_")) return "UK";
            if (paymentId.StartsWith("eu_")) return "EU";
            if (paymentId.StartsWith("us_")) return "US";
            if (paymentId.StartsWith("au_")) return "AU";
            if (paymentId.StartsWith("ca_")) return "CA";
            if (paymentId.StartsWith("sg_")) return "SG";
            if (paymentId.StartsWith("hk_")) return "HK";
            if (paymentId.StartsWith("jp_")) return "JP";

            return "UK";
        }

        private string ExtractRegionFromSettlementReference(string settlementReference)
        {
            if (settlementReference.Contains("_UK_")) return "UK";
            if (settlementReference.Contains("_EU_")) return "EU";
            if (settlementReference.Contains("_US_")) return "US";
            if (settlementReference.Contains("_AU_")) return "AU";
            if (settlementReference.Contains("_CA_")) return "CA";
            if (settlementReference.Contains("_SG_")) return "SG";
            if (settlementReference.Contains("_HK_")) return "HK";
            if (settlementReference.Contains("_JP_")) return "JP";

            return "UK";
        }

        private async Task UpdatePaymentStatusFromWebhook(SettlementWebhookRequest request)
        {
            var statusUpdate = new
            {
                PaymentId = request.PaymentId,
                Status = request.Status,
                SettlementReference = request.SettlementReference,
                UpdatedAt = request.Timestamp
            };

            await _messageBus.PublishAsync("payment.status.updated", statusUpdate);
        }

        private string GenerateWebhookSecret()
        {
            using var rng = RandomNumberGenerator.Create();
            var bytes = new byte[32];
            rng.GetBytes(bytes);
            return Convert.ToBase64String(bytes);
        }

        private Dictionary<string, SettlementEndpoint> InitializeSettlementEndpoints()
        {
            var endpoints = new Dictionary<string, SettlementEndpoint>();

            var regions = new[] { "UK", "EU", "US", "AU", "CA", "SG", "HK", "JP" };

            foreach (var region in regions)
            {
                var urlKey = $"Settlement:{region}:Url";
                var tokenKey = $"Settlement:{region}:AuthToken";
                var secretKey = $"Settlement:{region}:WebhookSecret";

                var url = Environment.GetEnvironmentVariable(urlKey) ?? GetDefaultSettlementUrl(region);
                var authToken = Environment.GetEnvironmentVariable(tokenKey) ?? GenerateTemporaryToken();
                var webhookSecret = Environment.GetEnvironmentVariable(secretKey) ?? GenerateWebhookSecret();

                if (!string.IsNullOrEmpty(url))
                {
                    endpoints[region] = new SettlementEndpoint
                    {
                        Region = region,
                        Url = url,
                        AuthToken = authToken,
                        WebhookSecret = webhookSecret,
                        IsActive = true,
                        RegisteredAt = DateTime.UtcNow
                    };
                }
            }

            return endpoints;
        }

        private string GetDefaultSettlementUrl(string region)
        {
            return region switch
            {
                "UK" => "https://settlement.openbanking.org.uk/webhooks",
                "EU" => "https://settlement.psd2.eu/webhooks",
                "US" => "https://settlement.nacha.org/webhooks",
                "AU" => "https://settlement.cdr.gov.au/webhooks",
                "CA" => "https://settlement.payments.ca/webhooks",
                "SG" => "https://settlement.mas.gov.sg/webhooks",
                "HK" => "https://settlement.hkma.gov.hk/webhooks",
                "JP" => "https://settlement.boj.or.jp/webhooks",
                _ => string.Empty
            };
        }

        private string GenerateTemporaryToken()
        {
            using var rng = RandomNumberGenerator.Create();
            var bytes = new byte[16];
            rng.GetBytes(bytes);
            return $"temp_{Convert.ToBase64String(bytes)}";
        }

        public async Task ProcessBankTransferSettlementAsync(SettlementMessage message)
        {
            try
            {
                await _auditTrail.LogAsync("bank_transfer_settlement_processing", new
                {
                    message.Type,
                    message.PaymentId,
                    message.Amount
                });

                switch (message.Type)
                {
                    case "swift_mt103":
                        await ProcessSWIFTSettlementAsync(message);
                        break;
                    case "absa_settlement":
                        await ProcessABSASettlementAsync(message);
                        break;
                    default:
                        await ProcessStandardBankSettlementAsync(message);
                        break;
                }

                _logger.LogInformation("Bank transfer settlement processed: {Type} for payment {PaymentId}",
                    message.Type, message.PaymentId);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing bank transfer settlement");
                throw;
            }
        }

        private async Task ProcessSWIFTSettlementAsync(SettlementMessage message)
        {
            await _auditTrail.LogAsync("swift_mt103_settlement", new
            {
                message.PaymentId,
                message.Data
            });

            var swiftEndpoint = _settlementEndpoints.GetValueOrDefault("SWIFT") ??
                new SettlementEndpoint
                {
                    Region = "SWIFT",
                    Url = "https://swift.korenet.cloud/mt103",
                    IsActive = true
                };

            await ForwardToExternalSettlementAsync(message, swiftEndpoint);
        }

        private async Task ProcessABSASettlementAsync(SettlementMessage message)
        {
            await _auditTrail.LogAsync("absa_core_banking_settlement", new
            {
                message.PaymentId,
                message.Data
            });

            var absaEndpoint = _settlementEndpoints.GetValueOrDefault("ABSA") ??
                new SettlementEndpoint
                {
                    Region = "ZA",
                    Url = "https://absa.korenet.cloud/settlement",
                    IsActive = true
                };

            await ForwardToExternalSettlementAsync(message, absaEndpoint);
        }

        /// <summary>
        /// Process ABSA OpenBanking webhook for bank payment status updates.
        /// This is called when ABSA sends payment status callbacks (ACK, credit confirmation, etc.)
        /// and updates the escrow smart contract accordingly.
        /// </summary>
        public async Task<AbsaWebhookResult> ProcessAbsaOpenBankingWebhookAsync(AbsaOpenBankingWebhook webhook)
        {
            _logger.LogInformation("Processing ABSA OpenBanking webhook: {EventType} for UETR {Uetr}",
                webhook.EventType, webhook.Uetr);

            var result = new AbsaWebhookResult
            {
                Uetr = webhook.Uetr,
                ProcessedAt = DateTime.UtcNow
            };

            try
            {
                await _auditTrail.LogAsync("absa_openbanking_webhook_received", new
                {
                    webhook.EventType,
                    webhook.Uetr,
                    webhook.KoreId,
                    webhook.Status,
                    webhook.BankReference,
                    webhook.Amount,
                    webhook.Currency,
                    webhook.Timestamp
                });

                // Create settlement message for internal processing
                var settlementMessage = new SettlementMessage
                {
                    Type = "ABSA_OPENBANKING_UPDATE",
                    Region = "ZA",
                    PaymentId = webhook.KoreId ?? webhook.Uetr,
                    Amount = webhook.Amount,
                    Currency = webhook.Currency,
                    Timestamp = webhook.Timestamp,
                    Data = new
                    {
                        webhook.EventType,
                        webhook.Uetr,
                        webhook.KoreId,
                        webhook.Status,
                        webhook.BankReference,
                        webhook.CreditConfirmed,
                        webhook.ValueDate,
                        webhook.BeneficiaryAccount,
                        webhook.BeneficiaryName
                    }
                };

                // Relay to internal message bus for other services to consume
                await RelayMessageAsync(settlementMessage);

                // Publish specific event for escrow smart contract update
                await _messageBus.PublishAsync("escrow.bank.status.updated", new
                {
                    EventType = webhook.EventType,
                    Uetr = webhook.Uetr,
                    KoreId = webhook.KoreId,
                    Status = webhook.Status,
                    BankReference = webhook.BankReference,
                    CreditConfirmed = webhook.CreditConfirmed,
                    Amount = webhook.Amount,
                    Currency = webhook.Currency,
                    Timestamp = webhook.Timestamp,
                    Source = "ABSA_OPENBANKING"
                });

                result.Success = true;
                result.Status = webhook.Status;
                result.Message = $"ABSA webhook processed: {webhook.EventType}";

                _logger.LogInformation("ABSA OpenBanking webhook processed successfully for UETR {Uetr}", webhook.Uetr);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing ABSA OpenBanking webhook for UETR {Uetr}", webhook.Uetr);
                throw;
            }
        }

        /// <summary>
        /// Validate ABSA OpenBanking webhook signature using LICK authentication.
        /// </summary>
        public bool ValidateAbsaWebhookSignature(string payload, string signature, string timestamp)
        {
            try
            {
                if (string.IsNullOrEmpty(signature) || string.IsNullOrEmpty(timestamp))
                {
                    _logger.LogWarning("ABSA webhook signature or timestamp missing");
                    return false;
                }

                // LICK signature format: HMAC-SHA256(payload + "\n" + timestamp)
                var message = $"{payload}\n{timestamp}";
                var absaWebhookSecret = Environment.GetEnvironmentVariable("ABSA_WEBHOOK_SECRET") ?? 
                    Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY") ?? "";

                if (string.IsNullOrEmpty(absaWebhookSecret))
                {
                    _logger.LogWarning("ABSA webhook secret not configured");
                    return false;
                }

                // Replay window: when the timestamp is unix seconds/milliseconds it
                // must sit inside ±300s. Non-numeric timestamps still authenticate via
                // the signature itself (the signature binds the timestamp verbatim).
                if (long.TryParse(timestamp.Trim(), out var ts))
                {
                    var tsMs = ts < 100_000_000_000L ? ts * 1000 : ts;
                    if (Math.Abs(DateTimeOffset.UtcNow.ToUnixTimeMilliseconds() - tsMs) > 300_000)
                    {
                        _logger.LogWarning("ABSA webhook rejected: stale timestamp");
                        return false;
                    }
                }

                using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(absaWebhookSecret));
                var computedHash = hmac.ComputeHash(Encoding.UTF8.GetBytes(message));
                var computedSignature = BitConverter.ToString(computedHash).Replace("-", "").ToLowerInvariant();

                // Constant-time compare — a plain string.Equals leaks timing.
                var isValid = CryptographicOperations.FixedTimeEquals(
                    Encoding.ASCII.GetBytes(computedSignature),
                    Encoding.ASCII.GetBytes(signature.Trim().ToLowerInvariant()));

                _logger.LogInformation("ABSA webhook signature validation: {IsValid}", isValid);

                return isValid;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error validating ABSA webhook signature");
                return false;
            }
        }

        private async Task ProcessStandardBankSettlementAsync(SettlementMessage message)
        {
            await _auditTrail.LogAsync("standard_bank_settlement", new
            {
                message.PaymentId,
                message.Data
            });

            var endpoint = _settlementEndpoints.GetValueOrDefault(message.Region) ??
                new SettlementEndpoint
                {
                    Region = message.Region,
                    Url = $"https://banking.{message.Region.ToLower()}.korenet.cloud/settlement",
                    IsActive = true
                };

            await ForwardToExternalSettlementAsync(message, endpoint);
        }

        public async Task ProcessStripeWebhookAsync(Stripe.Event stripeEvent, string payload)
        {
            _logger.LogInformation("Processing Stripe webhook in settlement relay: {EventType} - {EventId}",
                stripeEvent.Type, stripeEvent.Id);

            try
            {
                var settlementData = new
                {
                    Source = "Stripe",
                    EventType = stripeEvent.Type,
                    EventId = stripeEvent.Id,
                    Payload = payload,
                    ProcessedAt = DateTime.UtcNow,
                    Data = stripeEvent.Data?.Object
                };

                await _auditTrail.LogAsync("stripe_webhook_settlement", settlementData);

                var settlementMessage = new SettlementMessage
                {
                    Type = $"stripe_{stripeEvent.Type}",
                    Region = "STRIPE",
                    PaymentId = ExtractPaymentIdFromStripeEvent(stripeEvent),
                    Timestamp = DateTime.UtcNow,
                    Data = settlementData
                };

                await RelayMessageAsync(settlementMessage);

                _logger.LogInformation("Successfully processed Stripe webhook in settlement relay: {EventId}", stripeEvent.Id);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing Stripe webhook in settlement relay");
                throw;
            }
        }

        private string ExtractPaymentIdFromStripeEvent(Stripe.Event stripeEvent)
        {
            try
            {
                if (stripeEvent.Data?.Object is Stripe.PaymentIntent paymentIntent)
                {
                    return paymentIntent.Id;
                }
                if (stripeEvent.Data?.Object is Stripe.Charge charge)
                {
                    return charge.PaymentIntentId ?? charge.Id;
                }
                if (stripeEvent.Data?.Object is Stripe.Invoice invoice)
                {
                    return invoice.PaymentIntentId ?? invoice.Id;
                }
                return stripeEvent.Id;
            }
            catch
            {
                return stripeEvent.Id;
            }
        }
    }

    public class SettlementEndpoint
    {
        public string Region { get; set; } = string.Empty;
        public string Url { get; set; } = string.Empty;
        public string AuthToken { get; set; } = string.Empty;
        public string WebhookSecret { get; set; } = string.Empty;
        public bool IsActive { get; set; }
        public DateTime RegisteredAt { get; set; }
    }
}
