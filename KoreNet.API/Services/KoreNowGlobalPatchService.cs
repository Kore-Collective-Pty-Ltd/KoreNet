using KoreNet.API.Models;
using Microsoft.Extensions.Logging;
using System.Text.Json;

namespace KoreNet.API.Services
{
    public interface IKoreNowGlobalPatchService
    {
        Task<BankOfCommonwealthConfig> GetBankOfCommonwealthConfigAsync();
        Task<bool> InitializeKoreNowPatch7777Async();
        Task<string> GetLedgerMappingAsync(string currency, string bank, string entity);
        Task<bool> ValidateCorrespondentAccountAsync(string swift, string currency);
        Task<List<string>> GetActivatedSystemsAsync();
        Task<bool> ProcessKoreNowPaymentAsync(string koreId, decimal amount, string currency, string targetAccount);
    }

    public class KoreNowGlobalPatchService : IKoreNowGlobalPatchService
    {
        private readonly ILogger<KoreNowGlobalPatchService> _logger;
        private readonly BankOfCommonwealthConfig _config;

        public KoreNowGlobalPatchService(ILogger<KoreNowGlobalPatchService> logger)
        {
            _logger = logger;
            _config = InitializeBankOfCommonwealthConfig();
        }

        public async Task<BankOfCommonwealthConfig> GetBankOfCommonwealthConfigAsync()
        {
            _logger.LogInformation("Retrieving Bank of Commonwealth configuration for KoreNow Global Patch 7777");
            return await Task.FromResult(_config);
        }

        public async Task<bool> InitializeKoreNowPatch7777Async()
        {
            try
            {
                _logger.LogInformation("Initializing KoreNow Global Patch 7777 - Bank of Commonwealth Integration");

                var correspondentAccountsCount = _config.CorrespondentAccounts.Count;
                var activatedSystems = GetActivatedSystemsCount();
                var paymentSystems = _config.PaymentSystemsIntegrated.Count;
                var exchanges = _config.ExchangesSynced.Count;

                _logger.LogInformation("KoreNow Patch 7777 initialized: {CorrespondentAccounts} correspondent accounts, {Systems} activated systems, {PaymentSystems} payment systems, {Exchanges} exchanges",
                    correspondentAccountsCount, activatedSystems, paymentSystems, exchanges);

                return await Task.FromResult(true);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to initialize KoreNow Global Patch 7777");
                return false;
            }
        }

        public async Task<string> GetLedgerMappingAsync(string currency, string bank, string entity)
        {
            var mapping = $"KORELEDGER/{currency.ToUpper()}/{bank.ToUpper()}-{entity.ToUpper()}";
            _logger.LogDebug("Generated ledger mapping: {Mapping} for {Currency}/{Bank}/{Entity}", mapping, currency, bank, entity);
            return await Task.FromResult(mapping);
        }

        public async Task<bool> ValidateCorrespondentAccountAsync(string swift, string currency)
        {
            var account = _config.CorrespondentAccounts
                .FirstOrDefault(a => a.Swift.Equals(swift, StringComparison.OrdinalIgnoreCase) &&
                                   a.Currency.Equals(currency, StringComparison.OrdinalIgnoreCase));

            var isValid = account != null;
            _logger.LogDebug("Correspondent account validation for {Swift}/{Currency}: {IsValid}", swift, currency, isValid);
            return await Task.FromResult(isValid);
        }

        public async Task<List<string>> GetActivatedSystemsAsync()
        {
            var systems = new List<string>();
            var systemsConfig = _config.SystemsActivated;

            if (systemsConfig.KoreSat) systems.Add("KoreSat");
            if (systemsConfig.KoreDoctor) systems.Add("KoreDoctor");
            if (systemsConfig.RumbleTPS) systems.Add("RumbleTPS");
            if (systemsConfig.SuperSonik) systems.Add("SuperSonik");
            if (systemsConfig.LICK_AI) systems.Add("LICK_AI");
            if (systemsConfig.InvisibleHandSystem) systems.Add("InvisibleHandSystem");

            return await Task.FromResult(systems);
        }

