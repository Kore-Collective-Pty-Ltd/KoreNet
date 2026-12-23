using KoreNet.API.Utilities;
using Stripe;
using KoreNet.API.Models;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Security;
using global::Common.Fabric.Messaging;
using System.Text.Json;

namespace KoreNet.API.Services
{
    public interface IStripeWebhookService
    {
        Task<bool> ValidateWebhookSignatureAsync(string payload, string signature);
        /// <summary>
        /// Resolves the Stripe webhook signing secret: env STRIPE_WEBHOOK_SECRET,
        /// then configuration Stripe:WebhookSecret, then Key Vault
        /// STRIPE-WEBHOOK-SECRET (see KoreNet.API.Auth.WebhookSecretResolver).
        /// Returns null when nothing is provisioned (fail closed upstream).
        /// </summary>
        Task<string?> ResolveWebhookSecretAsync(CancellationToken ct = default);
        Task ProcessWebhookEventAsync(Event stripeEvent, string rawPayload);
        Task<StripePaymentStatus> GetPaymentStatusAsync(string paymentIntentId);
        Task HandlePaymentSucceededAsync(PaymentIntent paymentIntent);
        Task HandlePaymentFailedAsync(PaymentIntent paymentIntent);
    }

    public class StripeWebhookService : IStripeWebhookService
    {
        private readonly ISettlementRelayService _settlementRelay;
        private readonly IAuditTrail _auditTrail;
        private readonly IEncryptionService _encryptionService;
        private readonly IMessageBus _messageBus;
        private readonly ILogger<StripeWebhookService> _logger;
        private readonly IConfiguration _configuration;
        private readonly IBeneficiaryLookupService _beneficiaryLookup;
        private string? _webhookSecret;

        public StripeWebhookService(
            ISettlementRelayService settlementRelay,
            IAuditTrail auditTrail,
            IEncryptionService encryptionService,
            IMessageBus messageBus,
            ILogger<StripeWebhookService> logger,
            IConfiguration configuration,
            IBeneficiaryLookupService beneficiaryLookup)
        {
            _settlementRelay = settlementRelay;
            _auditTrail = auditTrail;
            _encryptionService = encryptionService;
            _messageBus = messageBus;
            _logger = logger;
            _configuration = configuration;
            _beneficiaryLookup = beneficiaryLookup;
            // Secret resolved env -> config now, lazily to Key Vault
            // (STRIPE-WEBHOOK-SECRET) on first use via ResolveWebhookSecretAsync.
            // Not thrown here so Key-Vault-only deployments still construct.
            _webhookSecret = Environment.GetEnvironmentVariable("STRIPE_WEBHOOK_SECRET") ??
                           configuration["Stripe:WebhookSecret"];

            StripeConfiguration.ApiKey = configuration["Stripe:SecretKey"] ??
                                       Environment.GetEnvironmentVariable("STRIPE_API_KEY") ??
                                       throw new InvalidOperationException("Stripe API key not configured"); // Production: operation guard
        }

        public async Task<string?> ResolveWebhookSecretAsync(CancellationToken ct = default)
        {
            if (!string.IsNullOrWhiteSpace(_webhookSecret))
                return _webhookSecret;

            _webhookSecret = await KoreNet.API.Auth.WebhookSecretResolver.ResolveAsync(
                "STRIPE_WEBHOOK_SECRET",
                "Stripe:WebhookSecret",
                "STRIPE-WEBHOOK-SECRET",
                _configuration,
                _logger,
                ct).ConfigureAwait(false);
            return _webhookSecret;
        }

        public async Task<bool> ValidateWebhookSignatureAsync(string payload, string signature)
        {
            var webhookSecret = await ResolveWebhookSecretAsync();
            if (string.IsNullOrWhiteSpace(webhookSecret))
            {
                _logger.LogError(
                    "Stripe webhook signature cannot be verified: no secret configured " +
                    "(STRIPE_WEBHOOK_SECRET / Stripe:WebhookSecret / Key Vault STRIPE-WEBHOOK-SECRET)");
                await _auditTrail.LogAsync("stripe_webhook_signature_validation", new
                {
                    isValid = false,
                    error = "webhook-secret-not-configured",
                    timestamp = DateTime.UtcNow
                });
                return false;
            }

            try
            {
                // Verifies the t=<ts>,v1=<sig> scheme over "{ts}.{payload}" with
                // a 300s timestamp tolerance (Stripe SDK default).
                EventUtility.ConstructEvent(payload, signature, webhookSecret);

                await _auditTrail.LogAsync("stripe_webhook_signature_validation", new
                {
                    isValid = true,
                    timestamp = DateTime.UtcNow
                });

                return true;
            }
            catch (StripeException ex)
            {
                _logger.LogWarning(ex, "Invalid Stripe webhook signature");

                await _auditTrail.LogAsync("stripe_webhook_signature_validation", new
                {
                    isValid = false,
                    error = ex.Message,
                    timestamp = DateTime.UtcNow
                });

                return false;
            }
        }

