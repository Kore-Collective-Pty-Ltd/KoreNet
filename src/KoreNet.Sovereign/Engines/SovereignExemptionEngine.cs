using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using KoreNet.Sovereign.Models;

namespace KoreNet.Sovereign.Engines
{
    public interface ISovereignExemptionEngine
    {
        Task<SovereignExemption> RegisterExemptionAsync(
            ExemptionCategory category,
            string entityName,
            string entityIdentifier,
            string jurisdiction,
            string exemptionScope,
            string legalBasis,
            string grantedBy,
            CancellationToken ct = default);

        Task<SovereignExemption?> GetExemptionAsync(
            string exemptionId,
            CancellationToken ct = default);

        Task<List<SovereignExemption>> GetExemptionsByCategoryAsync(
            ExemptionCategory category,
            CancellationToken ct = default);

        Task<bool> IsEntityExemptAsync(
            string entityIdentifier,
            CancellationToken ct = default);

        Task<bool> RevokeExemptionAsync(
            string exemptionId,
            string revokedBy,
            CancellationToken ct = default);

        Task<List<SovereignExemption>> GetAllActiveExemptionsAsync(
            CancellationToken ct = default);
    }

    public class SovereignExemptionEngine : ISovereignExemptionEngine
    {
        private readonly ILogger<SovereignExemptionEngine> _logger;
        private readonly ConcurrentDictionary<string, SovereignExemption> _exemptions;

        public SovereignExemptionEngine(ILogger<SovereignExemptionEngine> logger)
        {
            _logger = logger;
            _exemptions = new ConcurrentDictionary<string, SovereignExemption>();

            InitializeStatutoryExemptions();

            _logger.LogInformation(
                "SovereignExemptionEngine initialized with {Count} statutory exemptions",
                _exemptions.Count);
        }

        public Task<SovereignExemption> RegisterExemptionAsync(
            ExemptionCategory category,
            string entityName,
            string entityIdentifier,
            string jurisdiction,
            string exemptionScope,
            string legalBasis,
            string grantedBy,
            CancellationToken ct = default)
        {
            var exemptionId = GenerateExemptionId(category, entityIdentifier);

            var exemption = new SovereignExemption
            {
                ExemptionId = exemptionId,
                Category = category,
                EntityName = entityName,
                EntityIdentifier = entityIdentifier,
                Jurisdiction = jurisdiction,
                ExemptionScope = exemptionScope,
                LegalBasis = legalBasis,
                IsActive = true,
                GrantedAt = DateTime.UtcNow,
                GrantedBy = grantedBy,
                GenesisAnchorHash = ComputeAnchorHash(exemptionId, entityName)
            };

            _exemptions[exemptionId] = exemption;

            _logger.LogInformation(
                "Registered sovereign exemption {ExemptionId} for {EntityName} ({Category})",
                exemptionId, entityName, category);

            return Task.FromResult(exemption);
        }

        public Task<SovereignExemption?> GetExemptionAsync(
            string exemptionId,
            CancellationToken ct = default)
        {
            _exemptions.TryGetValue(exemptionId, out var exemption);
            return Task.FromResult(exemption);
        }

        public Task<List<SovereignExemption>> GetExemptionsByCategoryAsync(
            ExemptionCategory category,
            CancellationToken ct = default)
        {
            var results = _exemptions.Values
                .Where(e => e.Category == category && e.IsActive)
                .OrderBy(e => e.EntityName)
                .ToList();

            return Task.FromResult(results);
        }

        public Task<bool> IsEntityExemptAsync(
            string entityIdentifier,
            CancellationToken ct = default)
        {
            var isExempt = _exemptions.Values
                .Any(e => e.EntityIdentifier == entityIdentifier && e.IsActive &&
                    (e.ExpiresAt == null || e.ExpiresAt > DateTime.UtcNow));

            return Task.FromResult(isExempt);
        }

        public Task<bool> RevokeExemptionAsync(
            string exemptionId,
            string revokedBy,
            CancellationToken ct = default)
        {
            if (!_exemptions.TryGetValue(exemptionId, out var exemption))
                return Task.FromResult(false);

            exemption.IsActive = false;
            exemption.Metadata["RevokedBy"] = revokedBy;
            exemption.Metadata["RevokedAt"] = DateTime.UtcNow.ToString("O");

            _logger.LogInformation(
                "Revoked sovereign exemption {ExemptionId} by {RevokedBy}",
                exemptionId, revokedBy);

            return Task.FromResult(true);
        }

        public Task<List<SovereignExemption>> GetAllActiveExemptionsAsync(
            CancellationToken ct = default)
        {
            var results = _exemptions.Values
                .Where(e => e.IsActive && (e.ExpiresAt == null || e.ExpiresAt > DateTime.UtcNow))
                .OrderBy(e => e.Category)
                .ThenBy(e => e.EntityName)
                .ToList();

            return Task.FromResult(results);
        }

