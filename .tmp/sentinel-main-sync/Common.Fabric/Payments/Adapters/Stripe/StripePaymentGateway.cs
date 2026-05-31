using System;
using System.Collections.Generic;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Configuration;
using Stripe;

namespace Common.Fabric.Payments.Adapters.Stripe
{
    public sealed class StripePaymentGateway : IPaymentGateway
    {
        private readonly string _apiKey;

        public StripePaymentGateway(IConfiguration configuration)
        {
            _apiKey = configuration["Stripe:SecretKey"] ?? Environment.GetEnvironmentVariable("STRIPE_API_KEY")
                      ?? throw new InvalidOperationException("Stripe secret key is missing"); // Production: operation guard
            StripeConfiguration.ApiKey = _apiKey;
        }

        public async Task<PaymentResult> ExecutePaymentAsync(PaymentRequest request, CancellationToken ct = default)
        {
            if (request.Method != PaymentMethod.StripeCard)
            {
                return new PaymentResult(false, string.Empty, "Invalid method for Stripe", "Stripe");
            }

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
            return new PaymentResult(true, intent.Id, "PaymentIntent created", "Stripe", intent.ClientSecret);
        }
    }
}
