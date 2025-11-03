using KoreCard.Module.Models;
using Common.Fabric.Services;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using Microsoft.Extensions.Logging;
using Microsoft.EntityFrameworkCore;
using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using System.Security.Cryptography;
using System.Text;

namespace KoreCard.Module.Services
{
    public class CardIssuanceService : ICardIssuanceService
    {
        private readonly FabricDbContext _dbContext;
        private readonly IKoreIdService _koreIdService;
        private readonly IAuditTrail _auditTrail;
        private readonly IEncryptionService _encryption;
        private readonly ILogger<CardIssuanceService> _logger;
        private readonly ICardNetworkIntegrationService _networkIntegration;

        public CardIssuanceService(
            FabricDbContext dbContext,
            IKoreIdService koreIdService,
            IAuditTrail auditTrail,
            IEncryptionService encryption,
            ILogger<CardIssuanceService> logger,
            ICardNetworkIntegrationService networkIntegration)
        {
            _dbContext = dbContext;
            _koreIdService = koreIdService;
            _auditTrail = auditTrail;
            _encryption = encryption;
            _logger = logger;
            _networkIntegration = networkIntegration;
        }

        public async Task<CardProduct> CreateCardProductAsync(CreateCardProductRequest request)
        {
            try
            {
                var productKoreId = _koreIdService.GenerateEntityKoreId();

                _logger.LogInformation("Creating card product {ProductKoreId} with BIN {BinRange} for network {Network}",
                    productKoreId, request.BinRange, request.Network);

                await _auditTrail.LogAsync("CardProductCreation", new
                {
                    productKoreId,
                    binRange = request.BinRange,
                    network = request.Network.ToString(),
                    type = request.Type.ToString(),
                    currency = request.Currency,
                    multiCurrencyEnabled = request.MultiCurrencyEnabled
                });

                var product = new CardProduct
                {
                    ProductKoreId = productKoreId,
                    BinRange = request.BinRange,
                    Network = request.Network,
                    Type = request.Type,
                    Currency = request.Currency,
                    MultiCurrencyEnabled = request.MultiCurrencyEnabled,
                    ProductName = request.ProductName,
                    CreatedAt = DateTime.UtcNow,
                    ProductConfig = request.ProductConfig
                };

                return product;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error creating card product: {Message}", ex.Message);
                await _auditTrail.LogAsync("CardProductCreationError", new { error = ex.Message, request });
                throw;
            }
        }

