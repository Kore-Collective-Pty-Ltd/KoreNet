<<<<<<< HEAD
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Services;
using Common.Fabric.Audit;
using System;
using System.Threading.Tasks;
using System.Text.Json;
using System.IO;
using System.Linq;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public class ComplianceDigestController : ControllerBase
    {
        private readonly IComplianceDigestService _complianceDigestService;
        private readonly IAuditTrail _auditTrail;

        public ComplianceDigestController(
            IComplianceDigestService complianceDigestService,
            IAuditTrail auditTrail)
        {
            _complianceDigestService = complianceDigestService;
            _auditTrail = auditTrail;
        }

        [HttpGet("generate")]
        public async Task<IActionResult> GenerateComplianceDigest([FromQuery] string format = "json")
        {
            try
            {
                var userId = User.Identity?.Name ?? "unknown";
                
                await _auditTrail.LogAsync("ComplianceDigestRequested", new
                {
                    requestedBy = userId,
                    format,
                    timestamp = DateTime.UtcNow
                });

                var digest = await _complianceDigestService.GenerateComplianceDigestAsync();

                if (format.ToLower() == "text")
                {
                    var textDigest = GenerateTextDigest(digest);
                    return Ok(new { digest = textDigest, format = "text" });
                }

                return Ok(digest);
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("ComplianceDigestError", new { error = ex.Message });
                return BadRequest(new { success = false, error = ex.Message });
            }
        }

        [HttpGet("vault/{vaultName}/status")]
        public async Task<IActionResult> GetVaultStatus(string vaultName)
        {
            try
            {
                var userId = User.Identity?.Name ?? "unknown";
                
                await _auditTrail.LogAsync("VaultStatusRequested", new
                {
                    vaultName,
                    requestedBy = userId,
                    timestamp = DateTime.UtcNow
                });

                var complianceStatus = await _complianceDigestService.GetVaultComplianceStatusAsync(vaultName);
                var bankPairingStatus = await _complianceDigestService.GetBankPairingStatusAsync(vaultName);

                return Ok(new
                {
                    vaultName,
                    compliance = complianceStatus,
                    bankPairing = bankPairingStatus,
                    retrievedAt = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("VaultStatusError", new { vaultName, error = ex.Message });
                return BadRequest(new { success = false, error = ex.Message });
            }
        }

        [HttpPost("export")]
        public async Task<IActionResult> ExportComplianceDigest([FromBody] ExportRequest request)
        {
            try
            {
                var userId = User.Identity?.Name ?? "unknown";
                
                await _auditTrail.LogAsync("ComplianceDigestExportRequested", new
                {
                    requestedBy = userId,
                    format = request.Format,
                    includeDetails = request.IncludeDetails,
                    timestamp = DateTime.UtcNow
                });

                var digest = await _complianceDigestService.GenerateComplianceDigestAsync();
                
                var fileName = $"korevault_compliance_digest_{DateTime.UtcNow:yyyyMMdd_HHmmss}";
                
                switch (request.Format.ToLower())
                {
                    case "json":
                        var jsonContent = JsonSerializer.Serialize(digest, new JsonSerializerOptions 
                        { 
                            WriteIndented = true 
                        });
                        return File(System.Text.Encoding.UTF8.GetBytes(jsonContent), 
                                  "application/json", 
                                  $"{fileName}.json");

                    case "text":
                        var textContent = GenerateTextDigest(digest);
                        return File(System.Text.Encoding.UTF8.GetBytes(textContent), 
                                  "text/plain", 
                                  $"{fileName}.txt");

                    case "csv":
                        var csvContent = GenerateCsvDigest(digest);
                        return File(System.Text.Encoding.UTF8.GetBytes(csvContent), 
                                  "text/csv", 
                                  $"{fileName}.csv");

                    default:
                        return BadRequest(new { error = "Unsupported format. Use 'json', 'text', or 'csv'" });
                }
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("ComplianceDigestExportError", new { error = ex.Message });
                return BadRequest(new { success = false, error = ex.Message });
            }
        }

        [HttpGet("summary")]
        public async Task<IActionResult> GetComplianceSummary()
        {
            try
            {
                var userId = User.Identity?.Name ?? "unknown";
                
                await _auditTrail.LogAsync("ComplianceSummaryRequested", new
                {
                    requestedBy = userId,
                    timestamp = DateTime.UtcNow
                });

                var digest = await _complianceDigestService.GenerateComplianceDigestAsync();

                return Ok(new
                {
                    summary = digest.ComplianceSummary,
                    systemStatus = digest.SystemStatus,
                    masterVault = new
                    {
                        id = digest.MasterVaultId,
                        balance = digest.MasterVaultBalance
                    },
                    generatedAt = digest.GeneratedAt,
                    nextAudit = digest.NextAuditDate
                });
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("ComplianceSummaryError", new { error = ex.Message });
                return BadRequest(new { success = false, error = ex.Message });
            }
        }

        private string GenerateTextDigest(ComplianceDigestResult digest)
        {
            var text = $@"# VAULT SYNCHRONIZATION COMPLIANCE DIGEST
## Generated: {digest.GeneratedAt:yyyy-MM-dd}

### ✅ Fully Synced Vaults
| Bank            | Vault ID          | Type       | Last Recon             | KoreCert Level |
|-----------------|-------------------|------------|------------------------|----------------|";

            var syncedVaults = digest.VaultEntries.Where(v => v.ActualStatus == "SYNCED").ToArray();
            foreach (var vault in syncedVaults)
            {
                var vaultType = GetVaultType(vault.VaultName);
                var koreCertLevel = GetKoreCertLevel((double)vault.ComplianceScore);
                var vaultId = vault.KoreId ?? string.Join(", ", vault.LocalIds);
                
                text += $@"
| {vault.BankName} | {vaultId} | {vaultType} | {vault.LastUpdated:yyyy-MM-ddTHH:mm:ssZ} | {koreCertLevel} |";
            }

            var pendingVaults = digest.VaultEntries.Where(v => v.ActualStatus == "PENDING_BANK_ID" || v.ActualStatus == "BLOCKED_SIGNATURES").ToArray();
            if (pendingVaults.Length > 0)
            {
                text += $@"

### ⚠ Pending ID Assignment
```mermaid
graph TD";

                foreach (var vault in pendingVaults)
                {
                    var tempId = vault.ActualStatus == "PENDING_BANK_ID" ? 
                        $"TempID: {string.Join(", ", vault.LocalIds)}" : 
                        $"KoreID: {vault.KoreId ?? "BLOCKED"}";
                    
                    var targetNode = vault.ActualStatus == "PENDING_BANK_ID" ? "Compliance" : "TreasuryOps";
                    
                    text += $@"
    {vault.VaultName}-->|{tempId}|{targetNode}";
                }

                text += @"
```";
            }

            if (digest.ComplianceSummary.BlockedSignatures > 0)
            {
                text += $@"

### 🔴 Blocked Signature Vaults
";
                var blockedVaults = digest.VaultEntries.Where(v => v.ActualStatus == "BLOCKED_SIGNATURES").ToArray();
                foreach (var vault in blockedVaults)
                {
                    text += $@"- **{vault.VaultName}** ({vault.BankName}): {vault.StatusText}
";
                }
            }

            text += $@"

---
**System Status**: {digest.SystemStatus} | **Master Vault**: {digest.MasterVaultId} | **Next Audit**: {digest.NextAuditDate:yyyy-MM-dd}
**Generated by**: KoreNet API v{digest.SystemVersion} | **Digest ID**: {digest.DigestId}";

            return text;
        }

        private string GetVaultType(string vaultName)
        {
            return vaultName switch
            {
                "NBD" => "Standalone",
                "Sasfin" => "Multi-Member",
                "Millennium_BIM" => "Reserve",
                "Capitec" => "Operational",
                "Investec" => "Treasury",
                "BNYM" => "Custody",
                "Garland_Holdings" => "Collateral",
                _ => "Standard"
            };
        }

        private string GetKoreCertLevel(double complianceScore)
        {
            return complianceScore switch
            {
                >= 95.0 => "A1 (Verified)",
                >= 90.0 => "A2",
                >= 85.0 => "B1",
                >= 80.0 => "B2",
                >= 75.0 => "C1",
                _ => "C2 (Review)"
            };
        }

        private string GenerateCsvDigest(ComplianceDigestResult digest)
        {
            var csv = "VaultName,BankName,SwiftCode,KoreId,LocalIds,ActualStatus,ComplianceScore,Jurisdiction,LastUpdated,BankPairingId\n";
            
            foreach (var vault in digest.VaultEntries)
            {
                csv += $"{vault.VaultName}," +
                       $"{vault.BankName}," +
                       $"{vault.SwiftCode}," +
                       $"{vault.KoreId}," +
                       $"\"{string.Join("; ", vault.LocalIds)}\"," +
                       $"{vault.ActualStatus}," +
                       $"{vault.ComplianceScore:F2}," +
                       $"{vault.Jurisdiction}," +
                       $"{vault.LastUpdated:yyyy-MM-dd HH:mm:ss}," +
                       $"{vault.BankPairingId ?? ""}\n";
            }

            return csv;
        }
    }

    public class ExportRequest
    {
        public string Format { get; set; } = "json";
        public bool IncludeDetails { get; set; } = true;
    }
}
||||||| merged common ancestors
=======
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Services;
using Common.Fabric.Audit;
using System;
using System.Threading.Tasks;
using System.Text.Json;
using System.IO;
using System.Linq;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public class ComplianceDigestController : ControllerBase
    {
        private readonly IComplianceDigestService _complianceDigestService;
        private readonly IAuditTrail _auditTrail;

        public ComplianceDigestController(
            IComplianceDigestService complianceDigestService,
            IAuditTrail auditTrail)
        {
            _complianceDigestService = complianceDigestService;
            _auditTrail = auditTrail;
        }

        [HttpGet("generate")]
        public async Task<IActionResult> GenerateComplianceDigest([FromQuery] string format = "json")
        {
            try
            {
                var userId = User.Identity?.Name ?? "unknown";
                
                await _auditTrail.LogAsync("ComplianceDigestRequested", new
                {
                    requestedBy = userId,
                    format,
                    timestamp = DateTime.UtcNow
                });

                var digest = await _complianceDigestService.GenerateComplianceDigestAsync();

                if (format.ToLower() == "text")
                {
                    var textDigest = GenerateTextDigest(digest);
                    return Ok(new { digest = textDigest, format = "text" });
                }

                return Ok(digest);
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("ComplianceDigestError", new { error = ex.Message });
                return BadRequest(new { success = false, error = ex.Message });
            }
        }

        [HttpGet("vault/{vaultName}/status")]
        public async Task<IActionResult> GetVaultStatus(string vaultName)
        {
            try
            {
                var userId = User.Identity?.Name ?? "unknown";
                
                await _auditTrail.LogAsync("VaultStatusRequested", new
                {
                    vaultName,
                    requestedBy = userId,
                    timestamp = DateTime.UtcNow
                });

                var complianceStatus = await _complianceDigestService.GetVaultComplianceStatusAsync(vaultName);
                var bankPairingStatus = await _complianceDigestService.GetBankPairingStatusAsync(vaultName);

                return Ok(new
                {
                    vaultName,
                    compliance = complianceStatus,
                    bankPairing = bankPairingStatus,
                    retrievedAt = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("VaultStatusError", new { vaultName, error = ex.Message });
                return BadRequest(new { success = false, error = ex.Message });
            }
        }

        [HttpPost("export")]
        public async Task<IActionResult> ExportComplianceDigest([FromBody] ExportRequest request)
        {
            try
            {
                var userId = User.Identity?.Name ?? "unknown";
                
                await _auditTrail.LogAsync("ComplianceDigestExportRequested", new
                {
                    requestedBy = userId,
                    format = request.Format,
                    includeDetails = request.IncludeDetails,
                    timestamp = DateTime.UtcNow
                });

                var digest = await _complianceDigestService.GenerateComplianceDigestAsync();
                
                var fileName = $"korevault_compliance_digest_{DateTime.UtcNow:yyyyMMdd_HHmmss}";
                
                switch (request.Format.ToLower())
                {
                    case "json":
                        var jsonContent = JsonSerializer.Serialize(digest, new JsonSerializerOptions 
                        { 
                            WriteIndented = true 
                        });
                        return File(System.Text.Encoding.UTF8.GetBytes(jsonContent), 
                                  "application/json", 
                                  $"{fileName}.json");

                    case "text":
                        var textContent = GenerateTextDigest(digest);
                        return File(System.Text.Encoding.UTF8.GetBytes(textContent), 
                                  "text/plain", 
                                  $"{fileName}.txt");

                    case "csv":
                        var csvContent = GenerateCsvDigest(digest);
                        return File(System.Text.Encoding.UTF8.GetBytes(csvContent), 
                                  "text/csv", 
                                  $"{fileName}.csv");

                    default:
                        return BadRequest(new { error = "Unsupported format. Use 'json', 'text', or 'csv'" });
                }
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("ComplianceDigestExportError", new { error = ex.Message });
                return BadRequest(new { success = false, error = ex.Message });
            }
        }

        [HttpGet("summary")]
        public async Task<IActionResult> GetComplianceSummary()
        {
            try
            {
                var userId = User.Identity?.Name ?? "unknown";
                
                await _auditTrail.LogAsync("ComplianceSummaryRequested", new
                {
                    requestedBy = userId,
                    timestamp = DateTime.UtcNow
                });

                var digest = await _complianceDigestService.GenerateComplianceDigestAsync();

                return Ok(new
                {
                    summary = digest.ComplianceSummary,
                    systemStatus = digest.SystemStatus,
                    masterVault = new
                    {
                        id = digest.MasterVaultId,
                        balance = digest.MasterVaultBalance
                    },
                    generatedAt = digest.GeneratedAt,
                    nextAudit = digest.NextAuditDate
                });
            }
            catch (Exception ex)
            {
                await _auditTrail.LogAsync("ComplianceSummaryError", new { error = ex.Message });
                return BadRequest(new { success = false, error = ex.Message });
            }
        }

        private string GenerateTextDigest(ComplianceDigestResult digest)
        {
            var text = $@"# VAULT SYNCHRONIZATION COMPLIANCE DIGEST
## Generated: {digest.GeneratedAt:yyyy-MM-dd}

### ✅ Fully Synced Vaults
| Bank            | Vault ID          | Type       | Last Recon             | KoreCert Level |
|-----------------|-------------------|------------|------------------------|----------------|";

            var syncedVaults = digest.VaultEntries.Where(v => v.ActualStatus == "SYNCED").ToArray();
            foreach (var vault in syncedVaults)
            {
                var vaultType = GetVaultType(vault.VaultName);
                var koreCertLevel = GetKoreCertLevel(Convert.ToDouble(vault.ComplianceScore));
                var vaultId = vault.KoreId ?? string.Join(", ", vault.LocalIds);
                
                text += $@"
| {vault.BankName} | {vaultId} | {vaultType} | {vault.LastUpdated:yyyy-MM-ddTHH:mm:ssZ} | {koreCertLevel} |";
            }

            var pendingVaults = digest.VaultEntries.Where(v => v.ActualStatus == "PENDING_BANK_ID" || v.ActualStatus == "BLOCKED_SIGNATURES").ToArray();
            if (pendingVaults.Length > 0)
            {
                text += $@"

### ⚠ Pending ID Assignment
```mermaid
graph TD";

                foreach (var vault in pendingVaults)
                {
                    var tempId = vault.ActualStatus == "PENDING_BANK_ID" ? 
                        $"TempID: {string.Join(", ", vault.LocalIds)}" : 
                        $"KoreID: {vault.KoreId ?? "BLOCKED"}";
                    
                    var targetNode = vault.ActualStatus == "PENDING_BANK_ID" ? "Compliance" : "TreasuryOps";
                    
                    text += $@"
    {vault.VaultName}-->|{tempId}|{targetNode}";
                }

                text += @"
```";
            }

            if (digest.ComplianceSummary.BlockedSignatures > 0)
            {
                text += $@"

### 🔴 Blocked Signature Vaults
";
                var blockedVaults = digest.VaultEntries.Where(v => v.ActualStatus == "BLOCKED_SIGNATURES").ToArray();
                foreach (var vault in blockedVaults)
                {
                    text += $@"- **{vault.VaultName}** ({vault.BankName}): {vault.StatusText}
";
                }
            }

            text += $@"

---
**System Status**: {digest.SystemStatus} | **Master Vault**: {digest.MasterVaultId} | **Next Audit**: {digest.NextAuditDate:yyyy-MM-dd}
**Generated by**: KoreNet API v{digest.SystemVersion} | **Digest ID**: {digest.DigestId}";

            return text;
        }

        private string GetVaultType(string vaultName)
        {
            return vaultName switch
            {
                "NBD" => "Standalone",
                "Sasfin" => "Multi-Member",
                "Millennium_BIM" => "Reserve",
                "Capitec" => "Operational",
                "Investec" => "Treasury",
                "BNYM" => "Custody",
                "Garland_Holdings" => "Collateral",
                _ => "Standard"
            };
        }

        private string GetKoreCertLevel(double complianceScore)
        {
            return complianceScore switch
            {
                >= 95.0 => "A1 (Verified)",
                >= 90.0 => "A2",
                >= 85.0 => "B1",
                >= 80.0 => "B2",
                >= 75.0 => "C1",
                _ => "C2 (Review)"
            };
        }

        private string GenerateCsvDigest(ComplianceDigestResult digest)
        {
            var csv = "VaultName,BankName,SwiftCode,KoreId,LocalIds,ActualStatus,ComplianceScore,Jurisdiction,LastUpdated,BankPairingId\n";
            
            foreach (var vault in digest.VaultEntries)
            {
                csv += $"{vault.VaultName}," +
                       $"{vault.BankName}," +
                       $"{vault.SwiftCode}," +
                       $"{vault.KoreId}," +
                       $"\"{string.Join("; ", vault.LocalIds)}\"," +
                       $"{vault.ActualStatus}," +
                       $"{vault.ComplianceScore:F2}," +
                       $"{vault.Jurisdiction}," +
                       $"{vault.LastUpdated:yyyy-MM-dd HH:mm:ss}," +
                       $"{vault.BankPairingId ?? ""}\n";
            }

            return csv;
        }
    }

    public class ExportRequest
    {
        public string Format { get; set; } = "json";
        public bool IncludeDetails { get; set; } = true;
    }
}
>>>>>>> origin/main
