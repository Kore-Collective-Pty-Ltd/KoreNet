using System;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Azure.Identity;
using Azure.Security.KeyVault.Secrets;
using Common.Fabric.Audit;
using EmiratesIslamicBank.Module.Models;
using Microsoft.Extensions.Logging;

namespace EmiratesIslamicBank.Module.Services
{
    /// <summary>
    /// Emirates Islamic Bank Webhook Service
    /// Handles incoming webhooks from EIB for settlement status updates
    /// Updates KoreNet smart contract state based on bank confirmations
    /// </summary>
    public interface IEIBWebhookService
    {
        Task<bool> ProcessWebhookAsync(EIBWebhookPayload payload, CancellationToken ct = default);
        bool ValidateWebhookSignature(string payload, string signature, string timestamp);
    }

    public class EIBWebhookService : IEIBWebhookService
    {
        private readonly ILogger<EIBWebhookService> _logger;
        private readonly IAuditTrail _auditTrail;
        private string _webhookSecretKey = string.Empty;

        public EIBWebhookService(
            ILogger<EIBWebhookService> logger,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            LoadConfiguration();
        }

        private void LoadConfiguration()
        {
            try
            {
                var keyVaultUrl = "https://koreconfigsa.vault.azure.net/";
                var client = new SecretClient(new Uri(keyVaultUrl), new DefaultAzureCredential());

                try
                {
                    var webhookSecretSecret = client.GetSecret("EIB-WEBHOOK-SECRET");
                    _webhookSecretKey = webhookSecretSecret.Value.Value;
                    _logger.LogInformation("EIB Webhook Service: Configuration loaded from Azure Key Vault");
                }
                catch (Exception ex)
                {
                    _logger.LogWarning("EIB Webhook Service: Could not load webhook secret from Key Vault: {Message}", ex.Message);
                }
            }
            catch (Exception ex)
            {
                _logger.LogError("EIB Webhook Service: Failed to connect to Azure Key Vault: {Message}", ex.Message);
            }
        }

        public async Task<bool> ProcessWebhookAsync(EIBWebhookPayload payload, CancellationToken ct = default)
        {
            _logger.LogInformation(
                "EIB Webhook: Processing {EventType} for transaction {TransactionId}",
                payload.EventType, payload.TransactionId);

            try
            {
                // Log the webhook event
                await _auditTrail.LogAsync("EIB.Webhook.Received", new
                {
                    EventType = payload.EventType,
                    TransactionId = payload.TransactionId,
                    BankReference = payload.BankReference,
                    Status = payload.Status,
                    Timestamp = payload.Timestamp
                });

                // Process based on event type
                switch (payload.EventType.ToLowerInvariant())
                {
                    case "payment.completed":
                        await HandlePaymentCompletedAsync(payload, ct);
                        break;

                    case "payment.failed":
                        await HandlePaymentFailedAsync(payload, ct);
                        break;

                    case "payment.pending":
                        await HandlePaymentPendingAsync(payload, ct);
                        break;

                    case "payment.acknowledged":
                        await HandlePaymentAcknowledgedAsync(payload, ct);
                        break;

                    case "balance.updated":
                        await HandleBalanceUpdatedAsync(payload, ct);
                        break;

                    default:
                        _logger.LogWarning("EIB Webhook: Unknown event type {EventType}", payload.EventType);
                        break;
                }

                return true;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "EIB Webhook: Failed to process webhook for {TransactionId}", payload.TransactionId);

                await _auditTrail.LogAsync("EIB.Webhook.ProcessingFailed", new
                {
                    EventType = payload.EventType,
                    TransactionId = payload.TransactionId,
                    Error = ex.Message
                });

                return false;
            }
        }

