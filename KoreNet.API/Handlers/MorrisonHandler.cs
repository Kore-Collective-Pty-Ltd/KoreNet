using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using Fabric.Data.Protos;
using Common.Fabric.Security;
using Common.Fabric.Audit;
using static Fabric.Data.Protos.FabricData;

namespace KoreNet.API.Handlers
{
    public interface IMorrisonHandler
    {
        Task<string> IssueKoreBlackCardAsync(Guid vaultId, string cardholderName);
        Task<string> IssueAmbientBlackCardAsync(Guid vaultId, string cardholderName);
        Task<List<MorrisonCard>> GetIssuedCardsAsync(Guid vaultId);
        Task<bool> ValidateCardIssuanceAsync(Guid vaultId, string cardType);
        Task<MorrisonCardDetails> GetCardDetailsAsync(string cardId);
        Task<string> ProcessUltraCardRequestAsync(string cardType, string cardholderName, Guid vaultId);
    }

    public class MorrisonHandler : IMorrisonHandler
    {
        private readonly Fabric.Data.Protos.FabricData.FabricDataClient _client;
        private readonly IEncryptionService _encryption;
        private readonly IAuditTrail _auditTrail;

        public MorrisonHandler(Fabric.Data.Protos.FabricData.FabricDataClient client, IEncryptionService encryption, IAuditTrail auditTrail)
        {
            _client = client;
            _encryption = encryption;
            _auditTrail = auditTrail;
        }

        public async Task<string> IssueKoreBlackCardAsync(Guid vaultId, string cardholderName)
        {
            await ValidateCardIssuanceAsync(vaultId, "kore_black");
            
            var cardId = await ProcessUltraCardRequestAsync("kore_black", cardholderName, vaultId);
            
            await _auditTrail.LogAsync("MorrisonIssueKoreBlackCard", new 
            { 
                vaultId, 
                cardId, 
                cardholderName,
                cardType = "kore_black",
                issuedAt = DateTime.UtcNow,
                provider = "Ultra Virtual Cards (Test)",
                module = "Morrison"
            });
            
            return cardId;
        }

        public async Task<string> IssueAmbientBlackCardAsync(Guid vaultId, string cardholderName)
        {
            await ValidateCardIssuanceAsync(vaultId, "ambient_black");
            
            var cardId = await ProcessUltraCardRequestAsync("ambient_black", cardholderName, vaultId);
            
            await _auditTrail.LogAsync("MorrisonIssueAmbientBlackCard", new 
            { 
                vaultId, 
                cardId, 
                cardholderName,
                cardType = "ambient_black",
                issuedAt = DateTime.UtcNow,
                provider = "Ultra Virtual Cards (Test)",
                module = "Morrison"
            });
            
            return cardId;
        }

        public async Task<string> ProcessUltraCardRequestAsync(string cardType, string cardholderName, Guid vaultId)
        {
            var cardId = Guid.NewGuid().ToString();
            var cardNumber = GenerateTestCardNumber(cardType);
            var expiryDate = DateTime.UtcNow.AddYears(3).ToString("MM/yy");
            var cvv = new Random().Next(100, 999).ToString();
            
            var ultraRequest = new
            {
                CardType = cardType,
                CardholderName = cardholderName,
                VaultId = vaultId.ToString(),
                CardNumber = cardNumber,
                ExpiryDate = expiryDate,
                CVV = cvv,
                Provider = "Ultra Virtual Cards",
                TestMode = true
            };
            
            await _auditTrail.LogAsync("MorrisonUltraCardRequest", new 
            { 
                cardId,
                request = ultraRequest,
                maskedCardNumber = cardNumber[..4] + "****",
                processedAt = DateTime.UtcNow
            });
            
            return cardId;
        }

        public async Task<List<MorrisonCard>> GetIssuedCardsAsync(Guid vaultId)
        {
            await _auditTrail.LogAsync("GetMorrisonIssuedCards", new { vaultId });
            
            var vaultResponse = await _client.GetVaultAsync(new GetVaultRequest { VaultId = vaultId.ToString() });
            if (!vaultResponse.Found)
            {
                throw new KeyNotFoundException($"Vault {vaultId} not found");
            }
            
            var cards = new List<MorrisonCard>();
            
            return cards;
        }

        public async Task<bool> ValidateCardIssuanceAsync(Guid vaultId, string cardType)
        {
            var vaultResponse = await _client.GetVaultAsync(new GetVaultRequest { VaultId = vaultId.ToString() });
            if (!vaultResponse.Found)
            {
                throw new KeyNotFoundException($"Vault {vaultId} not found");
            }
            
            var balance = vaultResponse.Balance;
            var minimumBalance = cardType.Contains("black") ? 10000.0 : 1000.0;
            
            if (balance < minimumBalance)
            {
                throw new InvalidOperationException($"Insufficient vault balance for {cardType} card issuance. Required: {minimumBalance:C}, Available: {balance:C}");
            }
            
            await _auditTrail.LogAsync("MorrisonCardIssuanceValidated", new { vaultId, cardType, balance, minimumBalance });
            return true;
        }

        public async Task<MorrisonCardDetails> GetCardDetailsAsync(string cardId)
        {
            await _auditTrail.LogAsync("GetMorrisonCardDetails", new { cardId });
            
            return new MorrisonCardDetails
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

    public class MorrisonCard
    {
        public string CardId { get; set; } = string.Empty;
        public string CardType { get; set; } = string.Empty;
        public string CardholderName { get; set; } = string.Empty;
        public string Status { get; set; } = "Active";
        public DateTime IssuedAt { get; set; }
        public string LastFourDigits { get; set; } = string.Empty;
        public string Module { get; set; } = "Morrison";
    }

    public class MorrisonCardDetails
    {
        public string CardId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string CardType { get; set; } = string.Empty;
        public string LastFourDigits { get; set; } = string.Empty;
        public string ExpiryDate { get; set; } = string.Empty;
        public string Provider { get; set; } = string.Empty;
        public string Module { get; set; } = "Morrison";
    }
}
