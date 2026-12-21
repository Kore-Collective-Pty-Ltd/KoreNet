using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Azure.Identity;
using Azure.Security.KeyVault.Secrets;
using Microsoft.Extensions.Logging;
using Stripe;

namespace Common.Fabric.Payments.Adapters.Stripe
{
    public sealed class StripePaymentGateway : IPaymentGateway
    {
        private readonly SecretClient _secretClient;
        private readonly ILogger<StripePaymentGateway> _logger;
        private string? _cachedApiKey;

        private const string VaultUri = "https://koreconfigsa.vault.azure.net/";
        private const string SecretName = "STRIPE-SECRET-KEY";

        public StripePaymentGateway(ILogger<StripePaymentGateway> logger)
        {
            _logger = logger;
            _secretClient = new SecretClient(new Uri(VaultUri), global::Common.Fabric.Security.AzureCredentialFactory.Create());
        }

        private async Task<string> GetApiKeyAsync(CancellationToken ct)
        {
            if (_cachedApiKey is not null) return _cachedApiKey;
            _logger.LogInformation("[STRIPE] Fetching Stripe secret key from Key Vault {VaultUri}/{SecretName}", VaultUri, SecretName);
            var secret = await _secretClient.GetSecretAsync(SecretName, cancellationToken: ct);
            _cachedApiKey = secret.Value.Value
                ?? throw new InvalidOperationException($"Key Vault secret '{SecretName}' is null or empty.");
            return _cachedApiKey;
        }

        public async Task<PaymentResult> ExecutePaymentAsync(PaymentRequest request, CancellationToken ct = default)
        {
            if (request.Method != PaymentMethod.StripeCard)
            {
                return new PaymentResult(false, string.Empty, "Invalid method for Stripe", "Stripe");
            }

            var apiKey = await GetApiKeyAsync(ct);
            StripeConfiguration.ApiKey = apiKey;

            var options = new PaymentIntentCreateOptions
            {
                Amount = (long)(request.Amount * 100m),
                Currency = request.Currency,
                PaymentMethodTypes = new List<string> { "card" },
                Description = request.Description,
                ReceiptEmail = request.CustomerEmail
            };

            var service = new PaymentIntentService();
            var intent = await service.CreateAsync(options, cancellationToken: ct);
            _logger.LogInformation("[STRIPE] PaymentIntent created: {IntentId}", intent.Id);
            return new PaymentResult(true, intent.Id, "PaymentIntent created", "Stripe", intent.ClientSecret);
        }
    }
}
