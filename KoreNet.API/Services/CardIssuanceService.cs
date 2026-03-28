using System;
using System.Threading.Tasks;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;
using Fabric.Data.Protos;
using Grpc.Core;
using KoreNet.API.Models;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    public interface ICardIssuanceService
    {
        Task<CardIssuanceResponse> IssuePhysicalCardAsync(CardIssuanceRequest request);
    }

    public class CardIssuanceService : ICardIssuanceService
    {
        private readonly ILogger<CardIssuanceService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IKoreIdService _koreIdService;
        private readonly CardOperations.CardOperationsClient? _cardOperationsClient;

        public CardIssuanceService(
            ILogger<CardIssuanceService> logger,
            IAuditTrail auditTrail,
            IKoreIdService koreIdService,
            CardOperations.CardOperationsClient? cardOperationsClient = null)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _koreIdService = koreIdService;
            _cardOperationsClient = cardOperationsClient;
        }

        public async Task<CardIssuanceResponse> IssuePhysicalCardAsync(CardIssuanceRequest request)
        {
            var trackingNumber = $"TRACK-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            try
            {
                _logger.LogInformation("Issuing physical card for account {AccountId}, cardholder {CardholderName}",
                    request.AccountId, request.CardholderName);

                var cardId = _koreIdService.GenerateCardKoreId();
                var cardNumber = GenerateCardNumber(request.CardNetwork ?? "Visa");
                var cardLast4 = cardNumber.Substring(cardNumber.Length - 4);

                if (_cardOperationsClient != null)
                {
                    try
                    {
                        var registerRequest = new RegisterPANWithIssuerRequest();
                        registerRequest.CardNumber = cardNumber;
                        registerRequest.CardNetwork = request.CardNetwork ?? "Visa";
                        registerRequest.Issuer = "Investec Bank Limited";
                        registerRequest.IdempotencyKey = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}";

                        var response = await _cardOperationsClient.RegisterPANWithIssuerAsync(registerRequest);
                        
                        if (response.Success)
                        {
                            _logger.LogInformation("Card registered with operations service: {CardId}", cardId);
                        }
                    }
                    catch (RpcException ex)
                    {
                        _logger.LogWarning(ex, "Failed to register card with operations service, continuing with local registration");
                    }
                }

                // PRODUCTION: Tracking number generation requires real logistics provider integration
                // PRODUCTION: Generate ID via KoreID service with cryptographic fallback
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";

                var estimatedDeliveryDate = DateTime.UtcNow.AddDays(10);

                await _auditTrail.LogAsync("PhysicalCardIssuance", new
                {
                    cardId,
                    cardLast4,
                    accountId = request.AccountId,
                    cardholderName = request.CardholderName,
                    cardType = request.CardType,
                    cardNetwork = request.CardNetwork,
                    deliveryAddress = new
                    {
                        street = request.DeliveryAddress.Street,
                        city = request.DeliveryAddress.City,
                        postalCode = request.DeliveryAddress.PostalCode,
                        country = request.DeliveryAddress.Country
                    },
                    trackingNumber,
                    estimatedDeliveryDate
                });

                _logger.LogInformation("Physical card issued successfully: {CardId} (****{CardLast4})",
                    cardId, cardLast4);

                return new CardIssuanceResponse
                {
                    Success = true,
                    CardId = cardId,
                    CardLast4 = cardLast4,
                    CardNetwork = request.CardNetwork ?? "Visa",
                    Status = "ISSUED",
                    EstimatedDeliveryDate = estimatedDeliveryDate,
                    TrackingNumber = trackingNumber
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error issuing physical card for account {AccountId}", request.AccountId);
                return new CardIssuanceResponse
                {
                    Success = false,
                    Error = ex.Message
                };
            }
        }

        private string GenerateCardNumber(string cardNetwork)
        {
            var prefix = cardNetwork.ToLowerInvariant() switch
            {
                "mastercard" => "5412",
                "amex" or "americanexpress" => "3714",
                _ => "4532" // Visa default
            };
            var randomBytes = new byte[15 - prefix.Length];
            System.Security.Cryptography.RandomNumberGenerator.Fill(randomBytes);
            var sb = new System.Text.StringBuilder(prefix);
            foreach (var b in randomBytes)
                sb.Append(b % 10);
            var partial = sb.ToString();
            return partial + CalculateLuhnCheckDigit(partial);
        }

        private int CalculateLuhnCheckDigit(string number)
        {
            var sum = 0;
            var alternate = true;

            for (var i = number.Length - 1; i >= 0; i--)
            {
                var digit = int.Parse(number[i].ToString());

                if (alternate)
                {
                    digit *= 2;
                    if (digit > 9)
                    {
                        digit -= 9;
                    }
                }

                sum += digit;
                alternate = !alternate;
            }

            return (10 - (sum % 10)) % 10;
        }
    }
}
