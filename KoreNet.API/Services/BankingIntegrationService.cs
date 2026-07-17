using System;
using System.Collections.Generic;
using System.Diagnostics.CodeAnalysis;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;

namespace KoreNet.API.Services
{
    public interface IBankingIntegrationService
    {
        Task<BankAccountLinkingResult> LinkProductionBankAccountsAsync(string userId, List<string> banks, CancellationToken ct = default);
        Task<BankVerificationResult> VerifyBankAccountAsync(string userId, string bankCode, string accountNumber, CancellationToken ct = default);
    }

    public class BankingIntegrationService : IBankingIntegrationService
    {
        private readonly ILogger<BankingIntegrationService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly ICapitecApiService _capitecService;
        private readonly IFnbApiService _fnbService;
        private readonly INedbankApiService _nedbankService;
        private readonly IAbsaApiService _absaService;
        private readonly HttpClient _httpClient;
        private readonly IConfiguration _configuration;

        private string OpenBankingEndpoint => _configuration?.GetValue<string>("KORENET_OPENBANKING_ENDPOINT", "https://api.korenet.cloud/api/openbanking") ?? "https://api.korenet.cloud/api/openbanking";

        public BankingIntegrationService(
            ILogger<BankingIntegrationService> logger,
            IAuditTrail auditTrail,
            ICapitecApiService capitecService,
            IFnbApiService fnbService,
            INedbankApiService nedbankService,
            IAbsaApiService absaService,
            IConfiguration? configuration = null,
            IHttpClientFactory? httpClientFactory = null)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _capitecService = capitecService;
            _fnbService = fnbService;
            _nedbankService = nedbankService;
            _absaService = absaService;
            _configuration = configuration!;
            _httpClient = httpClientFactory?.CreateClient("BankingIntegration") ?? new HttpClient { Timeout = TimeSpan.FromSeconds(30) };
        }

        [SuppressMessage("Security", "CA2254:Template should be a static expression", Justification = "Using structured logging with parameterized values prevents log injection")]
        public async Task<BankAccountLinkingResult> LinkProductionBankAccountsAsync(
            string userId, 
            List<string> banks, 
            CancellationToken ct = default)
        {
            _logger.LogInformation("Linking production bank accounts for user {UserId}, banks: {Banks}", 
                userId, string.Join(", ", banks));

            var linkedAccounts = new List<LinkedBankAccount>();
            var failedLinks = new List<string>();

            foreach (var bank in banks)
            {
                try
                {
                    var accountInfo = await LinkBankAccountAsync(userId, bank, ct);
                    if (accountInfo != null)
                    {
                        linkedAccounts.Add(accountInfo);
                    }
                    else
                    {
                        failedLinks.Add(bank);
                    }
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "Failed to link {Bank} account for user {UserId}", bank, userId);
                    failedLinks.Add(bank);
                }
            }

            await _auditTrail.LogAsync("BANK_ACCOUNTS_LINKED", new
            {
                userId,
                linkedAccounts = linkedAccounts.Count,
                failedLinks = failedLinks.Count,
                accountDetails = linkedAccounts,
                timestamp = DateTime.UtcNow
            });

