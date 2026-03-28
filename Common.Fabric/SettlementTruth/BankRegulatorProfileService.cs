using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.Security;

namespace Common.Fabric.SettlementTruth
{
    /// <summary>
    /// BANK & REGULATOR PROFILE SERVICE (Section 2)
    /// Version: 77777.7.7
    /// 
    /// Manages bank-specific profiles including:
    /// - Country and jurisdiction
    /// - Supported payment rails (SAMOS, SWIFT, FEDWIRE, etc.)
    /// - Open Banking capabilities
    /// - Posting SLA in minutes
    /// - Primary and secondary regulators
    /// - Common failure patterns
    /// </summary>
    public interface IBankRegulatorProfileService
    {
        Task<BankRegulatorProfile> GetBankProfileAsync(string bankCode, CancellationToken ct = default);
        Task<List<BankRegulatorProfile>> GetAllBankProfilesAsync(CancellationToken ct = default);
        Task<List<BankRegulatorProfile>> GetBanksByCountryAsync(string countryCode, CancellationToken ct = default);
        Task<List<BankRegulatorProfile>> GetBanksByRegulatorAsync(RegulatorType regulator, CancellationToken ct = default);
        Task<RegulatorType> GetPrimaryRegulatorAsync(string bankCode, CancellationToken ct = default);
        Task<int> GetPostingSlaMinutesAsync(string bankCode, CancellationToken ct = default);
        Task<bool> IsOpenBankingEnabledAsync(string bankCode, CancellationToken ct = default);
        Task<List<ProofSource>> GetSupportedRailsAsync(string bankCode, CancellationToken ct = default);
        Task<BankRegulatorProfileRegistry> GetFullRegistryAsync(CancellationToken ct = default);
    }

    public class BankRegulatorProfileService : IBankRegulatorProfileService
    {
        private readonly ILogger<BankRegulatorProfileService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly ILickSigner _lickSigner;

        private static readonly ConcurrentDictionary<string, BankRegulatorProfile> _bankProfiles = new();
        private static bool _initialized = false;
        private static readonly object _initLock = new();

        public BankRegulatorProfileService(
            ILogger<BankRegulatorProfileService> logger,
            IAuditTrail auditTrail,
            ILickSigner lickSigner)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _lickSigner = lickSigner;

            InitializeBankProfiles();
        }