        private async Task HandlePaymentCompletedAsync(EIBWebhookPayload payload, CancellationToken ct)
        {
            _logger.LogInformation(
                "EIB Webhook: Payment completed for {TransactionId} - Bank Ref: {BankReference}",
                payload.TransactionId, payload.BankReference);

            // Update smart contract state - funds can now be marked as settled
            // This is the bank confirmation that triggers the escrow release
            await _auditTrail.LogAsync("EIB.Settlement.Completed", new
            {
                TransactionId = payload.TransactionId,
                BankReference = payload.BankReference,
                Status = "SETTLED",
                SettledAt = payload.Timestamp,
                UniversalSettlementUsed = false
            });

            // The actual smart contract update would be done here
            // This webhook confirms the bank has completed the transfer
            _logger.LogInformation(
                "EIB: Bank confirmed settlement for {TransactionId} - Ready for escrow release",
                payload.TransactionId);
        }

        private async Task HandlePaymentFailedAsync(EIBWebhookPayload payload, CancellationToken ct)
        {
            _logger.LogWarning(
                "EIB Webhook: Payment failed for {TransactionId} - Status: {Status}",
                payload.TransactionId, payload.StatusCode);

            await _auditTrail.LogAsync("EIB.Settlement.Failed", new
            {
                TransactionId = payload.TransactionId,
                BankReference = payload.BankReference,
                Status = "FAILED",
                StatusCode = payload.StatusCode,
                FailedAt = payload.Timestamp
            });

            // Trigger rollback/escalation workflow
            _logger.LogWarning(
                "EIB: Bank rejected settlement for {TransactionId} - Triggering escalation",
                payload.TransactionId);
        }

        private async Task HandlePaymentPendingAsync(EIBWebhookPayload payload, CancellationToken ct)
        {
            _logger.LogInformation(
                "EIB Webhook: Payment pending for {TransactionId}",
                payload.TransactionId);

            await _auditTrail.LogAsync("EIB.Settlement.Pending", new
            {
                TransactionId = payload.TransactionId,
                BankReference = payload.BankReference,
                Status = "PENDING",
                UpdatedAt = payload.Timestamp
            });
        }

        private async Task HandlePaymentAcknowledgedAsync(EIBWebhookPayload payload, CancellationToken ct)
        {
            _logger.LogInformation(
                "EIB Webhook: Payment acknowledged for {TransactionId}",
                payload.TransactionId);

            await _auditTrail.LogAsync("EIB.Settlement.Acknowledged", new
            {
                TransactionId = payload.TransactionId,
                BankReference = payload.BankReference,
                Status = "ACKNOWLEDGED",
                AcknowledgedAt = payload.Timestamp
            });
        }

        private async Task HandleBalanceUpdatedAsync(EIBWebhookPayload payload, CancellationToken ct)
        {
            _logger.LogInformation(
                "EIB Webhook: Balance updated for account related to {TransactionId}",
                payload.TransactionId);

            await _auditTrail.LogAsync("EIB.Balance.Updated", new
            {
                TransactionId = payload.TransactionId,
                UpdatedAt = payload.Timestamp,
                Data = payload.Data
            });
        }

        public bool ValidateWebhookSignature(string payload, string signature, string timestamp)
        {
            if (string.IsNullOrEmpty(_webhookSecretKey))
            {
                // Fail closed: an unsigned/unverifiable webhook must never be
                // treated as bank-originated settlement evidence.
                _logger.LogError("EIB Webhook: Secret key not configured - rejecting webhook (fail closed)");
                return false;
            }

            try
            {
                // EIB uses HMAC-SHA256 signature: HMAC(payload + timestamp, secret)
                var signaturePayload = payload + timestamp;
                using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(_webhookSecretKey));
                var computedHash = hmac.ComputeHash(Encoding.UTF8.GetBytes(signaturePayload));
                var computedSignature = BitConverter.ToString(computedHash).Replace("-", "").ToLowerInvariant();

                var isValid = computedSignature.Equals(signature, StringComparison.OrdinalIgnoreCase);

                if (!isValid)
                {
                    _logger.LogWarning("EIB Webhook: Signature validation failed");
                }

                return isValid;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "EIB Webhook: Error validating signature");
                return false;
            }
        }
    }
}