        public async Task<bool> ProcessKoreNowPaymentAsync(string koreId, decimal amount, string currency, string targetAccount)
        {
            try
            {
                _logger.LogInformation("Processing KoreNow payment: {KoreId} -> {Amount} {Currency} to {TargetAccount}",
                    koreId, amount, currency, targetAccount);

                if (!_config.SecurityValidation.BiometricKoreIdRequired || await ValidateKoreIdAsync(koreId))
                {
                    var correspondentAccount = _config.CorrespondentAccounts
                        .FirstOrDefault(a => a.Currency.Equals(currency, StringComparison.OrdinalIgnoreCase));

                    if (correspondentAccount != null)
                    {
                        var ledgerMapping = await GetLedgerMappingAsync(currency, correspondentAccount.Bank, "BKCOM");
                        _logger.LogInformation("KoreNow payment routed through ledger mapping: {LedgerMapping}", ledgerMapping);
                        return true;
                    }
                }

                _logger.LogWarning("KoreNow payment validation failed for {KoreId}", koreId);
                return false;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to process KoreNow payment for {KoreId}", koreId);
                return false;
            }
        }

        private async Task<bool> ValidateKoreIdAsync(string koreId)
        {
            if (string.IsNullOrWhiteSpace(koreId))
                return false;

            var pdfPattern = @"^[0-9]{6}[0-9a-f]{2}/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$";
            return System.Text.RegularExpressions.Regex.IsMatch(koreId, pdfPattern);
        }

        private int GetActivatedSystemsCount()
        {
            var systems = _config.SystemsActivated;
            return new[] { systems.KoreSat, systems.KoreDoctor, systems.RumbleTPS, systems.SuperSonik, systems.LICK_AI, systems.InvisibleHandSystem }
                .Count(s => s);
        }

        private BankOfCommonwealthConfig InitializeBankOfCommonwealthConfig()
        {
            return new BankOfCommonwealthConfig
            {
                BankName = "Bank of Commonwealth",
                Domicile = "Montserrat, British West Indies",
                Registration = "L0004/2018",
                CorrespondentAccounts = new List<CorrespondentAccount>
                {
                    new CorrespondentAccount
                    {
                        Currency = "USD",
                        Swift = "CHASUS33",
                        Bank = "JPMorgan Chase Bank",
                        LedgerMap = "KORELEDGER/USD/JPMC-BKCOM"
                    },
                    new CorrespondentAccount
                    {
                        Currency = "USD",
                        Swift = "BKMOMSMS",
                        Bank = "Bank of Montserrat Ltd.",
                        IntermediaryBank = "Crown Agents Bank Ltd.",
                        IntermediaryAccount = "GB79CRAS60836833735101",
                        LedgerMap = "KORELEDGER/USD/BKMOM-CROWN-BKCOM"
                    },
                    new CorrespondentAccount
                    {
                        Currency = "EUR",
                        Swift = "CBCGMEPG",
                        Bank = "Central Bank of Montenegro",
                        Accounts = new List<AccountDetail>
                        {
                            new AccountDetail { Iban = "ME25907000000005700131", LedgerMap = "KORELEDGER/EUR/CBCG/BKCOM-1" },
                            new AccountDetail { Iban = "ME25907000000005700228", LedgerMap = "KORELEDGER/EUR/CBCG/BKCOM-2" }
                        },
                        LedgerMap = "KORELEDGER/EUR/CBCG-BKCOM"
                    },
                    new CorrespondentAccount
                    {
                        Currency = "ZAR",
                        Swift = "NEDSZAJJ",
                        Bank = "Nedbank Ltd.",
                        Account = "1986251683",
                        LedgerMap = "KORELEDGER/ZAR/NEDBANK-BKCOM"
                    }
                },
                KoreIdBinding = new KoreIdBinding
                {
                    Entity = "Bank of Commonwealth",
                    KoreId = "KORE-ID:COMMBANK-UK-MT",
                    VaultId = "KOREVAULT-MT-13"
                },
                SystemsActivated = new SystemsActivated
                {
                    KoreSat = true,
                    KoreDoctor = true,
                    RumbleTPS = true,
                    SuperSonik = true,
                    LICK_AI = true,
                    InvisibleHandSystem = true
                },
                PaymentSystemsIntegrated = new List<string>
                {
                    "SWIFT", "MT103", "SEPA", "FedACH", "VisaNet", "MasterCardNet",
                    "ApplePay", "GooglePay", "CBDC-Gateways", "WebMoney", "UnionPay",
                    "Livinci Net", "Wise"
                },
                ExchangesSynced = new List<string>
                {
                    "Binance", "Coinbase", "Huobi", "OKX", "Bybit", "Kraken", "Bitfinex", "Gate.io"
                },
                CurrencyConversion = new CurrencyConversionConfig(),
                LedgerOperations = new LedgerOperationsConfig(),
                SecurityValidation = new SecurityValidationConfig()
            };
        }
    }
}