        public async Task<Card> IssueVirtualCardAsync(IssueVirtualCardRequest request)
        {
            try
            {
                var cardKoreId = _koreIdService.GenerateCardKoreId();
                var pan = GenerateVirtualPan(request.ProductId);
                var cvv = GenerateCvv();
                var expiryDate = DateTime.UtcNow.AddYears(3);

                _logger.LogInformation("Issuing virtual card {CardKoreId} for holder {HolderKoreId}",
                    cardKoreId, request.HolderKoreId);

                var panHash = await _encryption.GenerateHashAsync(pan);
                var last4 = pan.Substring(pan.Length - 4);

                var cardRecord = new CardRecord
                {
                    Id = cardKoreId,
                    CardNumberHash = panHash,
                    CardLast4 = last4,
                    CardNetwork = DetermineNetworkFromBin(pan),
                    VaultId = null,
                    IsPrimaryFunding = false,
                    Balance = 0,
                    Currency = request.Currency,
                    AvailableBalance = 0,
                    PendingBalance = 0,
                    IsActive = false,
                    IsLocked = false,
                    DailyLimit = request.SpendingLimit,
                    ThreeDSecureEnabled = true,
                    ContactlessEnabled = true,
                    OnlineTransactionsEnabled = true,
                    InternationalTransactionsEnabled = true,
                    AtmWithdrawalsEnabled = false,
                    LedgerSyncEnabled = true,
                    BalanceSyncEnabled = true,
                    CreatedAt = DateTime.UtcNow,
                    LastModified = DateTime.UtcNow,
                    AuditTrail = $"Virtual card issued for holder {request.HolderKoreId}"
                };

                _dbContext.CardRecords.Add(cardRecord);
                await _dbContext.SaveChangesAsync();

                await _networkIntegration.RegisterCardWithNetworkAsync(cardKoreId, pan, cvv, expiryDate);

                await _auditTrail.LogAsync("VirtualCardIssued", new
                {
                    cardKoreId,
                    holderKoreId = request.HolderKoreId,
                    productId = request.ProductId,
                    currency = request.Currency,
                    last4
                });

                return new Card
                {
                    CardKoreId = cardKoreId,
                    ProductKoreId = request.ProductId,
                    HolderKoreId = request.HolderKoreId,
                    Type = CardType.Virtual,
                    Network = ParseCardNetwork(cardRecord.CardNetwork),
                    Status = CardStatus.Pending,
                    Last4 = last4,
                    ExpiryMonth = expiryDate.Month.ToString("D2"),
                    ExpiryYear = expiryDate.Year.ToString().Substring(2),
                    Balance = 0,
                    Currency = request.Currency,
                    CreatedAt = DateTime.UtcNow,
                    Metadata = request.Metadata
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error issuing virtual card: {Message}", ex.Message);
                await _auditTrail.LogAsync("VirtualCardIssuanceError", new { error = ex.Message, request });
                throw;
            }
        }

        public async Task<Card> IssuePhysicalCardAsync(IssuePhysicalCardRequest request)
        {
            try
            {
                var cardKoreId = _koreIdService.GenerateCardKoreId();
                var pan = GeneratePhysicalPan(request.ProductId);
                var cvv = GenerateCvv();
                var expiryDate = DateTime.UtcNow.AddYears(5);

                _logger.LogInformation("Issuing physical card {CardKoreId} for holder {HolderKoreId}",
                    cardKoreId, request.HolderKoreId);

                var panHash = await _encryption.GenerateHashAsync(pan);
                var last4 = pan.Substring(pan.Length - 4);

                var cardRecord = new CardRecord
                {
                    Id = cardKoreId,
                    CardNumberHash = panHash,
                    CardLast4 = last4,
                    CardNetwork = DetermineNetworkFromBin(pan),
                    VaultId = null,
                    IsPrimaryFunding = false,
                    Balance = 0,
                    Currency = request.Currency,
                    AvailableBalance = 0,
                    PendingBalance = 0,
                    IsActive = false,
                    IsLocked = false,
                    ThreeDSecureEnabled = true,
                    ContactlessEnabled = true,
                    OnlineTransactionsEnabled = true,
                    InternationalTransactionsEnabled = true,
                    AtmWithdrawalsEnabled = true,
                    LedgerSyncEnabled = true,
                    BalanceSyncEnabled = true,
                    CreatedAt = DateTime.UtcNow,
                    LastModified = DateTime.UtcNow,
                    AuditTrail = $"Physical card issued for holder {request.HolderKoreId}, shipping to {request.ShippingAddress.City}, {request.ShippingAddress.Country}"
                };

                _dbContext.CardRecords.Add(cardRecord);
                await _dbContext.SaveChangesAsync();

                await _networkIntegration.RegisterCardWithNetworkAsync(cardKoreId, pan, cvv, expiryDate);
                await _networkIntegration.RequestCardFulfillmentAsync(cardKoreId, request.ShippingAddress);

                await _auditTrail.LogAsync("PhysicalCardIssued", new
                {
                    cardKoreId,
                    holderKoreId = request.HolderKoreId,
                    productId = request.ProductId,
                    currency = request.Currency,
                    last4,
                    shippingAddress = request.ShippingAddress
                });

                return new Card
                {
                    CardKoreId = cardKoreId,
                    ProductKoreId = request.ProductId,
                    HolderKoreId = request.HolderKoreId,
                    Type = CardType.Physical,
                    Network = ParseCardNetwork(cardRecord.CardNetwork),
                    Status = CardStatus.Pending,
                    Last4 = last4,
                    ExpiryMonth = expiryDate.Month.ToString("D2"),
                    ExpiryYear = expiryDate.Year.ToString().Substring(2),
                    Balance = 0,
                    Currency = request.Currency,
                    CreatedAt = DateTime.UtcNow,
                    Metadata = request.Metadata
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error issuing physical card: {Message}", ex.Message);
                await _auditTrail.LogAsync("PhysicalCardIssuanceError", new { error = ex.Message, request });
                throw;
            }
        }

        private string GenerateVirtualPan(string productId)
        {
            var random = new Random();
            var bin = "4532";
            var accountNumber = random.Next(100000000, 999999999).ToString();
            var panWithoutChecksum = bin + accountNumber;
            var checksum = CalculateLuhnChecksum(panWithoutChecksum);
            return panWithoutChecksum + checksum;
        }

        private string GeneratePhysicalPan(string productId)
        {
            var random = new Random();
            var bin = "5425";
            var accountNumber = random.Next(100000000, 999999999).ToString();
            var panWithoutChecksum = bin + accountNumber;
            var checksum = CalculateLuhnChecksum(panWithoutChecksum);
            return panWithoutChecksum + checksum;
        }

        private string GenerateCvv()
        {
            var random = new Random();
            return random.Next(100, 999).ToString();
        }

        private int CalculateLuhnChecksum(string number)
        {
            int sum = 0;
            bool alternate = true;
            for (int i = number.Length - 1; i >= 0; i--)
            {
                int digit = int.Parse(number[i].ToString());
                if (alternate)
                {
                    digit *= 2;
                    if (digit > 9) digit -= 9;
                }
                sum += digit;
                alternate = !alternate;
            }
            return (10 - (sum % 10)) % 10;
        }

        private string DetermineNetworkFromBin(string pan)
        {
            if (pan.StartsWith("4")) return "Visa";
            if (pan.StartsWith("5")) return "MasterCard";
            if (pan.StartsWith("34") || pan.StartsWith("37")) return "Amex";
            if (pan.StartsWith("6011") || pan.StartsWith("65")) return "Discover";
            if (pan.StartsWith("62")) return "UnionPay";
            return "Unknown";
        }

        private CardNetwork ParseCardNetwork(string network)
        {
            return network switch
            {
                "Visa" => CardNetwork.Visa,
                "MasterCard" => CardNetwork.Mastercard,
                "Amex" => CardNetwork.Amex,
                "Discover" => CardNetwork.Discover,
                "UnionPay" => CardNetwork.UnionPay,
                _ => CardNetwork.Visa
            };
        }
    }

    public interface ICardNetworkIntegrationService
    {
        Task RegisterCardWithNetworkAsync(string cardKoreId, string pan, string cvv, DateTime expiryDate);
        Task RequestCardFulfillmentAsync(string cardKoreId, ShippingAddress address);
    }

    public class CardNetworkIntegrationService : ICardNetworkIntegrationService
    {
        private readonly ILogger<CardNetworkIntegrationService> _logger;
        private readonly IAuditTrail _auditTrail;

        public CardNetworkIntegrationService(
            ILogger<CardNetworkIntegrationService> logger,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _auditTrail = auditTrail;
        }

        public async Task RegisterCardWithNetworkAsync(string cardKoreId, string pan, string cvv, DateTime expiryDate)
        {
            _logger.LogInformation("Registering card {CardKoreId} with card network", cardKoreId);
            
            await _auditTrail.LogAsync("CardNetworkRegistration", new
            {
                cardKoreId,
                last4 = pan.Substring(pan.Length - 4),
                expiryDate = expiryDate.ToString("yyyy-MM-dd")
            });

            await Task.Delay(100);
        }

        public async Task RequestCardFulfillmentAsync(string cardKoreId, ShippingAddress address)
        {
            _logger.LogInformation("Requesting card fulfillment for {CardKoreId} to {City}, {Country}",
                cardKoreId, address.City, address.Country);

            await _auditTrail.LogAsync("CardFulfillmentRequested", new
            {
                cardKoreId,
                shippingAddress = address
            });

            await Task.Delay(100);
        }
    }
}
