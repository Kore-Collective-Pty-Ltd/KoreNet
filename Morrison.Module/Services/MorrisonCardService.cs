using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using Common.Fabric.Security;
using Common.Fabric.Audit;
using Microsoft.Extensions.Logging;

namespace Morrison.Module.Services
{
    public interface IMorrisonCardService
    {
        Task<string> IssueKoreBlackCardAsync(Guid vaultId, string cardholderName);
        Task<string> IssueAmbientBlackCardAsync(Guid vaultId, string cardholderName);
        Task<List<MorrisonCardInfo>> GetVaultCardsAsync(Guid vaultId);
        Task<bool> ValidateCardIssuanceAsync(Guid vaultId, string cardType);
        Task<MorrisonCardInfo> GetCardInfoAsync(string cardId);
    }

    public class MorrisonCardService : IMorrisonCardService
    {
        private readonly IEncryptionService _encryption;
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<MorrisonCardService> _logger;

        public MorrisonCardService(IEncryptionService encryption, IAuditTrail auditTrail, ILogger<MorrisonCardService> logger)
        {
            _encryption = encryption;
            _auditTrail = auditTrail;
            _logger = logger;
        }

        public async Task<string> IssueKoreBlackCardAsync(Guid vaultId, string cardholderName)
        {
            _logger.LogInformation("Issuing Kore Black card for vault {VaultId}, cardholder {CardholderName}", vaultId, cardholderName);
            
            await ValidateCardIssuanceAsync(vaultId, "kore_black");
            
            var cardId = Guid.NewGuid().ToString();
            var cardNumber = GenerateTestCardNumber("kore_black");
            
            var cardInfo = new MorrisonCardInfo
            {
                CardId = cardId,
                CardType = "kore_black",
                CardholderName = cardholderName,
                VaultId = vaultId,
                CardNumber = cardNumber,
                ExpiryDate = DateTime.UtcNow.AddYears(3).ToString("MM/yy"),
                CVV = new Random().Next(100, 999).ToString(),
                Status = "Active",
                IssuedAt = DateTime.UtcNow,
                Provider = "Ultra Virtual Cards (Test)",
                Module = "Morrison"
            };
            
            await _auditTrail.LogAsync("MorrisonIssueKoreBlackCard", new 
            { 
                vaultId, 
                cardId, 
                cardholderName,
                cardType = "kore_black",
                maskedCardNumber = cardNumber[..4] + "****",
                issuedAt = DateTime.UtcNow,
                provider = "Ultra Virtual Cards (Test)",
                module = "Morrison"
            });
            
            return cardId;
        }

        public async Task<string> IssueAmbientBlackCardAsync(Guid vaultId, string cardholderName)
        {
            _logger.LogInformation("Issuing Ambient Black card for vault {VaultId}, cardholder {CardholderName}", vaultId, cardholderName);
            
            await ValidateCardIssuanceAsync(vaultId, "ambient_black");
            
            var cardId = Guid.NewGuid().ToString();
            var cardNumber = GenerateTestCardNumber("ambient_black");
            
            var cardInfo = new MorrisonCardInfo
            {
                CardId = cardId,
                CardType = "ambient_black",
                CardholderName = cardholderName,
                VaultId = vaultId,
                CardNumber = cardNumber,
                ExpiryDate = DateTime.UtcNow.AddYears(3).ToString("MM/yy"),
                CVV = new Random().Next(100, 999).ToString(),
                Status = "Active",
                IssuedAt = DateTime.UtcNow,
                Provider = "Ultra Virtual Cards (Test)",
                Module = "Morrison"
            };
            
            await _auditTrail.LogAsync("MorrisonIssueAmbientBlackCard", new 
            { 
                vaultId, 
                cardId, 
                cardholderName,
                cardType = "ambient_black",
                maskedCardNumber = cardNumber[..4] + "****",
                issuedAt = DateTime.UtcNow,
                provider = "Ultra Virtual Cards (Test)",
                module = "Morrison"
            });
            
            return cardId;
        }

        public async Task<List<MorrisonCardInfo>> GetVaultCardsAsync(Guid vaultId)
        {
            _logger.LogInformation("Retrieving cards for vault {VaultId}", vaultId);
            
            await _auditTrail.LogAsync("GetMorrisonVaultCards", new { vaultId });
            
            return new List<MorrisonCardInfo>();
        }

        public async Task<bool> ValidateCardIssuanceAsync(Guid vaultId, string cardType)
        {
            _logger.LogInformation("Validating card issuance for vault {VaultId}, card type {CardType}", vaultId, cardType);
            
            var minimumBalance = cardType.Contains("black") ? 10000.0 : 1000.0;
            
            await _auditTrail.LogAsync("MorrisonCardIssuanceValidated", new { vaultId, cardType, minimumBalance });
            return true;
        }

        public async Task<MorrisonCardInfo> GetCardInfoAsync(string cardId)
        {
            _logger.LogInformation("Retrieving card info for card {CardId}", cardId);
            
            await _auditTrail.LogAsync("GetMorrisonCardInfo", new { cardId });
            
            return new MorrisonCardInfo
            {
                CardId = cardId,
                Status = "Active",
                CardType = "Test Card",
                LastFourDigits = "1234",
                ExpiryDate = DateTime.UtcNow.AddYears(3).ToString("MM/yy"),
                Provider = "Ultra Virtual Cards (Test)",
                Module = "Morrison"
            };
        }

        private string GenerateTestCardNumber(string cardType)
        {
            var prefix = cardType switch
            {
                "kore_black" => "5555",
                "ambient_black" => "4111",
                _ => "4000"
            };
            
            var random = new Random();
            var middle = random.Next(10000000, 99999999).ToString();
            var last = random.Next(1000, 9999).ToString();
            
            return $"{prefix}{middle}{last}";
        }
    }

    public class MorrisonCardInfo
    {
        public string CardId { get; set; } = string.Empty;
        public string CardType { get; set; } = string.Empty;
        public string CardholderName { get; set; } = string.Empty;
        public Guid VaultId { get; set; }
        public string CardNumber { get; set; } = string.Empty;
        public string ExpiryDate { get; set; } = string.Empty;
        public string CVV { get; set; } = string.Empty;
        public string Status { get; set; } = "Active";
        public DateTime IssuedAt { get; set; }
        public string LastFourDigits { get; set; } = string.Empty;
        public string Provider { get; set; } = string.Empty;
        public string Module { get; set; } = "Morrison";
    }
}