            return new BankAccountLinkingResult
            {
                Success = linkedAccounts.Count > 0,
                LinkedAccounts = linkedAccounts,
                FailedBanks = failedLinks,
                TotalLinked = linkedAccounts.Count
            };
        }

        [SuppressMessage("Security", "CA2254:Template should be a static expression", Justification = "Using structured logging with parameterized values prevents log injection")]
        public async Task<BankVerificationResult> VerifyBankAccountAsync(
            string userId, 
            string bankCode, 
            string accountNumber, 
            CancellationToken ct = default)
        {
            _logger.LogInformation("Verifying bank account for user {UserId}, bank: {Bank}", userId, bankCode);

            try
            {
                var requestUrl = $"{OpenBankingEndpoint}/verify";
                var payload = new
                {
                    user_id = userId,
                    bank_code = bankCode,
                    account_number = accountNumber,
                    timestamp = DateTime.UtcNow.ToString("O")
                };

                var content = new StringContent(JsonSerializer.Serialize(payload), Encoding.UTF8, "application/json");
                var response = await _httpClient.PostAsync(requestUrl, content, ct);

                if (response.IsSuccessStatusCode)
                {
                    var responseContent = await response.Content.ReadAsStringAsync(ct);
                    var result = JsonSerializer.Deserialize<JsonElement>(responseContent);

                    var verified = result.TryGetProperty("verified", out var verifiedProp) && verifiedProp.GetBoolean();
                    var maskedAccount = result.TryGetProperty("masked_account", out var maskedProp) ? maskedProp.GetString() : $"****{accountNumber[^4..]}";

                    await _auditTrail.LogAsync("BANK_ACCOUNT_VERIFIED", new { userId, bankCode, verified, timestamp = DateTime.UtcNow });

                    return new BankVerificationResult
                    {
                        Success = verified,
                        BankCode = bankCode,
                        AccountNumberMasked = maskedAccount ?? string.Empty,
                        AccountHolderVerified = verified,
                        VerifiedAt = DateTime.UtcNow
                    };
                }

                _logger.LogWarning("Bank verification API returned {StatusCode} for user {UserId}, bank {BankCode}", response.StatusCode, userId, bankCode);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to verify bank account via API for user {UserId}, bank {BankCode} - using fail-safe", userId, bankCode);
            }

            // Fail-safe: Return unverified result rather than throwing
            return new BankVerificationResult
            {
                Success = false,
                BankCode = bankCode,
                AccountNumberMasked = accountNumber.Length > 4 ? $"****{accountNumber[^4..]}" : "****",
                AccountHolderVerified = false,
                VerifiedAt = DateTime.UtcNow
            };
        }

        private async Task<LinkedBankAccount?> LinkBankAccountAsync(string userId, string bank, CancellationToken ct)
        {
            _logger.LogInformation("Linking bank account for user {UserId}, bank: {Bank}", userId, bank);

            try
            {
                var requestUrl = $"{OpenBankingEndpoint}/link";
                var payload = new
                {
                    user_id = userId,
                    bank_code = bank,
                    timestamp = DateTime.UtcNow.ToString("O")
                };

                var content = new StringContent(JsonSerializer.Serialize(payload), Encoding.UTF8, "application/json");
                var response = await _httpClient.PostAsync(requestUrl, content, ct);

                if (response.IsSuccessStatusCode)
                {
                    var responseContent = await response.Content.ReadAsStringAsync(ct);
                    var result = JsonSerializer.Deserialize<JsonElement>(responseContent);

                    var accountNumber = result.TryGetProperty("account_number", out var accProp) ? accProp.GetString() : null;
                    var accountType = result.TryGetProperty("account_type", out var typeProp) ? typeProp.GetString() : "Current";
                    var holderName = result.TryGetProperty("account_holder_name", out var nameProp) ? nameProp.GetString() : null;

                    if (!string.IsNullOrEmpty(accountNumber))
                    {
                        await _auditTrail.LogAsync("BANK_ACCOUNT_LINKED_VIA_API", new { userId, bank, timestamp = DateTime.UtcNow });

                        return new LinkedBankAccount
                        {
                            BankCode = bank,
                            BankName = GetBankName(bank),
                            AccountNumber = accountNumber,
                            AccountType = accountType ?? "Current",
                            AccountHolderName = holderName ?? string.Empty,
                            LinkedAt = DateTime.UtcNow,
                            Status = "Active"
                        };
                    }
                }

                _logger.LogWarning("Bank linking API returned {StatusCode} for user {UserId}, bank {Bank}", response.StatusCode, userId, bank);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to link bank account via API for user {UserId}, bank {Bank}", userId, bank);
            }

            // Fail-safe: Return null to indicate linking failed (will be added to failedLinks)
            return null;
        }

        private string GetBankName(string bankCode)
        {
            return bankCode switch
            {
                "CAPITEC" => "Capitec Bank",
                "FNB" => "First National Bank",
                "NEDBANK" => "Nedbank",
                "ABSA" => "ABSA Bank",
                _ => bankCode
            };
        }
    }

    public class BankAccountLinkingResult
    {
        public bool Success { get; set; }
        public List<LinkedBankAccount> LinkedAccounts { get; set; } = new();
        public List<string> FailedBanks { get; set; } = new();
        public int TotalLinked { get; set; }
    }

    public class LinkedBankAccount
    {
        public string BankCode { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string AccountType { get; set; } = string.Empty;
        public string AccountHolderName { get; set; } = string.Empty;
        public DateTime LinkedAt { get; set; }
        public string Status { get; set; } = string.Empty;
    }

    public class BankVerificationResult
    {
        public bool Success { get; set; }
        public string BankCode { get; set; } = string.Empty;
        public string AccountNumberMasked { get; set; } = string.Empty;
        public bool AccountHolderVerified { get; set; }
        public DateTime VerifiedAt { get; set; }
    }
}