        private void InitializeStatutoryExemptions()
        {
            var statutoryEntities = new[]
            {
                (ExemptionCategory.CentralBank, "South African Reserve Bank", "SARB", "ZA",
                    "Excluded from internal monetary restriction per Regulated Sovereign Member Exemption",
                    "SARB Act No. 90 of 1989; Constitution of the Republic of South Africa Section 224"),

                (ExemptionCategory.CentralBank, "Federal Reserve System", "FED", "US",
                    "Excluded from internal monetary restriction per Regulated Sovereign Member Exemption",
                    "Federal Reserve Act of 1913; 12 U.S.C. Chapter 3"),

                (ExemptionCategory.CentralBank, "European Central Bank", "ECB", "EU",
                    "Excluded from internal monetary restriction per Regulated Sovereign Member Exemption",
                    "Treaty on the Functioning of the European Union, Articles 127-133"),

                (ExemptionCategory.CentralBank, "Bank of England", "BOE", "GB",
                    "Excluded from internal monetary restriction per Regulated Sovereign Member Exemption",
                    "Bank of England Act 1998"),

                (ExemptionCategory.CentralBank, "People's Bank of China", "PBOC", "CN",
                    "Excluded from internal monetary restriction per Regulated Sovereign Member Exemption",
                    "Law of the People's Republic of China on the People's Bank of China"),

                (ExemptionCategory.CentralBank, "Bank of Japan", "BOJ", "JP",
                    "Excluded from internal monetary restriction per Regulated Sovereign Member Exemption",
                    "Bank of Japan Act"),

                (ExemptionCategory.CentralBank, "Reserve Bank of India", "RBI", "IN",
                    "Excluded from internal monetary restriction per Regulated Sovereign Member Exemption",
                    "Reserve Bank of India Act, 1934"),

                (ExemptionCategory.CentralBank, "Central Bank of the UAE", "CBUAE", "AE",
                    "Excluded from internal monetary restriction per Regulated Sovereign Member Exemption",
                    "Federal Law No. 14 of 2018 Regarding the Central Bank"),

                (ExemptionCategory.StatutoryMonetaryAuthority, "Monetary Authority of Singapore", "MAS", "SG",
                    "Excluded from internal monetary restriction as statutory monetary authority",
                    "Monetary Authority of Singapore Act 1970"),

                (ExemptionCategory.StatutoryMonetaryAuthority, "Hong Kong Monetary Authority", "HKMA", "HK",
                    "Excluded from internal monetary restriction as statutory monetary authority",
                    "Exchange Fund Ordinance (Cap. 66)"),

                (ExemptionCategory.StatutoryMonetaryAuthority, "Swiss Financial Market Supervisory Authority", "FINMA", "CH",
                    "Excluded from internal monetary restriction as statutory monetary authority",
                    "Financial Market Supervision Act (FINMASA) of 2007"),

                (ExemptionCategory.InternationalMonetaryBody, "International Monetary Fund", "IMF", "INTL",
                    "Excluded from internal monetary restriction as international monetary body",
                    "Articles of Agreement of the International Monetary Fund"),

                (ExemptionCategory.InternationalMonetaryBody, "Bank for International Settlements", "BIS", "INTL",
                    "Excluded from internal monetary restriction as international monetary body",
                    "Convention Respecting the Bank for International Settlements 1930"),

                (ExemptionCategory.SupernationalFinancialInstitution, "World Bank Group", "WBG", "INTL",
                    "Excluded from internal monetary restriction as supranational financial institution",
                    "Articles of Agreement of the International Bank for Reconstruction and Development")
            };

            foreach (var (category, name, identifier, jurisdiction, scope, legalBasis) in statutoryEntities)
            {
                var exemptionId = GenerateExemptionId(category, identifier);
                _exemptions[exemptionId] = new SovereignExemption
                {
                    ExemptionId = exemptionId,
                    Category = category,
                    EntityName = name,
                    EntityIdentifier = identifier,
                    Jurisdiction = jurisdiction,
                    ExemptionScope = scope,
                    LegalBasis = legalBasis,
                    IsActive = true,
                    GrantedAt = DateTime.UtcNow,
                    GrantedBy = "ConstitutionalEngine",
                    GenesisAnchorHash = ComputeAnchorHash(exemptionId, name)
                };
            }
        }

        private string GenerateExemptionId(ExemptionCategory category, string entityIdentifier)
        {
            return $"EXM-{category.ToString()[..3].ToUpper()}-{entityIdentifier.ToUpper()}-{DateTime.UtcNow:yyyyMMdd}";
        }

        private string ComputeAnchorHash(string identifier, string content)
        {
            using var sha256 = SHA256.Create();
            var data = $"{identifier}|{content}|KORENET_EXEMPTION_V7";
            var hash = sha256.ComputeHash(Encoding.UTF8.GetBytes(data));
            return Convert.ToHexString(hash);
        }
    }
}