        private void InitializeBankProfiles()
        {
            lock (_initLock)
            {
                if (_initialized) return;

                // FNB - First National Bank (South Africa)
                _bankProfiles.TryAdd("FNB", new BankRegulatorProfile
                {
                    BankCode = "FNB",
                    BankName = "First National Bank",
                    SwiftCode = "FIRNZAJJ",
                    Country = "ZA",
                    SupportedRails = new List<ProofSource> { ProofSource.SAMOS, ProofSource.SWIFT },
                    OpenBankingEnabled = true,
                    OpenBankingCapability = "full",
                    PostingSlaMinutes = 120, // 2 hours
                    PrimaryRegulator = RegulatorType.FSCA,
                    SecondaryRegulator = RegulatorType.SARB,
                    LegalNoticeJurisdiction = "South Africa",
                    CommonFailurePattern = "retail ledger soft-lock"
                });

                // ABSA - Amalgamated Banks of South Africa
                _bankProfiles.TryAdd("ABSA", new BankRegulatorProfile
                {
                    BankCode = "ABSA",
                    BankName = "ABSA Bank",
                    SwiftCode = "ABSAZAJJ",
                    Country = "ZA",
                    SupportedRails = new List<ProofSource> { ProofSource.SAMOS, ProofSource.SWIFT },
                    OpenBankingEnabled = true,
                    OpenBankingCapability = "full",
                    PostingSlaMinutes = 90, // 1.5 hours
                    PrimaryRegulator = RegulatorType.FSCA,
                    SecondaryRegulator = RegulatorType.SARB,
                    LegalNoticeJurisdiction = "South Africa",
                    CommonFailurePattern = "treasury-to-retail desync"
                });

                // Capitec Bank (South Africa)
                _bankProfiles.TryAdd("CAPITEC", new BankRegulatorProfile
                {
                    BankCode = "CAPITEC",
                    BankName = "Capitec Bank",
                    SwiftCode = "CABORAZJX",
                    Country = "ZA",
                    SupportedRails = new List<ProofSource> { ProofSource.SAMOS },
                    OpenBankingEnabled = true,
                    OpenBankingCapability = "full",
                    PostingSlaMinutes = 60, // 1 hour
                    PrimaryRegulator = RegulatorType.FSCA,
                    SecondaryRegulator = null,
                    LegalNoticeJurisdiction = "South Africa",
                    CommonFailurePattern = "availability flag lag"
                });

                // JPMorgan Chase (United States)
                _bankProfiles.TryAdd("JPM", new BankRegulatorProfile
                {
                    BankCode = "JPM",
                    BankName = "JPMorgan Chase",
                    SwiftCode = "CHASUS33",
                    Country = "US",
                    SupportedRails = new List<ProofSource> { ProofSource.FEDWIRE, ProofSource.CHIPS, ProofSource.SWIFT },
                    OpenBankingEnabled = true,
                    OpenBankingCapability = "limited",
                    PostingSlaMinutes = 30, // 30 minutes
                    PrimaryRegulator = RegulatorType.OCC,
                    SecondaryRegulator = RegulatorType.FED,
                    LegalNoticeJurisdiction = "United States",
                    CommonFailurePattern = "compliance queue hold"
                });

                // Deutsche Bank (Germany)
                _bankProfiles.TryAdd("DEUTSCHE", new BankRegulatorProfile
                {
                    BankCode = "DEUTSCHE",
                    BankName = "Deutsche Bank",
                    SwiftCode = "DEUTDEFF",
                    Country = "DE",
                    SupportedRails = new List<ProofSource> { ProofSource.TARGET2, ProofSource.SEPA, ProofSource.SWIFT },
                    OpenBankingEnabled = true,
                    OpenBankingCapability = "full",
                    PostingSlaMinutes = 45, // 45 minutes
                    PrimaryRegulator = RegulatorType.BAFIN,
                    SecondaryRegulator = RegulatorType.ECB,
                    LegalNoticeJurisdiction = "Germany",
                    CommonFailurePattern = "treasury acknowledged, retail not posted"
                });

                // Barclays (United Kingdom)
                _bankProfiles.TryAdd("BARCLAYS", new BankRegulatorProfile
                {
                    BankCode = "BARCLAYS",
                    BankName = "Barclays Bank",
                    SwiftCode = "BABORAZJX",
                    Country = "UK",
                    SupportedRails = new List<ProofSource> { ProofSource.CHAPS, ProofSource.SEPA, ProofSource.SWIFT },
                    OpenBankingEnabled = true,
                    OpenBankingCapability = "full",
                    PostingSlaMinutes = 60, // 1 hour
                    PrimaryRegulator = RegulatorType.FCA,
                    SecondaryRegulator = RegulatorType.PRA,
                    LegalNoticeJurisdiction = "United Kingdom",
                    CommonFailurePattern = "AML re-screen after settlement"
                });

                // Standard Bank (South Africa)
                _bankProfiles.TryAdd("STANDARD", new BankRegulatorProfile
                {
                    BankCode = "STANDARD",
                    BankName = "Standard Bank",
                    SwiftCode = "SBZAZAJJ",
                    Country = "ZA",
                    SupportedRails = new List<ProofSource> { ProofSource.SAMOS, ProofSource.SWIFT },
                    OpenBankingEnabled = true,
                    OpenBankingCapability = "full",
                    PostingSlaMinutes = 90,
                    PrimaryRegulator = RegulatorType.FSCA,
                    SecondaryRegulator = RegulatorType.SARB,
                    LegalNoticeJurisdiction = "South Africa",
                    CommonFailurePattern = "nostro reconciliation delay"
                });

                // Nedbank (South Africa)
                _bankProfiles.TryAdd("NEDBANK", new BankRegulatorProfile
                {
                    BankCode = "NEDBANK",
                    BankName = "Nedbank",
                    SwiftCode = "NEDSZAJJ",
                    Country = "ZA",
                    SupportedRails = new List<ProofSource> { ProofSource.SAMOS, ProofSource.SWIFT },
                    OpenBankingEnabled = true,
                    OpenBankingCapability = "full",
                    PostingSlaMinutes = 90,
                    PrimaryRegulator = RegulatorType.FSCA,
                    SecondaryRegulator = RegulatorType.SARB,
                    LegalNoticeJurisdiction = "South Africa",
                    CommonFailurePattern = "batch processing delay"
                });

                // Citibank (United States)
                _bankProfiles.TryAdd("CITI", new BankRegulatorProfile
                {
                    BankCode = "CITI",
                    BankName = "Citibank",
                    SwiftCode = "CITIUS33",
                    Country = "US",
                    SupportedRails = new List<ProofSource> { ProofSource.FEDWIRE, ProofSource.CHIPS, ProofSource.SWIFT },
                    OpenBankingEnabled = true,
                    OpenBankingCapability = "limited",
                    PostingSlaMinutes = 45,
                    PrimaryRegulator = RegulatorType.OCC,
                    SecondaryRegulator = RegulatorType.FED,
                    LegalNoticeJurisdiction = "United States",
                    CommonFailurePattern = "trust accounting breach risk"
                });

                // HSBC (United Kingdom)
                _bankProfiles.TryAdd("HSBC", new BankRegulatorProfile
                {
                    BankCode = "HSBC",
                    BankName = "HSBC Bank",
                    SwiftCode = "MIDLGB2L",
                    Country = "UK",
                    SupportedRails = new List<ProofSource> { ProofSource.CHAPS, ProofSource.SEPA, ProofSource.SWIFT },
                    OpenBankingEnabled = true,
                    OpenBankingCapability = "full",
                    PostingSlaMinutes = 60,
                    PrimaryRegulator = RegulatorType.FCA,
                    SecondaryRegulator = RegulatorType.PRA,
                    LegalNoticeJurisdiction = "United Kingdom",
                    CommonFailurePattern = "cross-border compliance delay"
                });

                // Bank of America (United States)
                _bankProfiles.TryAdd("BOFA", new BankRegulatorProfile
                {
                    BankCode = "BOFA",
                    BankName = "Bank of America",
                    SwiftCode = "BOFAUS3N",
                    Country = "US",
                    SupportedRails = new List<ProofSource> { ProofSource.FEDWIRE, ProofSource.CHIPS, ProofSource.SWIFT },
                    OpenBankingEnabled = true,
                    OpenBankingCapability = "limited",
                    PostingSlaMinutes = 30,
                    PrimaryRegulator = RegulatorType.OCC,
                    SecondaryRegulator = RegulatorType.FED,
                    LegalNoticeJurisdiction = "United States",
                    CommonFailurePattern = "direction channel gating"
                });

                // Wells Fargo (United States)
                _bankProfiles.TryAdd("WELLS", new BankRegulatorProfile
                {
                    BankCode = "WELLS",
                    BankName = "Wells Fargo",
                    SwiftCode = "WFBIUS6S",
                    Country = "US",
                    SupportedRails = new List<ProofSource> { ProofSource.FEDWIRE, ProofSource.CHIPS, ProofSource.SWIFT },
                    OpenBankingEnabled = true,
                    OpenBankingCapability = "limited",
                    PostingSlaMinutes = 30,
                    PrimaryRegulator = RegulatorType.OCC,
                    SecondaryRegulator = RegulatorType.FED,
                    LegalNoticeJurisdiction = "United States",
                    CommonFailurePattern = "internal review queue"
                });

                // Emirates NBD (UAE)
                _bankProfiles.TryAdd("EMIRATES_NBD", new BankRegulatorProfile
                {
                    BankCode = "EMIRATES_NBD",
                    BankName = "Emirates NBD",
                    SwiftCode = "EABORAZJX",
                    Country = "AE",
                    SupportedRails = new List<ProofSource> { ProofSource.SWIFT },
                    OpenBankingEnabled = true,
                    OpenBankingCapability = "limited",
                    PostingSlaMinutes = 120,
                    PrimaryRegulator = RegulatorType.BIS,
                    SecondaryRegulator = null,
                    LegalNoticeJurisdiction = "United Arab Emirates",
                    CommonFailurePattern = "correspondent bank delay"
                });

                // ABN AMRO (Netherlands)
                _bankProfiles.TryAdd("ABN_AMRO", new BankRegulatorProfile
                {
                    BankCode = "ABN_AMRO",
                    BankName = "ABN AMRO",
                    SwiftCode = "ABNANL2A",
                    Country = "NL",
                    SupportedRails = new List<ProofSource> { ProofSource.TARGET2, ProofSource.SEPA, ProofSource.SWIFT },
                    OpenBankingEnabled = true,
                    OpenBankingCapability = "full",
                    PostingSlaMinutes = 60,
                    PrimaryRegulator = RegulatorType.ECB,
                    SecondaryRegulator = null,
                    LegalNoticeJurisdiction = "Netherlands",
                    CommonFailurePattern = "management sign-off delay"
                });

                // Investec (South Africa)
                _bankProfiles.TryAdd("INVESTEC", new BankRegulatorProfile
                {
                    BankCode = "INVESTEC",
                    BankName = "Investec Bank",
                    SwiftCode = "INVSZAJJ",
                    Country = "ZA",
                    SupportedRails = new List<ProofSource> { ProofSource.SAMOS, ProofSource.SWIFT },
                    OpenBankingEnabled = true,
                    OpenBankingCapability = "full",
                    PostingSlaMinutes = 90,
                    PrimaryRegulator = RegulatorType.FSCA,
                    SecondaryRegulator = RegulatorType.SARB,
                    LegalNoticeJurisdiction = "South Africa",
                    CommonFailurePattern = "private banking approval queue"
                });

                _initialized = true;
                _logger.LogInformation("BankRegulatorProfileService: Initialized {Count} bank profiles", _bankProfiles.Count);
            }
        }

