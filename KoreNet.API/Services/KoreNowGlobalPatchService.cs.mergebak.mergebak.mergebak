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
            return !string.IsNullOrEmpty(koreId) && koreId.StartsWith("KORE-ID:");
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
                        Currency = "EUR",
                        Swift = "PIRBGRAA",
                        Bank = "Piraeus Bank",
                        Iban = "GR1601714240006424147377025",
                        LedgerMap = "KORELEDGER/EUR/PIRAEUS-KTI"
                    },
                    new CorrespondentAccount
                    {
                        Currency = "EUR",
                        Swift = "NAMENGLA",
                        Bank = "Sterling Bank PLC",
                        Account = "0506887917",
                        Intermediary = new IntermediaryDetails
                        {
                            Bank = "CITIBANK N.A.",
                            Iban = "GB53CITI18500808663106"
                        },
                        LedgerMap = "KORELEDGER/EUR/STERLING-CITI"
                    },
                    new CorrespondentAccount
                    {
                        Currency = "GBP",
                        Swift = "BKENGB54",
                        Bank = "Bank of England",
                        Accounts = new List<AccountDetail>
                        {
                            new AccountDetail { Iban = "GB33BKEN10999910808345", LedgerMap = "KORELEDGER/GBP/BOE/BKCOM-1" },
                            new AccountDetail { Iban = "GB70BKEN10999980900267", LedgerMap = "KORELEDGER/GBP/BOE/BKCOM-2" },
                            new AccountDetail { Iban = "GB52BKEN10999970700265", LedgerMap = "KORELEDGER/GBP/BOE/BKCOM-3" },
                            new AccountDetail { Iban = "GB36BKEN10999910808388", LedgerMap = "KORELEDGER/GBP/BOE/BKCOM-4" },
                            new AccountDetail { Iban = "GB26BKEN10999980900283", LedgerMap = "KORELEDGER/GBP/BOE/BKCOM-5" },
                            new AccountDetail { Iban = "GB30BKEN10999970700273", LedgerMap = "KORELEDGER/GBP/BOE/BKCOM-6" }
                        },
                        LedgerPrefix = "KORELEDGER/GBP/BOE/BKCOM",
                        LedgerMap = "KORELEDGER/GBP/BOE-BKCOM"
                    },
                    new CorrespondentAccount
                    {
                        Currency = "NGN",
                        Swift = "NAMENGLA",
                        Bank = "Sterling Bank PLC",
                        Account = "0506862626",
                        LedgerMap = "KORELEDGER/NGN/STERLING-BKCOM"
                    },
                    new CorrespondentAccount
                    {
                        Currency = "RUB",
                        Swift = "SABRRUMM",
                        Bank = "PJSC Sberbank",
                        Account = "40817810038126625032",
                        Intermediary = new IntermediaryDetails
                        {
                            Bank = "Bank of Russia",
                            Account = "30101810400000000225"
                        },
                        LedgerMap = "KORELEDGER/RUB/SBERBANK-BKCOM"
                    },
                    new CorrespondentAccount
                    {
                        Currency = "RUB",
                        Swift = "RZBMRUMM",
                        Bank = "AO Raiffeisen Bank",
                        Account = "40817810301101163853",
                        Intermediary = new IntermediaryDetails
                        {
                            Bank = "Bank of Russia",
                            Account = "30101810200000000700"
                        },
                        LedgerMap = "KORELEDGER/RUB/RAIFFEISEN-BKCOM"
                    },
                    new CorrespondentAccount
                    {
                        Currency = "UAH",
                        Swift = "PBANUA2X",
                        Bank = "JSC CB PrivatBank",
                        Iban = "UA293052990000026004016819734",
                        LedgerMap = "KORELEDGER/UAH/PRIVAT-BKCOM"
                    },
                    new CorrespondentAccount
                    {
                        Currency = "SGD",
                        Swift = "UOVBSGSG",
                        Bank = "United Overseas Bank",
                        Account = "101-399-162-1",
                        LedgerMap = "KORELEDGER/SGD/UOB-BKCOM"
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
                    KoreId = "250125a1/b231f4e5-840c-0a1b-03e8-001540009abc",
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