        public async Task ProcessWebhookEventAsync(Event stripeEvent, string rawPayload)
        {
            try
            {
                await _auditTrail.LogAsync("stripe_webhook_event_processing", new
                {
                    eventId = stripeEvent.Id,
                    eventType = stripeEvent.Type,
                    timestamp = stripeEvent.Created
                });

                switch (stripeEvent.Type)
                {
                    case Events.PaymentIntentSucceeded:
                        var successfulPayment = stripeEvent.Data.Object as PaymentIntent;
                        if (successfulPayment != null)
                        {
                            await HandlePaymentSucceededAsync(successfulPayment);
                        }
                        break;

                    case Events.PaymentIntentPaymentFailed:
                        var failedPayment = stripeEvent.Data.Object as PaymentIntent;
                        if (failedPayment != null)
                        {
                            await HandlePaymentFailedAsync(failedPayment);
                        }
                        break;

                    case Events.PaymentIntentCanceled:
                        var canceledPayment = stripeEvent.Data.Object as PaymentIntent;
                        if (canceledPayment != null)
                        {
                            await HandlePaymentCanceledAsync(canceledPayment);
                        }
                        break;

                    case Events.ChargeSucceeded:
                        var charge = stripeEvent.Data.Object as Charge;
                        if (charge != null)
                        {
                            await HandleChargeSucceededAsync(charge);
                        }
                        break;

                    case Events.InvoicePaymentSucceeded:
                        var invoice = stripeEvent.Data.Object as Invoice;
                        if (invoice != null)
                        {
                            await HandleInvoicePaymentSucceededAsync(invoice);
                        }
                        break;

                    default:
                        _logger.LogInformation("Unhandled Stripe webhook event type: {EventType}", stripeEvent.Type);
                        break;
                }

                await ForwardToSettlementRelayAsync(stripeEvent, rawPayload);

                _logger.LogInformation("Processed Stripe webhook event: {EventId} ({EventType})",
                    stripeEvent.Id, stripeEvent.Type);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing Stripe webhook event: {EventId}", stripeEvent.Id);
                throw;
            }
        }

