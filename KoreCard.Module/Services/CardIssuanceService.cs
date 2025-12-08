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
                    DailyLimit = request.SpendingLimit.HasValue ? (double?)request.SpendingLimit.Value : null,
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
                    Metadata = new Dictionary<string, object>(request.Metadata.Select(kvp => new KeyValuePair<string, object>(kvp.Key, kvp.Value)))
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
                    Metadata = new Dictionary<string, object>(request.Metadata.Select(kvp => new KeyValuePair<string, object>(kvp.Key, kvp.Value)))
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

        public async Task<Card> PairExternalCardAsync(PairExternalCardRequest request)
        {
            try
            {
                var cardKoreId = _koreIdService.GenerateCardKoreId();

                _logger.LogInformation("Pairing external card {CardKoreId} from provider {Provider} with vault {VaultId}",
                    cardKoreId, request.Provider, request.VaultId);

                var panHash = await _encryption.GenerateHashAsync(request.CardNumber);
                var cvvHash = await _encryption.GenerateHashAsync(request.Cvv);
                var last4 = request.CardNumber.Substring(request.CardNumber.Length - 4);

                var cardRecord = new CardRecord
                {
                    Id = cardKoreId,
                    CardNumberHash = panHash,
                    CardLast4 = last4,
                    CardNetwork = DetermineNetworkFromBin(request.CardNumber),
                    VaultId = request.VaultId,
                    IsPrimaryFunding = false,
                    Balance = 0,
                    Currency = "ZAR",
                    AvailableBalance = 0,
                    PendingBalance = 0,
                    IsActive = true,
                    IsLocked = false,
                    ThreeDSecureEnabled = false,
                    ContactlessEnabled = true,
                    OnlineTransactionsEnabled = true,
                    InternationalTransactionsEnabled = true,
                    AtmWithdrawalsEnabled = true,
                    LedgerSyncEnabled = true,
                    BalanceSyncEnabled = true,
                    CreatedAt = DateTime.UtcNow,
                    LastModified = DateTime.UtcNow,
                    AuditTrail = $"External card paired from {request.Provider} for cardholder {request.CardholderName}"
                };

                var pairingKoreId = _koreIdService.GeneratePairingKoreId();
                var pairingRecord = new CardVaultPairing
                {
                    Id = pairingKoreId,
                    CardId = cardKoreId,
                    VaultId = request.VaultId,
                    IsPrimaryFunding = request.IsPrimaryFunding ?? false,
                    PairingStatus = "ACTIVE",
                    PairedAt = DateTime.UtcNow,
                    AuditTrail = $"External card ****{last4} paired with vault {request.VaultId} from {request.Provider}"
                };

                _dbContext.CardRecords.Add(cardRecord);
                _dbContext.CardVaultPairings.Add(pairingRecord);
                await _dbContext.SaveChangesAsync();

                await _auditTrail.LogAsync("ExternalCardPaired", new
                {
                    cardKoreId,
                    pairingKoreId,
                    provider = request.Provider,
                    vaultId = request.VaultId,
                    cardholderName = request.CardholderName,
                    cardholderEmail = request.CardholderEmail,
                    bankAccount = request.BankAccount,
                    branchCode = request.BranchCode,
                    last4,
                    isPrimaryFunding = request.IsPrimaryFunding ?? false
                });

                var expiryParts = request.ExpiryDate.Split('/');
                var expiryMonth = expiryParts[0];
                var expiryYear = expiryParts[1];

                return new Card
                {
                    CardKoreId = cardKoreId,
                    ProductKoreId = $"{request.Provider}-external",
                    HolderKoreId = request.CardholderName,
                    Type = CardType.Physical,
                    Network = ParseCardNetwork(cardRecord.CardNetwork),
                    Status = CardStatus.Active,
                    Last4 = last4,
                    ExpiryMonth = expiryMonth,
                    ExpiryYear = expiryYear,
                    Balance = 0,
                    Currency = "ZAR",
                    CreatedAt = DateTime.UtcNow,
                    ActivatedAt = DateTime.UtcNow,
                    Metadata = new Dictionary<string, object>
                    {
                        ["provider"] = request.Provider,
                        ["vaultId"] = request.VaultId,
                        ["bankAccount"] = request.BankAccount ?? "",
                        ["branchCode"] = request.BranchCode ?? "",
                        ["cardholderEmail"] = request.CardholderEmail ?? ""
                    }
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error pairing external card: {Message}", ex.Message);
                await _auditTrail.LogAsync("ExternalCardPairingError", new { error = ex.Message, request });
                throw;
            }
        }

        public async Task<Dictionary<string, object>> Configure3DSecureAsync(string cardKoreId, Configure3DSecureRequest request)
        {
            try
            {
                _logger.LogInformation("Configuring 3D Secure for card {CardKoreId}", cardKoreId);

                var cardRecord = await _dbContext.CardRecords.FindAsync(cardKoreId);
                if (cardRecord == null)
                    throw new Exception($"Card {cardKoreId} not found");

                cardRecord.ThreeDSecureEnabled = request.Enabled;
                cardRecord.LastModified = DateTime.UtcNow;
                cardRecord.AuditTrail += $"\n3D Secure configured: {request.Enabled}, OTP delivery: {request.OtpDeliveryMethod}";

                await _dbContext.SaveChangesAsync();

                await _auditTrail.LogAsync("3DSecureConfigured", new
                {
                    cardKoreId,
                    enabled = request.Enabled,
                    otpDeliveryMethod = request.OtpDeliveryMethod,
                    otpEmail = request.OtpEmail,
                    otpPhone = request.OtpPhone
                });

                return new Dictionary<string, object>
                {
                    ["success"] = true,
                    ["cardKoreId"] = cardKoreId,
                    ["threeDSecureEnabled"] = request.Enabled,
                    ["otpDeliveryMethod"] = request.OtpDeliveryMethod,
                    ["otpEmail"] = request.OtpEmail ?? "",
                    ["otpPhone"] = request.OtpPhone ?? "",
                    ["configuredAt"] = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error configuring 3D Secure: {Message}", ex.Message);
                await _auditTrail.LogAsync("3DSecureConfigurationError", new { error = ex.Message, cardKoreId, request });
                throw;
            }
        }

        public async Task<Dictionary<string, object>> RegisterFundingSourceAsync(string cardKoreId, RegisterFundingSourceRequest request)
        {
            try
            {
                _logger.LogInformation("Registering funding source for card {CardKoreId} with vault {VaultId}",
                    cardKoreId, request.VaultId);

                var cardRecord = await _dbContext.CardRecords.FindAsync(cardKoreId);
                if (cardRecord == null)
                    throw new Exception($"Card {cardKoreId} not found");

                cardRecord.VaultId = request.VaultId;
                cardRecord.IsPrimaryFunding = request.IsPrimaryFunding;
                cardRecord.LastModified = DateTime.UtcNow;
                cardRecord.AuditTrail += $"\nFunding source registered: Vault {request.VaultId}, Primary: {request.IsPrimaryFunding}";

                if (request.EnableAutoTopUp)
                {
                    cardRecord.AuditTrail += $", Auto top-up enabled: threshold {request.AutoTopUpThreshold}, amount {request.AutoTopUpAmount}";
                }

                await _dbContext.SaveChangesAsync();

                await _auditTrail.LogAsync("FundingSourceRegistered", new
                {
                    cardKoreId,
                    vaultId = request.VaultId,
                    isPrimaryFunding = request.IsPrimaryFunding,
                    enableAutoTopUp = request.EnableAutoTopUp,
                    autoTopUpThreshold = request.AutoTopUpThreshold,
                    autoTopUpAmount = request.AutoTopUpAmount
                });

                return new Dictionary<string, object>
                {
                    ["success"] = true,
                    ["cardKoreId"] = cardKoreId,
                    ["vaultId"] = request.VaultId,
                    ["isPrimaryFunding"] = request.IsPrimaryFunding,
                    ["enableAutoTopUp"] = request.EnableAutoTopUp,
                    ["autoTopUpThreshold"] = request.AutoTopUpThreshold ?? 0,
                    ["autoTopUpAmount"] = request.AutoTopUpAmount ?? 0,
                    ["registeredAt"] = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error registering funding source: {Message}", ex.Message);
                await _auditTrail.LogAsync("FundingSourceRegistrationError", new { error = ex.Message, cardKoreId, request });
                throw;
            }
        }

        public async Task<Card> ImportCardAsync(Card card)
        {
            try
            {
                _logger.LogInformation("Importing card {CardKoreId}", card.CardKoreId);

                var cardRecord = new Fabric.Data.Data.Models.CardRecord
                {
                    Id = card.CardKoreId,
                    CardNumberHash = $"IMPORTED_{card.CardKoreId}",
                    CardLast4 = card.Last4,
                    CardNetwork = card.Network.ToString(),
                    VaultId = card.HolderKoreId,
                    IsPrimaryFunding = false,
                    Balance = (double)card.Balance,
                    Currency = card.Currency,
                    AvailableBalance = (double)card.Balance,
                    PendingBalance = 0,
                    IsActive = card.Status == CardStatus.Active,
                    IsLocked = card.Status == CardStatus.Suspended || card.Status == CardStatus.BlockedPermanent,
                    DailyLimit = 10000,
                    WeeklyLimit = 50000,
                    MonthlyLimit = 200000,
                    PerTransactionLimit = 5000,
                    AtmDailyLimit = 1000,
                    ThreeDSecureEnabled = true,
                    ContactlessEnabled = true,
                    OnlineTransactionsEnabled = true,
                    InternationalTransactionsEnabled = true,
                    AtmWithdrawalsEnabled = true,
                    LedgerSyncEnabled = true,
                    BalanceSyncEnabled = true,
                    CreatedAt = card.CreatedAt,
                    LastModified = DateTime.UtcNow,
                    AuditTrail = $"Imported from JSON at {DateTime.UtcNow:O}"
                };

                _dbContext.CardRecords.Add(cardRecord);
                await _dbContext.SaveChangesAsync();

                await _auditTrail.LogAsync("CardImported", new
                {
                    cardKoreId = card.CardKoreId,
                    holderEmail = card.Metadata?.GetValueOrDefault("holderEmail"),
                    importedAt = DateTime.UtcNow
                });

                return card;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error importing card {CardKoreId}: {Message}", card.CardKoreId, ex.Message);
                throw;
            }
        }

        public async Task<Card> GetCardAsync(string cardKoreId)
        {
            try
            {
                var cardRecord = await _dbContext.CardRecords
                    .FirstOrDefaultAsync(c => c.Id == cardKoreId);

                if (cardRecord == null)
                    return null;

                return new Card
                {
                    CardKoreId = cardRecord.Id,
                    ProductKoreId = "PRODUCT-" + cardRecord.CardNetwork,
                    HolderKoreId = cardRecord.VaultId ?? "UNKNOWN",
                    Type = CardType.Virtual,
                    Network = ParseCardNetwork(cardRecord.CardNetwork),
                    Status = cardRecord.IsActive ? CardStatus.Active : CardStatus.Pending,
                    Last4 = cardRecord.CardLast4,
                    ExpiryMonth = "12",
                    ExpiryYear = "28",
                    Balance = (decimal)cardRecord.Balance,
                    Currency = cardRecord.Currency,
                    CreatedAt = cardRecord.CreatedAt,
                    ActivatedAt = cardRecord.IsActive ? cardRecord.CreatedAt : null,
                    Metadata = new Dictionary<string, object>()
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error getting card {CardKoreId}: {Message}", cardKoreId, ex.Message);
                return null;
            }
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

            // PRODUCTION: Real card issuance operation via service
            await Task.CompletedTask;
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

            // PRODUCTION: Real card issuance operation via service
            await Task.CompletedTask;
        }
    }
}