        public Task<BankRegulatorProfile> GetBankProfileAsync(string bankCode, CancellationToken ct = default)
        {
            if (_bankProfiles.TryGetValue(bankCode.ToUpperInvariant(), out var profile))
            {
                return Task.FromResult(profile); // Production: sync result wrapped
            }

            _logger.LogWarning("BankRegulatorProfileService: Bank profile not found for {BankCode}", bankCode);
            return Task.FromResult<BankRegulatorProfile>(new BankRegulatorProfile
            {
                BankCode = bankCode,
                BankName = $"Unknown Bank ({bankCode})",
                PostingSlaMinutes = 240, // Default 4 hours
                PrimaryRegulator = RegulatorType.BIS
            });
        }

        public Task<List<BankRegulatorProfile>> GetAllBankProfilesAsync(CancellationToken ct = default)
        {
            return Task.FromResult(_bankProfiles.Values.ToList());
        }

        public Task<List<BankRegulatorProfile>> GetBanksByCountryAsync(string countryCode, CancellationToken ct = default)
        {
            var banks = _bankProfiles.Values
                .Where(b => b.Country.Equals(countryCode, StringComparison.OrdinalIgnoreCase))
                .ToList();
            return Task.FromResult(banks); // Production: sync result wrapped
        }

        public Task<List<BankRegulatorProfile>> GetBanksByRegulatorAsync(RegulatorType regulator, CancellationToken ct = default)
        {
            var banks = _bankProfiles.Values
                .Where(b => b.PrimaryRegulator == regulator || b.SecondaryRegulator == regulator)
                .ToList();
            return Task.FromResult(banks); // Production: sync result wrapped
        }

