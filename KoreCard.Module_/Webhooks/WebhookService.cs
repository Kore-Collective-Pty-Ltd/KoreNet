using Microsoft.Extensions.Logging;
using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;

namespace KoreCard.Module.Webhooks
{
    public class WebhookService : IWebhookService
    {
        private readonly IHttpClientFactory _httpClientFactory;
        private readonly ILogger<WebhookService> _logger;
        private readonly string _webhookBaseUrl;

        public WebhookService(
            IHttpClientFactory httpClientFactory,
            ILogger<WebhookService> logger,
            Microsoft.Extensions.Configuration.IConfiguration configuration)
        {
            _httpClientFactory = httpClientFactory;
            _logger = logger;
            _webhookBaseUrl = configuration["Webhooks:BaseUrl"] ?? "https://webhooks.korenet.cloud/v1";
        }

        public async Task SendTransactionAuthorizedWebhookAsync(string transactionId, string cardId, decimal amount, string currency, string responseCode, Dictionary<string, object> merchant)
        {
            try
            {
                var payload = new
                {
                    @event = "transaction.authorized",
                    timestamp = DateTime.UtcNow,
                    data = new
                    {
                        transactionId,
                        cardId,
                        amount,
                        currency,
                        responseCode,
                        merchant
                    }
                };

                await SendWebhookAsync("transaction.authorized", payload);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error sending transaction.authorized webhook for transaction {TransactionId}", transactionId);
            }
        }

        public async Task SendTransactionSettledWebhookAsync(string transactionId, decimal finalAmount, string settlementDate)
        {
            try
            {
                var payload = new
                {
                    @event = "transaction.settled",
                    timestamp = DateTime.UtcNow,
                    data = new
                    {
                        transactionId,
                        finalAmount,
                        settlementDate
                    }
                };

                await SendWebhookAsync("transaction.settled", payload);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error sending transaction.settled webhook for transaction {TransactionId}", transactionId);
            }
        }

        public async Task SendCardStatusUpdatedWebhookAsync(string cardId, string previousStatus, string newStatus, string reason)
        {
            try
            {
                var payload = new
                {
                    @event = "card.status.updated",
                    timestamp = DateTime.UtcNow,
                    data = new
                    {
                        cardId,
                        previousStatus,
                        newStatus,
                        reason
                    }
                };

                await SendWebhookAsync("card.status.updated", payload);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error sending card.status.updated webhook for card {CardId}", cardId);
            }
        }

        public async Task SendKycCheckCompletedWebhookAsync(string checkId, string customerId, string status)
        {
            try
            {
                var payload = new
                {
                    @event = "kyc.check.completed",
                    timestamp = DateTime.UtcNow,
                    data = new
                    {
                        checkId,
                        customerId,
                        status
                    }
                };

                await SendWebhookAsync("kyc.check.completed", payload);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error sending kyc.check.completed webhook for check {CheckId}", checkId);
            }
        }

        public async Task SendFraudAlertTriggeredWebhookAsync(string alertId, string cardId, string transactionId, double riskScore, string ruleTriggered)
        {
            try
            {
                var payload = new
                {
                    @event = "fraud.alert.triggered",
                    timestamp = DateTime.UtcNow,
                    data = new
                    {
                        alertId,
                        cardId,
                        transactionId,
                        riskScore,
                        ruleTriggered
                    }
                };

                await SendWebhookAsync("fraud.alert.triggered", payload);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error sending fraud.alert.triggered webhook for alert {AlertId}", alertId);
            }
        }

        private async Task SendWebhookAsync(string eventType, object payload)
        {
            try
            {
                var client = _httpClientFactory.CreateClient("WebhookClient");
                var json = JsonSerializer.Serialize(payload);
                var content = new StringContent(json, Encoding.UTF8, "application/json");

                _logger.LogInformation("Sending webhook {EventType} to {Url}", eventType, _webhookBaseUrl);

                var response = await client.PostAsync($"{_webhookBaseUrl}/webhooks", content);

                if (response.IsSuccessStatusCode)
                {
                    _logger.LogInformation("Webhook {EventType} sent successfully", eventType);
                }
                else
                {
                    _logger.LogWarning("Webhook {EventType} failed with status {StatusCode}", eventType, response.StatusCode);
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error sending webhook {EventType}: {Message}", eventType, ex.Message);
            }
        }
    }
}
