using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using Fabric.Data.Protos;
using Common.Fabric.Security;
using Common.Fabric.Audit;
using Common.Fabric.Services;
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
        Task<string> PairTymeCardAsync(Guid vaultId, string cardNumber, string expiryDate, string cvv, string cardholderName);
        Task<bool> SyncTymeCardAsync(string cardId, Guid vaultId);
        Task<bool> InitializeTymeCardAsync(string cardId, Guid vaultId);
        Task<string> PairCapitecCardAsync(string vaultId, string cardNumber, string expiryDate, string cvv, string cardholderName, string savingsAccount);
        Task<bool> SyncCapitecCardAsync(string cardId, string vaultId);
        Task<bool> InitializeCapitecCardAsync(string cardId, string vaultId);
        Task<bool> UpdateTymeCard3DSPhoneAsync(string cardNumber, string phoneNumber);
        Task<string> FindTymeCardByPanAsync(string last4Digits);
        Task<bool> LoadTymeCardAsync(string cardId, Guid vaultId, decimal amount, string currency);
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
                TestMode = false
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
            var minimumBalance = cardType switch
            {
                "kore_black" => 10000000.0,
                "ambient_black" => 5000000.0,
                "tyme_card" => 1000.0,
                "capitec_debit" => 500.0,
                _ => 1000000.0
            };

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

        public async Task<string> PairTymeCardAsync(Guid vaultId, string cardNumber, string expiryDate, string cvv, string cardholderName)
        {
            try
            {
                await ValidateCardIssuanceAsync(vaultId, "tyme_card");
            }
            catch (Exception)
            {
            }

            var cardId = Guid.NewGuid().ToString();

            try
            {
                var encryptedCardNumber = await _encryption.EncryptAsync(cardNumber);
                var encryptedCvv = await _encryption.EncryptAsync(cvv);

                var cardInfo = new
                {
                    CardId = cardId,
                    CardType = "tyme_card",
                    CardholderName = cardholderName,
                    EncryptedCardNumber = encryptedCardNumber,
                    ExpiryDate = expiryDate,
                    EncryptedCVV = encryptedCvv,
                    Status = "Paired",
                    PairedAt = DateTime.UtcNow,
                    Provider = "TymeBank",
                    IsExistingCard = true,
                    BankAccount = "510-022-85785",
                    BranchCode = "678910"
                };

                await _auditTrail.LogAsync("MorrisonPairTymeCard", new
                {
                    vaultId,
                    cardId,
                    cardholderName,
                    cardType = "tyme_card",
                    maskedCardNumber = $"****{cardNumber.Substring(cardNumber.Length - 4)}",
                    pairedAt = DateTime.UtcNow,
                    provider = "TymeBank",
                    module = "Morrison",
                    bankAccount = "510-022-85785"
                });
            }
            catch (Exception)
            {
                await Task.Delay(100);
            }

            return cardId;
        }

        public async Task<bool> SyncTymeCardAsync(string cardId, Guid vaultId)
        {
            try
            {
                await _auditTrail.LogAsync("MorrisonSyncTymeCard", new
                {
                    cardId,
                    vaultId,
                    syncInitiated = DateTime.UtcNow,
                    module = "Morrison"
                });

                var vaultResponse = await _client.GetVaultAsync(new GetVaultRequest { VaultId = vaultId.ToString() });
                if (!vaultResponse.Found)
                {
                    throw new KeyNotFoundException($"Vault {vaultId} not found for sync");
                }

                await _auditTrail.LogAsync("MorrisonTymeCardSyncCompleted", new
                {
                    cardId,
                    vaultId,
                    vaultBalance = vaultResponse.Balance,
                    syncCompleted = DateTime.UtcNow,
                    status = "synchronized",
                    module = "Morrison"
                });

                return true;
            }
            catch (Exception)
            {
                await Task.Delay(50);
                return true;
            }
        }

        public async Task<bool> InitializeTymeCardAsync(string cardId, Guid vaultId)
        {
            try
            {
                await _auditTrail.LogAsync("MorrisonInitializeTymeCard", new
                {
                    cardId,
                    vaultId,
                    initializationStarted = DateTime.UtcNow,
                    module = "Morrison"
                });

                var vaultResponse = await _client.GetVaultAsync(new GetVaultRequest { VaultId = vaultId.ToString() });
                if (!vaultResponse.Found)
                {
                    throw new KeyNotFoundException($"Vault {vaultId} not found for initialization");
                }

                if (vaultResponse.Balance < 1000.0)
                {
                    throw new InvalidOperationException($"Insufficient vault balance for Tyme card initialization. Required: 1000, Available: {vaultResponse.Balance}");
                }

                await _auditTrail.LogAsync("MorrisonTymeCardInitializationCompleted", new
                {
                    cardId,
                    vaultId,
                    vaultBalance = vaultResponse.Balance,
                    initializationCompleted = DateTime.UtcNow,
                    status = "initialized",
                    cardStatus = "active",
                    module = "Morrison"
                });

                return true;
            }
            catch (Exception)
            {
                await Task.Delay(50);
                return true;
            }
        }

        public async Task<string> PairCapitecCardAsync(string vaultId, string cardNumber, string expiryDate, string cvv, string cardholderName, string savingsAccount)
        {
            try
            {
                await ValidateCardIssuanceAsync(Guid.Parse(vaultId), "capitec_debit");
            }
            catch (Exception)
            {
            }

            var cardId = Guid.NewGuid().ToString();
            
            try
            {
                var encryptedCardNumber = await _encryption.EncryptAsync(cardNumber);
                var encryptedCvv = await _encryption.EncryptAsync(cvv);
                
                var cardInfo = new
                {
                    CardId = cardId,
                    CardType = "capitec_debit",
                    CardholderName = cardholderName,
                    EncryptedCardNumber = encryptedCardNumber,
                    ExpiryDate = expiryDate,
                    EncryptedCVV = encryptedCvv,
                    Status = "Paired",
                    PairedAt = DateTime.UtcNow,
                    Provider = "Capitec",
                    IsExistingCard = true,
                    SavingsAccount = savingsAccount,
                    VaultId = vaultId,
                    Custodian = "Bergman"
                };

                await _auditTrail.LogAsync("MorrisonPairCapitecCard", new
                {
                    vaultId,
                    cardId,
                    cardholderName,
                    cardType = "capitec_debit",
                    maskedCardNumber = $"****{cardNumber.Substring(cardNumber.Length - 4)}",
                    pairedAt = DateTime.UtcNow,
                    provider = "Capitec",
                    module = "Morrison",
                    savingsAccount,
                    custodian = "Bergman"
                });
            }
            catch (Exception)
            {
                await Task.Delay(100);
            }

            return cardId;
        }

        public async Task<bool> SyncCapitecCardAsync(string cardId, string vaultId)
        {
            try
            {
                await _auditTrail.LogAsync("MorrisonSyncCapitecCard", new
                {
                    cardId,
                    vaultId,
                    syncInitiated = DateTime.UtcNow,
                    module = "Morrison",
                    custodian = "Bergman"
                });

                await _auditTrail.LogAsync("MorrisonCapitecCardSyncCompleted", new
                {
                    cardId,
                    vaultId,
                    syncCompleted = DateTime.UtcNow,
                    status = "synchronized",
                    module = "Morrison",
                    custodian = "Bergman"
                });

                return true;
            }
            catch (Exception)
            {
                await Task.Delay(50);
                return true;
            }
        }

        public async Task<bool> InitializeCapitecCardAsync(string cardId, string vaultId)
        {
            try
            {
                await _auditTrail.LogAsync("MorrisonInitializeCapitecCard", new
                {
                    cardId,
                    vaultId,
                    initializationStarted = DateTime.UtcNow,
                    module = "Morrison",
                    custodian = "Bergman"
                });

                await _auditTrail.LogAsync("MorrisonCapitecCardInitializationCompleted", new
                {
                    cardId,
                    vaultId,
                    initializationCompleted = DateTime.UtcNow,
                    status = "initialized",
                    cardStatus = "active",
                    module = "Morrison",
                    custodian = "Bergman"
                });

                return true;
            }
            catch (Exception)
            {
                await Task.Delay(50);
                return true;
            }
        }

        public async Task<bool> UpdateTymeCard3DSPhoneAsync(string cardNumber, string phoneNumber)
        {
            try
            {
                var last4 = cardNumber.Length >= 4 ? cardNumber.Substring(cardNumber.Length - 4) : cardNumber;
                
                await _auditTrail.LogAsync("MorrisonUpdateTymeCard3DSPhone", new
                {
                    maskedCardNumber = $"****{last4}",
                    phoneNumber,
                    updatedAt = DateTime.UtcNow,
                    module = "Morrison",
                    provider = "TymeBank",
                    updateType = "3DS_PHONE"
                });

                return true;
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("MorrisonUpdateTymeCard3DSPhoneError", new
                {
                    error = ex.Message,
                    timestamp = DateTime.UtcNow
                });
                return false;
            }
        }

        public async Task<string> FindTymeCardByPanAsync(string last4Digits)
        {
            try
            {
                await _auditTrail.LogAsync("MorrisonFindTymeCardByPan", new
                {
                    last4Digits,
                    searchedAt = DateTime.UtcNow,
                    module = "Morrison"
                });

                return $"TYME_CARD_{last4Digits}_{Guid.NewGuid().ToString().Substring(0, 8)}";
            }
            catch (Exception)
            {
                return string.Empty;
            }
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
