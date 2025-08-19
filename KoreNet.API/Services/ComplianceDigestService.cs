using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading.Tasks;
using Common.Fabric.Services;
using Common.Fabric.Audit;
using Fabric.Data.Services;
using KoreVault.Master.Services;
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
        private readonly IKoreIdService _koreIdService;
        private readonly IKoreVaultMasterService _masterService;
        private readonly VaultGrpcService _vaultGrpcService;

        private readonly Dictionary<string, InstitutionalVaultMapping> _vaultMappings = new()
        {
            ["NBD"] = new InstitutionalVaultMapping
            {
                BankName = "Emirates NBD",
                SwiftCode = "EBILAEAD",
                LocalIdPrefix = "NBD-VAULT",
                Jurisdiction = "AE",
                ExpectedStatus = "SYNCED"
            },
            ["Sasfin"] = new InstitutionalVaultMapping
            {
                BankName = "Sasfin Bank",
                SwiftCode = "SAFNZAJJ",
                LocalIdPrefix = "SASF-VAULT",
                Jurisdiction = "ZA",
                ExpectedStatus = "SYNCED"
            },
            ["Millennium_BIM"] = new InstitutionalVaultMapping
            {
                BankName = "Millennium BIM",
                SwiftCode = "BMILMZMX",
                LocalIdPrefix = "MBIM",
                Jurisdiction = "MZ",
                ExpectedStatus = "SYNCED"
            },
            ["Capitec"] = new InstitutionalVaultMapping
            {
                BankName = "Capitec Bank",
                SwiftCode = "CABLZAJJ",
                LocalIdPrefix = "CAP-VAULT",
                Jurisdiction = "ZA",
                ExpectedStatus = "PENDING_BANK_ID"
            },
            ["Investec"] = new InstitutionalVaultMapping
            {
                BankName = "Investec Bank",
                SwiftCode = "IVESZAJJ",
                LocalIdPrefix = "INV-VAULT",
                Jurisdiction = "ZA",
                ExpectedStatus = "PENDING_BANK_ID"
            },
            ["BNYM"] = new InstitutionalVaultMapping
            {
                BankName = "Bank of New York Mellon",
                SwiftCode = "IRVTUS3N",
                LocalIdPrefix = "BNYM-ESC",
                Jurisdiction = "US",
                ExpectedStatus = "BLOCKED_SIGNATURES"
            },
            ["Garland_Holdings"] = new InstitutionalVaultMapping
            {
                BankName = "Garland Holdings Trust",
                SwiftCode = "FIRNZAJJ",
                LocalIdPrefix = "GAR-VAULT",
                Jurisdiction = "ZA",
                ExpectedStatus = "BLOCKED_SIGNATURES"
            }
        };

        public ComplianceDigestService(
            ILogger<ComplianceDigestService> logger,
            IAuditTrail auditTrail,
            IKoreIdService koreIdService,
            IKoreVaultMasterService masterService,
            VaultGrpcService vaultGrpcService)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _koreIdService = koreIdService;
            _masterService = masterService;
            _vaultGrpcService = vaultGrpcService;
        }

        public async Task<ComplianceDigestResult> GenerateComplianceDigestAsync()
        {
            var digestId = _koreIdService.GenerateEntityKoreId();
            var timestamp = DateTime.UtcNow;

            await _auditTrail.LogAsync("ComplianceDigestGeneration", new
            {
                digestId,
                timestamp,
                vaultCount = _vaultMappings.Count
            });

            var systemStatus = await _masterService.GetSystemStatusAsync();
            var vaultStatuses = new List<VaultComplianceEntry>();

            foreach (var mapping in _vaultMappings)
            {
                var vaultStatus = await GetVaultComplianceStatusAsync(mapping.Key);
                var bankPairingStatus = await GetBankPairingStatusAsync(mapping.Key);

                var actualStatus = DetermineActualStatus(vaultStatus, bankPairingStatus, mapping.Value);
                var localIds = await GenerateLocalIdsAsync(mapping.Key, mapping.Value);
                var vaultKoreId = await GenerateVaultKoreIdAsync(mapping.Key);

                vaultStatuses.Add(new VaultComplianceEntry
                {
                    VaultName = mapping.Key,
                    BankName = mapping.Value.BankName,
                    SwiftCode = mapping.Value.SwiftCode,
                    KoreId = vaultKoreId,
                    LocalIds = localIds,
                    ExpectedStatus = mapping.Value.ExpectedStatus,
                    ActualStatus = actualStatus,
                    StatusText = GetStatusText(actualStatus),
                    LastUpdated = vaultStatus?.LastUpdated ?? timestamp,
                    ComplianceScore = vaultStatus?.ComplianceScore ?? 0.0,
                    BankPairingId = bankPairingStatus?.PairingId,
                    Jurisdiction = mapping.Value.Jurisdiction
                });
            }

            var result = new ComplianceDigestResult
            {
                DigestId = digestId,
                GeneratedAt = timestamp,
                SystemVersion = systemStatus.Version,
                SystemStatus = systemStatus.Status,
                MasterVaultId = systemStatus.MasterVault.VaultId,
                MasterVaultBalance = systemStatus.MasterVault.CurrentBalance,
                VaultEntries = vaultStatuses,
                ComplianceSummary = GenerateComplianceSummary(vaultStatuses),
                NextAuditDate = systemStatus.LastAudit.AddDays(90)
            };

            await _auditTrail.LogAsync("ComplianceDigestCompleted", new
            {
                digestId,
                vaultCount = vaultStatuses.Count,
                syncedCount = vaultStatuses.Count(v => v.ActualStatus == "SYNCED"),
                pendingCount = vaultStatuses.Count(v => v.ActualStatus == "PENDING_BANK_ID"),
                blockedCount = vaultStatuses.Count(v => v.ActualStatus == "BLOCKED_SIGNATURES")
            });

            return result;
        }

        public async Task<VaultComplianceStatus> GetVaultComplianceStatusAsync(string vaultId)
        {
            try
            {
                var complianceRequest = new KoreVault.Master.Models.ComplianceRequest
                {
                    TransactionId = _koreIdService.GenerateTransactionKoreId(),
                    Amount = 1000000, // Standard compliance check amount
                    Jurisdiction = _vaultMappings.ContainsKey(vaultId) ? _vaultMappings[vaultId].Jurisdiction : "ZA"
                };

                var complianceResult = await _masterService.ValidateComplianceAsync(complianceRequest);

                return new VaultComplianceStatus
                {
                    KoreId = complianceRequest.TransactionId,
                    IsCompliant = complianceResult.IsCompliant,
                    ComplianceScore = complianceResult.ComplianceScore,
                    LastUpdated = DateTime.UtcNow,
                    ValidationResults = complianceResult.ValidationResults?.Select(r => r.CheckType).ToArray() ?? Array.Empty<string>()
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get vault compliance status for {VaultId}", vaultId);
                return new VaultComplianceStatus
                {
                    KoreId = "ERROR",
                    IsCompliant = false,
                    ComplianceScore = 0.0,
                    LastUpdated = DateTime.UtcNow,
                    ValidationResults = new[] { "ERROR" }
                };
            }
        }

        public async Task<BankPairingStatus> GetBankPairingStatusAsync(string vaultId)
        {
            try
            {
                if (!_vaultMappings.ContainsKey(vaultId))
                    return null;

                var mapping = _vaultMappings[vaultId];
                var pairingId = _koreIdService.GenerateEntityKoreId();

                await Task.Delay(50);

                return new BankPairingStatus
                {
                    PairingId = pairingId,
                    BankName = mapping.BankName,
                    SwiftCode = mapping.SwiftCode,
                    IsPaired = mapping.ExpectedStatus == "SYNCED",
                    PairingDate = mapping.ExpectedStatus == "SYNCED" ? DateTime.UtcNow.AddDays(-30) : null,
                    Status = mapping.ExpectedStatus == "SYNCED" ? "ACTIVE" : "PENDING"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get bank pairing status for {VaultId}", vaultId);
                return null;
            }
        }

        private string DetermineActualStatus(VaultComplianceStatus vaultStatus, BankPairingStatus bankStatus, InstitutionalVaultMapping mapping)
        {
            if (vaultStatus == null || !vaultStatus.IsCompliant)
                return "BLOCKED_SIGNATURES";

            if (bankStatus == null || !bankStatus.IsPaired)
                return "PENDING_BANK_ID";

            if (vaultStatus.ComplianceScore >= 0.95 && bankStatus.IsPaired)
                return "SYNCED";

            return mapping.ExpectedStatus;
        }

        private async Task<string> GenerateVaultKoreIdAsync(string vaultName)
        {
            var currency = GetVaultCurrency(vaultName);
            var koreId = await _koreIdService.GenerateKoreIdDisplayAsync("01", null, currency);
            
            if (!_koreIdService.ValidateKoreId(koreId))
            {
                _logger.LogWarning($"Generated invalid KoreId for vault {vaultName}: {koreId}");
                return await _koreIdService.GenerateKoreIdDisplayAsync("01", null, "USD");
            }
            
            return koreId;
        }

        private string GetVaultCurrency(string vaultName)
        {
            return vaultName switch
            {
                "NBD" => "AED",
                "Sasfin" => "ZAR",
                "Capitec" => "ZAR", 
                "Investec" => "ZAR",
                "Garland_Holdings" => "ZAR",
                "BNYM" => "USD",
                "Millennium_BIM" => "USD",
                _ => "USD"
            };
        }

        private async Task<string[]> GenerateLocalIdsAsync(string vaultName, InstitutionalVaultMapping mapping)
        {
            var baseId = $"{mapping.LocalIdPrefix}-{DateTime.UtcNow:yyyyMM}";
            
            return vaultName switch
            {
                "NBD" => new[] { $"{baseId}-0097745-{mapping.Jurisdiction}" },
                "Sasfin" => new[] { $"{baseId}-001", $"{baseId}-002" },
                "Millennium_BIM" => new[] { $"{baseId}-RES-060B", $"{baseId}-CALL-050B" },
                "Capitec" => new[] { $"{baseId}-004" },
                "Investec" => new[] { $"{baseId}-007" },
                "BNYM" => new[] { $"{baseId}-ESC-002" },
                "Garland_Holdings" => new[] { $"{baseId}-003" },
                _ => new[] { $"{baseId}-001" }
            };
        }

        private string GetStatusText(string status)
        {
            return status switch
            {
                "SYNCED" => "✅ Fully Synced & Bank ID Assigned",
                "PENDING_BANK_ID" => "🟡 Synced but Pending Bank ID",
                "BLOCKED_SIGNATURES" => "🔴 Not Fully Synced / No Bank ID",
                _ => "⚠ Unknown status"
            };
        }

        private ComplianceSummary GenerateComplianceSummary(List<VaultComplianceEntry> entries)
        {
            return new ComplianceSummary
            {
                TotalVaults = entries.Count,
                SyncedVaults = entries.Count(e => e.ActualStatus == "SYNCED"),
                PendingBankId = entries.Count(e => e.ActualStatus == "PENDING_BANK_ID"),
                BlockedSignatures = entries.Count(e => e.ActualStatus == "BLOCKED_SIGNATURES"),
                AverageComplianceScore = entries.Average(e => e.ComplianceScore),
                HighRiskVaults = entries.Where(e => e.ComplianceScore < 0.8).Select(e => e.VaultName).ToArray(),
                NextActions = GenerateNextActions(entries)
            };
        }

        private string[] GenerateNextActions(List<VaultComplianceEntry> entries)
        {
            var actions = new List<string>();

            var pendingBankId = entries.Where(e => e.ActualStatus == "PENDING_BANK_ID").ToList();
            if (pendingBankId.Any())
            {
                actions.Add($"Complete bank ID assignment for: {string.Join(", ", pendingBankId.Select(v => v.VaultName))}");
            }

            var blockedSignatures = entries.Where(e => e.ActualStatus == "BLOCKED_SIGNATURES").ToList();
            if (blockedSignatures.Any())
            {
                actions.Add($"Resolve signature blocks for: {string.Join(", ", blockedSignatures.Select(v => v.VaultName))}");
            }

            var lowCompliance = entries.Where(e => e.ComplianceScore < 0.9).ToList();
            if (lowCompliance.Any())
            {
                actions.Add($"Improve compliance scores for: {string.Join(", ", lowCompliance.Select(v => v.VaultName))}");
            }

            return actions.ToArray();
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
        public double AverageComplianceScore { get; set; }
        public string[] HighRiskVaults { get; set; } = Array.Empty<string>();
        public string[] NextActions { get; set; } = Array.Empty<string>();
    }
}
