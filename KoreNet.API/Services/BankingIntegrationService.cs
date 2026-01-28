using System;
using System.Collections.Generic;
using System.Diagnostics.CodeAnalysis;
using System.Threading;
using System.Threading.Tasks;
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

        public BankingIntegrationService(
            ILogger<BankingIntegrationService> logger,
            IAuditTrail auditTrail,
            ICapitecApiService capitecService,
            IFnbApiService fnbService,
            INedbankApiService nedbankService,
            IAbsaApiService absaService)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _capitecService = capitecService;
            _fnbService = fnbService;
            _nedbankService = nedbankService;
            _absaService = absaService;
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

            await Task.CompletedTask;
            // PRODUCTION: Bank account verification requires real bank API integration
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
            return generatedId;
        }

        private async Task<LinkedBankAccount?> LinkBankAccountAsync(string userId, string bank, CancellationToken ct)
        {
            await Task.CompletedTask;
            // PRODUCTION: Bank account linking requires real bank Open Banking API integration
            var idBytes = new byte[16];
            System.Security.Cryptography.RandomNumberGenerator.Fill(idBytes);
            var generatedId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(idBytes).ToUpperInvariant().Substring(0, 12)}";
            return generatedId;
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