        public async Task<StripePaymentStatus> GetPaymentStatusAsync(string paymentIntentId)
        {
            try
            {
                var service = new PaymentIntentService();
                var paymentIntent = await service.GetAsync(paymentIntentId);

                return new StripePaymentStatus
                {
                    PaymentIntentId = paymentIntent.Id,
                    Status = paymentIntent.Status,
                    Amount = paymentIntent.Amount,
                    Currency = paymentIntent.Currency,
                    Created = paymentIntent.Created,
                    LastUpdated = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting Stripe payment status for: {PaymentIntentId}", paymentIntentId);
                throw;
            }
        }

        public async Task HandlePaymentSucceededAsync(PaymentIntent paymentIntent)
        {
            try
            {
                await _auditTrail.LogAsync("stripe_payment_succeeded", new
                {
                    paymentIntentId = paymentIntent.Id,
                    amount = paymentIntent.Amount,
                    currency = paymentIntent.Currency,
                    customerId = paymentIntent.CustomerId
                });

                var settlementMessage = new SettlementMessage
                {
                    Type = "stripe_payment_succeeded",
                    Region = ExtractRegionFromPaymentIntent(paymentIntent),
                    PaymentId = paymentIntent.Id,
                    Amount = paymentIntent.Amount / 100m, // Convert from cents
                    Currency = paymentIntent.Currency.ToUpper(),
                    Timestamp = DateTime.UtcNow,
                    Data = new
                    {
                        paymentIntent.Id,
                        paymentIntent.Status,
                        paymentIntent.Amount,
                        paymentIntent.Currency,
                        paymentIntent.CustomerId,
                        paymentIntent.Description,
                        Charges = await GetPaymentIntentChargesAsync(paymentIntent.Id)
                    }
                };

                await _settlementRelay.RelayMessageAsync(settlementMessage);

                await _messageBus.PublishAsync("payment.stripe.succeeded", new
                {
                    PaymentIntentId = paymentIntent.Id,
                    Amount = paymentIntent.Amount / 100m,
                    Currency = paymentIntent.Currency,
                    CustomerId = paymentIntent.CustomerId,
                    Timestamp = DateTime.UtcNow
                });

                _logger.LogInformation("Handled successful Stripe payment: {PaymentIntentId}", paymentIntent.Id);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error handling successful Stripe payment: {PaymentIntentId}", paymentIntent.Id);
                throw;
            }
        }

        public async Task HandlePaymentFailedAsync(PaymentIntent paymentIntent)
        {
            try
            {
                await _auditTrail.LogAsync("stripe_payment_failed", new
                {
                    paymentIntentId = paymentIntent.Id,
                    amount = paymentIntent.Amount,
                    currency = paymentIntent.Currency,
                    customerId = paymentIntent.CustomerId,
                    lastPaymentError = paymentIntent.LastPaymentError?.Message
                });

                var settlementMessage = new SettlementMessage
                {
                    Type = "stripe_payment_failed",
                    Region = ExtractRegionFromPaymentIntent(paymentIntent),
                    PaymentId = paymentIntent.Id,
                    Amount = paymentIntent.Amount / 100m,
                    Currency = paymentIntent.Currency.ToUpper(),
                    Timestamp = DateTime.UtcNow,
                    Data = new
                    {
                        paymentIntent.Id,
                        paymentIntent.Status,
                        paymentIntent.Amount,
                        paymentIntent.Currency,
                        paymentIntent.CustomerId,
                        Error = paymentIntent.LastPaymentError?.Message,
                        ErrorCode = paymentIntent.LastPaymentError?.Code,
                        ErrorType = paymentIntent.LastPaymentError?.Type
                    }
                };

                await _settlementRelay.RelayMessageAsync(settlementMessage);

                await _messageBus.PublishAsync("payment.stripe.failed", new
                {
                    PaymentIntentId = paymentIntent.Id,
                    Amount = paymentIntent.Amount / 100m,
                    Currency = paymentIntent.Currency,
                    CustomerId = paymentIntent.CustomerId,
                    Error = paymentIntent.LastPaymentError?.Message,
                    Timestamp = DateTime.UtcNow
                });

                _logger.LogWarning("Handled failed Stripe payment: {PaymentIntentId} - {Error}",
                    paymentIntent.Id, paymentIntent.LastPaymentError?.Message);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error handling failed Stripe payment: {PaymentIntentId}", paymentIntent.Id);
                throw;
            }
        }

        private async Task HandlePaymentCanceledAsync(PaymentIntent paymentIntent)
        {
            await _auditTrail.LogAsync("stripe_payment_canceled", new
            {
                paymentIntentId = paymentIntent.Id,
                amount = paymentIntent.Amount,
                currency = paymentIntent.Currency,
                customerId = paymentIntent.CustomerId
            });

            await _messageBus.PublishAsync("payment.stripe.canceled", new
            {
                PaymentIntentId = paymentIntent.Id,
                Amount = paymentIntent.Amount / 100m,
                Currency = paymentIntent.Currency,
                CustomerId = paymentIntent.CustomerId,
                Timestamp = DateTime.UtcNow
            });
        }

        private async Task HandleChargeSucceededAsync(Charge charge)
        {
            await _auditTrail.LogAsync("stripe_charge_succeeded", new
            {
                chargeId = charge.Id,
                amount = charge.Amount,
                currency = charge.Currency,
                paymentIntentId = charge.PaymentIntentId
            });

            await _messageBus.PublishAsync("payment.stripe.charge.succeeded", new
            {
                ChargeId = charge.Id,
                PaymentIntentId = charge.PaymentIntentId,
                Amount = charge.Amount / 100m,
                Currency = charge.Currency,
                Timestamp = DateTime.UtcNow
            });
        }

        private async Task HandleInvoicePaymentSucceededAsync(Invoice invoice)
        {
            await _auditTrail.LogAsync("stripe_invoice_payment_succeeded", new
            {
                invoiceId = invoice.Id,
                amount = invoice.AmountPaid,
                currency = invoice.Currency,
                customerId = invoice.CustomerId
            });

            await _messageBus.PublishAsync("payment.stripe.invoice.succeeded", new
            {
                InvoiceId = invoice.Id,
                Amount = invoice.AmountPaid / 100m,
                Currency = invoice.Currency,
                CustomerId = invoice.CustomerId,
                Timestamp = DateTime.UtcNow
            });
        }

        private async Task ForwardToSettlementRelayAsync(Event stripeEvent, string rawPayload)
        {
            var webhookRequest = new SettlementWebhookRequest
            {
                EventType = stripeEvent.Type,
                PaymentId = ExtractPaymentIdFromEvent(stripeEvent),
                Status = ExtractStatusFromEvent(stripeEvent),
                SettlementReference = $"stripe_{stripeEvent.Id}",
                Timestamp = stripeEvent.Created,
                Signature = ComputeSignature(rawPayload),
                Data = stripeEvent.Data.Object as dynamic
            };

            var customerEmail = ExtractCustomerEmailFromEvent(stripeEvent);
            if (!string.IsNullOrEmpty(customerEmail))
            {
                var beneficiary = await _beneficiaryLookup.GetBeneficiaryDetailsAsync(customerEmail);
                if (beneficiary != null)
                {
                    webhookRequest.Metadata = new Dictionary<string, string>
                    {
                        ["beneficiary_vault_id"] = beneficiary.VaultId,
                        ["beneficiary_account"] = beneficiary.AccountNumber,
                        ["beneficiary_name"] = beneficiary.AccountHolderName,
                        ["beneficiary_bank"] = beneficiary.BankName,
                        ["beneficiary_branch"] = beneficiary.BranchCode,
                        ["beneficiary_swift"] = beneficiary.SwiftCode,
                        ["beneficiary_currency"] = beneficiary.Currency,
                        ["customer_email"] = customerEmail
                    };

                    await _auditTrail.LogAsync("beneficiary_lookup_success", new
                    {
                        customerEmail = LogSanitizer.MaskEmail(customerEmail),
                        vaultId = LogSanitizer.MaskVaultId(beneficiary.VaultId),
                        accountNumber = LogSanitizer.MaskAccountNumber(beneficiary.AccountNumber),
                        paymentId = LogSanitizer.SanitizeForLog(webhookRequest.PaymentId)
                    });
                }
            }

            await _settlementRelay.ProcessIncomingSettlementAsync(webhookRequest);
        }

        private string ExtractRegionFromPaymentIntent(PaymentIntent paymentIntent)
        {
            if (paymentIntent.Metadata?.ContainsKey("region") == true)
            {
                return paymentIntent.Metadata["region"];
            }

            return paymentIntent.Currency?.ToUpper() switch
            {
                "GBP" => "UK",
                "EUR" => "EU",
                "USD" => "US",
                "AUD" => "AU",
                "CAD" => "CA",
                "SGD" => "SG",
                "HKD" => "HK",
                "JPY" => "JP",
                _ => "US"
            };
        }

        private string ExtractPaymentIdFromEvent(Event stripeEvent)
        {
            return stripeEvent.Data.Object switch
            {
                PaymentIntent pi => pi.Id,
                Charge charge => charge.PaymentIntentId ?? charge.Id,
                Invoice invoice => invoice.PaymentIntentId ?? invoice.Id,
                _ => stripeEvent.Id
            };
        }

        private string ExtractStatusFromEvent(Event stripeEvent)
        {
            return stripeEvent.Type switch
            {
                Events.PaymentIntentSucceeded => "completed",
                Events.PaymentIntentPaymentFailed => "failed",
                Events.PaymentIntentCanceled => "canceled",
                Events.ChargeSucceeded => "completed",
                Events.InvoicePaymentSucceeded => "completed",
                _ => "processing"
            };
        }

        private async Task<object?> GetPaymentIntentChargesAsync(string paymentIntentId)
        {
            try
            {
                var chargeService = new ChargeService();
                var charges = await chargeService.ListAsync(new ChargeListOptions
                {
                    PaymentIntent = paymentIntentId
                });

                return charges.Data?.Select(c => new
                {
                    c.Id,
                    c.Amount,
                    c.Status,
                    c.Created,
                    c.BalanceTransactionId
                });
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Could not retrieve charges for PaymentIntent: {PaymentIntentId}", paymentIntentId);
                return null;
            }
        }

        private string ComputeSignature(string payload)
        {
            if (string.IsNullOrWhiteSpace(_webhookSecret))
                throw new InvalidOperationException("Stripe webhook secret not configured");
            using var hmac = new System.Security.Cryptography.HMACSHA256(
                System.Text.Encoding.UTF8.GetBytes(_webhookSecret));
            var hash = hmac.ComputeHash(System.Text.Encoding.UTF8.GetBytes(payload));
            return Convert.ToBase64String(hash);
        }

        private string ExtractCustomerEmailFromEvent(Event stripeEvent)
        {
            return stripeEvent.Data.Object switch
            {
                PaymentIntent pi => GetCustomerEmail(pi.CustomerId),
                Charge charge => GetCustomerEmail(charge.CustomerId),
                Invoice invoice => invoice.CustomerEmail ?? GetCustomerEmail(invoice.CustomerId),
                _ => string.Empty
            };
        }

        private string GetCustomerEmail(string? customerId)
        {
            if (string.IsNullOrEmpty(customerId))
                return string.Empty; // Production: empty string return

            try
            {
                var customerService = new CustomerService();
                var customer = customerService.Get(customerId);
                return customer?.Email ?? customerId;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Could not retrieve customer email for CustomerId: {CustomerId}", customerId);
                return customerId;
            }
        }
    }

    public class StripePaymentStatus
    {
        public string PaymentIntentId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public long Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime Created { get; set; }
        public DateTime LastUpdated { get; set; }
    }
}
