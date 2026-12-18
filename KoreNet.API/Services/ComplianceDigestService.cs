using System;
using System.Collections.Generic;
using System.Linq;
using System.Reflection;
using System.Threading.Tasks;
using global::Common.Fabric.Services;
using global::Common.Fabric.Audit;
using KoreVault.Master.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    public interface IComplianceDigestService
    {
        Task<ComplianceDigestResult> GenerateComplianceDigestAsync();
        Task<VaultComplianceStatus> GetVaultComplianceStatusAsync(string vaultId);
        Task<BankPairingStatus> GetBankPairingStatusAsync(string vaultId);
    }

    public class ComplianceDigestService : IComplianceDigestService
    {
        private readonly ILogger<ComplianceDigestService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IKoreVaultMasterService _masterService;
        private readonly IConfigMapVaultService _configMapVaultService;
        private readonly IConfiguration _configuration;


        public ComplianceDigestService(
            ILogger<ComplianceDigestService> logger,
            IAuditTrail auditTrail,
            IKoreVaultMasterService masterService,
            IConfigMapVaultService configMapVaultService,
            IConfiguration configuration)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _masterService = masterService;
            _configMapVaultService = configMapVaultService;
            _configuration = configuration;
        }

        public async Task<ComplianceDigestResult> GenerateComplianceDigestAsync()
        {
            var digestId = $"DIG-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            var timestamp = DateTime.UtcNow;

            var vaultMappings = await _configMapVaultService.LoadVaultMappingsAsync();
            var institutionalMappings = ConvertToInstitutionalMappings(vaultMappings);

            await _auditTrail.LogAsync("ComplianceDigestGeneration", new
            {
                digestId,
                timestamp,
                vaultCount = institutionalMappings.Count
            });

            var vaultStatuses = new List<VaultComplianceEntry>();

            foreach (var mapping in institutionalMappings)
            {
                var vaultStatus = await EvaluateCompliancePolicyAsync(mapping.Key, mapping.Value);
                var bankPairingStatus = CreateBankPairingStatus(mapping.Value);

                var actualStatus = DetermineActualStatus(vaultStatus, bankPairingStatus, mapping.Value);
                var configEntry = vaultMappings[mapping.Key];

                vaultStatuses.Add(new VaultComplianceEntry
                {
                    VaultName = mapping.Key,
                    BankName = mapping.Value.BankName,
                    SwiftCode = mapping.Value.SwiftCode,
                    KoreId = string.Empty,
                    LocalIds = configEntry.LocalIds ?? Array.Empty<string>(),
                    ExpectedStatus = mapping.Value.ExpectedStatus,
                    ActualStatus = actualStatus,
                    StatusText = GetStatusText(actualStatus),
                    LastUpdated = vaultStatus?.LastUpdated ?? timestamp,
                    ComplianceScore = vaultStatus?.ComplianceScore ?? 0.0,
                    BankPairingId = bankPairingStatus.PairingId,
                    Jurisdiction = mapping.Value.Jurisdiction
                });
            }

            var result = new ComplianceDigestResult
            {
                DigestId = digestId,
                GeneratedAt = timestamp,
                SystemVersion = Assembly.GetExecutingAssembly().GetName().Version?.ToString() ?? "configuration-audit-v1",
                SystemStatus = "READ_ONLY_CONFIGURATION_AUDIT",
                MasterVaultId = _configuration["KoreVault:MasterVaultId"]
                    ?? _configuration["KOREVAULT_MASTER_VAULT_ID"]
                    ?? "NOT_CONFIGURED",
                MasterVaultBalance = "UNAVAILABLE_READ_ONLY",
                VaultEntries = vaultStatuses,
                ComplianceSummary = GenerateComplianceSummary(vaultStatuses),
                NextAuditDate = timestamp.AddDays(90)
            };

            await _auditTrail.LogAsync("ComplianceDigestCompleted", new
            {
                digestId,
                vaultCount = vaultStatuses.Count,
                pendingVerificationCount = vaultStatuses.Count(v => v.ActualStatus == "PENDING_BANK_VERIFICATION"),
                complianceFailureCount = vaultStatuses.Count(v => v.ActualStatus == "COMPLIANCE_FAILED"),
                configurationGapCount = vaultStatuses.Count(v => v.ActualStatus == "CONFIGURATION_GAP")
            });

            return result;
        }

        public async Task<VaultComplianceStatus> GetVaultComplianceStatusAsync(string vaultId)
        {
            var vaultMappings = await _configMapVaultService.LoadVaultMappingsAsync();
            var institutionalMappings = ConvertToInstitutionalMappings(vaultMappings);

            if (!institutionalMappings.TryGetValue(vaultId, out var mapping))
            {
                await _auditTrail.LogAsync("ComplianceDigestUnknownVault", new
                {
                    vaultId,
                    errorType = "UNKNOWN_VAULT",
                    timestamp = DateTime.UtcNow
                });
                return new VaultComplianceStatus
                {
                    KoreId = vaultId,
                    IsCompliant = false,
                    ComplianceScore = 0.0,
                    LastUpdated = DateTime.UtcNow,
                    ValidationResults = new[] { "UNKNOWN_VAULT" }
                };
            }

            return await EvaluateCompliancePolicyAsync(vaultId, mapping);
        }

        private async Task<VaultComplianceStatus> EvaluateCompliancePolicyAsync(
            string vaultId,
            InstitutionalVaultMapping mapping)
        {
            try
            {
                var complianceRequest = new KoreVault.Master.Models.ComplianceRequest
                {
                    TransactionId = "COMPLIANCE-DIGEST-POLICY-PROBE",
                    Amount = 0,
                    Currency = "N/A",
                    Jurisdiction = mapping.Jurisdiction,
                    SourceAccount = vaultId,
                    DestinationAccount = vaultId
                };

                var complianceResult = await _masterService.ValidateComplianceAsync(complianceRequest);
                var validationResults = complianceResult.ValidationResults?
                    .Select(result => result.CheckType)
                    .Where(checkType => !string.IsNullOrWhiteSpace(checkType))
                    .ToList() ?? new List<string>();
                validationResults.Insert(0, "POLICY_EVALUATED");

                return new VaultComplianceStatus
                {
                    KoreId = vaultId,
                    IsCompliant = complianceResult.IsCompliant,
                    ComplianceScore = complianceResult.ComplianceScore,
                    LastUpdated = DateTime.UtcNow,
                    ValidationResults = validationResults.ToArray()
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Compliance policy evaluation failed closed for vault {VaultId}", vaultId);
                await _auditTrail.LogAsync("ComplianceDigestPolicyEvaluationFailed", new
                {
                    vaultId,
                    errorType = ex.GetType().Name,
                    timestamp = DateTime.UtcNow
                });

                return new VaultComplianceStatus
                {
                    KoreId = vaultId,
                    IsCompliant = false,
                    ComplianceScore = 0.0,
                    LastUpdated = DateTime.UtcNow,
                    ValidationResults = new[] { "POLICY_EVALUATION_ERROR" }
                };
            }
        }

        public async Task<BankPairingStatus> GetBankPairingStatusAsync(string vaultId)
        {
            try
            {
                var vaultMappings = await _configMapVaultService.LoadVaultMappingsAsync();
                var institutionalMappings = ConvertToInstitutionalMappings(vaultMappings);

                if (!institutionalMappings.TryGetValue(vaultId, out var mapping))
                {
                    return new BankPairingStatus { Status = "UNKNOWN_VAULT" };
                }

                return CreateBankPairingStatus(mapping);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Bank pairing configuration audit failed closed for vault {VaultId}", vaultId);
                await _auditTrail.LogAsync("ComplianceDigestBankPairingAuditFailed", new
                {
                    vaultId,
                    errorType = ex.GetType().Name,
                    timestamp = DateTime.UtcNow
                });
                return new BankPairingStatus { Status = "CONFIGURATION_ERROR" };
            }
        }

        private static BankPairingStatus CreateBankPairingStatus(InstitutionalVaultMapping mapping)
        {
            var hasConfiguredSwiftCode = !string.IsNullOrWhiteSpace(mapping.SwiftCode)
                && !string.Equals(mapping.SwiftCode, "UNKNOWN", StringComparison.OrdinalIgnoreCase);

            return new BankPairingStatus
            {
                PairingId = string.Empty,
                BankName = mapping.BankName,
                SwiftCode = mapping.SwiftCode,
                IsPaired = false,
                PairingDate = null,
                Status = hasConfiguredSwiftCode ? "CONFIGURED_UNVERIFIED" : "NOT_CONFIGURED"
            };
        }

        private static string DetermineActualStatus(VaultComplianceStatus vaultStatus, BankPairingStatus bankStatus, InstitutionalVaultMapping mapping)
        {
            if (string.IsNullOrWhiteSpace(mapping.SwiftCode)
                || string.Equals(mapping.SwiftCode, "UNKNOWN", StringComparison.OrdinalIgnoreCase))
                return "CONFIGURATION_GAP";

            if (!vaultStatus.IsCompliant)
                return "COMPLIANCE_FAILED";

            if (!bankStatus.IsPaired)
                return "PENDING_BANK_VERIFICATION";

            return "VERIFIED";
        }

        private string GetStatusText(string status)
        {
            return status switch
            {
                "SYNCED" => "✅ Fully Synced & Bank ID Assigned",
                "PENDING_BANK_VERIFICATION" => "Bank configuration present; external pairing not verified",
                "COMPLIANCE_FAILED" => "Compliance policy evaluation failed closed",
                "CONFIGURATION_GAP" => "Required bank configuration is missing or unknown",
                _ => "⚠ Unknown status"
            };
        }

        private ComplianceSummary GenerateComplianceSummary(List<VaultComplianceEntry> entries)
        {
            return new ComplianceSummary
            {
                TotalVaults = entries.Count,
                SyncedVaults = entries.Count(e => e.ActualStatus == "SYNCED"),
                PendingBankId = entries.Count(e => e.ActualStatus == "PENDING_BANK_VERIFICATION"),
                BlockedSignatures = entries.Count(e => e.ActualStatus == "COMPLIANCE_FAILED" || e.ActualStatus == "CONFIGURATION_GAP"),
                PendingBankVerification = entries.Count(e => e.ActualStatus == "PENDING_BANK_VERIFICATION"),
                ComplianceFailures = entries.Count(e => e.ActualStatus == "COMPLIANCE_FAILED"),
                ConfigurationGaps = entries.Count(e => e.ActualStatus == "CONFIGURATION_GAP"),
                AverageComplianceScore = entries.Count == 0 ? 0.0 : entries.Average(e => e.ComplianceScore),
                HighRiskVaults = entries.Where(e => e.ComplianceScore < 0.8).Select(e => e.VaultName).ToArray(),
                NextActions = GenerateNextActions(entries)
            };
        }

        private string[] GenerateNextActions(List<VaultComplianceEntry> entries)
        {
            var actions = new List<string>();

            var pendingBankId = entries.Where(e => e.ActualStatus == "PENDING_BANK_VERIFICATION").ToList();
            if (pendingBankId.Any())
            {
                actions.Add($"Obtain external bank pairing evidence for: {string.Join(", ", pendingBankId.Select(v => v.VaultName))}");
            }

            var blockedSignatures = entries.Where(e => e.ActualStatus == "COMPLIANCE_FAILED").ToList();
            if (blockedSignatures.Any())
            {
                actions.Add($"Review failed compliance policy evaluations for: {string.Join(", ", blockedSignatures.Select(v => v.VaultName))}");
            }

            var configurationGaps = entries.Where(e => e.ActualStatus == "CONFIGURATION_GAP").ToList();
            if (configurationGaps.Any())
            {
                actions.Add($"Complete bank configuration for: {string.Join(", ", configurationGaps.Select(v => v.VaultName))}");
            }

            var lowCompliance = entries.Where(e => e.ComplianceScore < 0.9).ToList();
            if (lowCompliance.Any())
            {
                actions.Add($"Improve compliance scores for: {string.Join(", ", lowCompliance.Select(v => v.VaultName))}");
            }

            return actions.ToArray();
        }

        private Dictionary<string, InstitutionalVaultMapping> ConvertToInstitutionalMappings(Dictionary<string, VaultConfigEntry> vaultMappings)
        {
            var institutionalMappings = new Dictionary<string, InstitutionalVaultMapping>();

            foreach (var kvp in vaultMappings)
            {
                var vaultName = kvp.Key;
                var configEntry = kvp.Value;

                institutionalMappings[vaultName] = new InstitutionalVaultMapping
                {
                    BankName = GetBankNameFromVaultName(vaultName),
                    SwiftCode = GetSwiftCodeFromVaultName(vaultName),
                    LocalIdPrefix = GetLocalIdPrefixFromVaultName(vaultName),
                    Jurisdiction = GetJurisdictionFromVaultName(vaultName),
                    ExpectedStatus = configEntry.Status
                };
            }

            return institutionalMappings;
        }

        private string GetBankNameFromVaultName(string vaultName)
        {
            return vaultName switch
            {
                "NBD" => "Emirates NBD",
                "Sasfin" => "Sasfin Bank",
                "Millennium_BIM" => "Millennium BIM",
                "Capitec" => "Capitec Bank",
                "Investec" => "Investec Bank",
                "BNYM" => "Bank of New York Mellon",
                "Garland_Holdings" => "Garland Holdings Trust",
                "ABSA" => "ABSA Bank",
                "FNB" => "First National Bank",
                "Nedbank" => "Nedbank",
                "Standard_Bank" => "Standard Bank",
                "Discovery_Bank" => "Discovery Bank",
                "TymeBank" => "TymeBank",
                "African_Bank" => "African Bank",
                "Bidvest_Bank" => "Bidvest Bank",
                "Mercantile_Bank" => "Mercantile Bank",
                "Grindrod_Bank" => "Grindrod Bank",
                _ => vaultName
            };
        }

        private string GetSwiftCodeFromVaultName(string vaultName)
        {
            return vaultName switch
            {
                "NBD" => "EBILAEAD",
                "Sasfin" => "SAFNZAJJ",
                "Millennium_BIM" => "BMILMZMX",
                "Capitec" => "CABLZAJJ",
                "Investec" => "IVESZAJJ",
                "BNYM" => "IRVTUS3N",
                "Garland_Holdings" => "FIRNZAJJ",
                "ABSA" => "ABSA ZAJJ",
                "FNB" => "FIRNZAJJ",
                "Nedbank" => "NEDSZAJJ",
                "Standard_Bank" => "SBZAZAJJ",
                "Discovery_Bank" => "DISCZA22",
                "TymeBank" => "CBZAZAJJ",
                "African_Bank" => "AFRCZAJJ",
                "Bidvest_Bank" => "BIDVZAJJ",
                "Mercantile_Bank" => "MERCZA22",
                "Grindrod_Bank" => "GRINZAJJ",
                _ => "UNKNOWN"
            };
        }

        private string GetLocalIdPrefixFromVaultName(string vaultName)
        {
            return vaultName switch
            {
                "NBD" => "NBD-VAULT",
                "Sasfin" => "SASF-VAULT",
                "Millennium_BIM" => "MBIM",
                "Capitec" => "CAP-VAULT",
                "Investec" => "INV-VAULT",
                "BNYM" => "BNYM-ESC",
                "Garland_Holdings" => "GAR-VAULT",
                "ABSA" => "ABSA-VAULT",
                "FNB" => "FNB-VAULT",
                "Nedbank" => "NED-VAULT",
                "Standard_Bank" => "STD-VAULT",
                "Discovery_Bank" => "DISC-VAULT",
                "TymeBank" => "TYME-VAULT",
                "African_Bank" => "AFB-VAULT",
                "Bidvest_Bank" => "BID-VAULT",
                "Mercantile_Bank" => "MERC-VAULT",
                "Grindrod_Bank" => "GRIN-VAULT",
                _ => $"{vaultName}-VAULT"
            };
        }

        private string GetJurisdictionFromVaultName(string vaultName)
        {
            return vaultName switch
            {
                "NBD" => "AE",
                "Millennium_BIM" => "MZ",
                "BNYM" => "US",
                _ => "ZA"
            };
        }
    }

    public class InstitutionalVaultMapping
    {
        public string BankName { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public string LocalIdPrefix { get; set; } = string.Empty;
        public string Jurisdiction { get; set; } = string.Empty;
        public string ExpectedStatus { get; set; } = string.Empty;
    }

    public class VaultComplianceStatus
    {
        public string KoreId { get; set; } = string.Empty;
        public bool IsCompliant { get; set; }
        public double ComplianceScore { get; set; }
        public DateTime LastUpdated { get; set; }
        public string[] ValidationResults { get; set; } = Array.Empty<string>();
    }

    public class BankPairingStatus
    {
        public string PairingId { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public bool IsPaired { get; set; }
        public DateTime? PairingDate { get; set; }
        public string Status { get; set; } = string.Empty;
    }

    public class ComplianceDigestResult
    {
        public string DigestId { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public string SystemVersion { get; set; } = string.Empty;
        public string SystemStatus { get; set; } = string.Empty;
        public string MasterVaultId { get; set; } = string.Empty;
        public string MasterVaultBalance { get; set; } = string.Empty;
        public List<VaultComplianceEntry> VaultEntries { get; set; } = new();
        public ComplianceSummary ComplianceSummary { get; set; } = new();
        public DateTime NextAuditDate { get; set; }
    }

    public class VaultComplianceEntry
    {
        public string VaultName { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string[] LocalIds { get; set; } = Array.Empty<string>();
        public string ExpectedStatus { get; set; } = string.Empty;
        public string ActualStatus { get; set; } = string.Empty;
        public string StatusText { get; set; } = string.Empty;
        public DateTime LastUpdated { get; set; }
        public double ComplianceScore { get; set; }
        public string? BankPairingId { get; set; }
        public string Jurisdiction { get; set; } = string.Empty;
    }

    public class ComplianceSummary
    {
        public int TotalVaults { get; set; }
        public int SyncedVaults { get; set; }
        public int PendingBankId { get; set; }
        public int BlockedSignatures { get; set; }
        public int PendingBankVerification { get; set; }
        public int ComplianceFailures { get; set; }
        public int ConfigurationGaps { get; set; }
        public double AverageComplianceScore { get; set; }
        public string[] HighRiskVaults { get; set; } = Array.Empty<string>();
        public string[] NextActions { get; set; } = Array.Empty<string>();
    }
}