        public async Task<RegulatorType> GetPrimaryRegulatorAsync(string bankCode, CancellationToken ct = default)
        {
            var profile = await GetBankProfileAsync(bankCode, ct);
            return profile.PrimaryRegulator;
        }

        public async Task<int> GetPostingSlaMinutesAsync(string bankCode, CancellationToken ct = default)
        {
            var profile = await GetBankProfileAsync(bankCode, ct);
            return profile.PostingSlaMinutes;
        }

        public async Task<bool> IsOpenBankingEnabledAsync(string bankCode, CancellationToken ct = default)
        {
            var profile = await GetBankProfileAsync(bankCode, ct);
            return profile.OpenBankingEnabled;
        }

        public async Task<List<ProofSource>> GetSupportedRailsAsync(string bankCode, CancellationToken ct = default)
        {
            var profile = await GetBankProfileAsync(bankCode, ct);
            return profile.SupportedRails;
        }

        public Task<BankRegulatorProfileRegistry> GetFullRegistryAsync(CancellationToken ct = default)
        {
            var registry = new BankRegulatorProfileRegistry
            {
                Banks = _bankProfiles.ToDictionary(kvp => kvp.Key, kvp => kvp.Value),
                LastUpdated = DateTime.UtcNow,
                Version = "77777.7.7"
            };
            return Task.FromResult(registry); // Production: sync result wrapped
        }
    }
}
