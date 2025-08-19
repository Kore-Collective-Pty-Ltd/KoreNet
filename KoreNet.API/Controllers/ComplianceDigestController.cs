using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Services;
using Common.Fabric.Audit;
using System;
using System.Threading.Tasks;
using System.Text.Json;
using System.IO;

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
            var text = $@"=== KoreVault: Consolidated Compliance Digest ===
Generated: {digest.GeneratedAt:yyyy-MM-dd HH:mm:ss} UTC
Digest ID: {digest.DigestId}
System Version: {digest.SystemVersion}
System Status: {digest.SystemStatus}
Master Vault: {digest.MasterVaultId} ({digest.MasterVaultBalance})

=== Vault Status Summary ===
Total Vaults: {digest.ComplianceSummary.TotalVaults}
✅ Synced: {digest.ComplianceSummary.SyncedVaults}
🟡 Pending Bank ID: {digest.ComplianceSummary.PendingBankId}
🔴 Blocked Signatures: {digest.ComplianceSummary.BlockedSignatures}
Average Compliance Score: {digest.ComplianceSummary.AverageComplianceScore:F2}

=== Individual Vault Status ===
";

            foreach (var vault in digest.VaultEntries)
            {
                text += $@"
Vault: {vault.VaultName}
Bank: {vault.BankName} ({vault.SwiftCode})
KoreID: {vault.KoreId}
Local ID(s): {string.Join(", ", vault.LocalIds)}
Status: {vault.StatusText}
Compliance Score: {vault.ComplianceScore:F2}
Jurisdiction: {vault.Jurisdiction}
Last Updated: {vault.LastUpdated:yyyy-MM-dd HH:mm:ss} UTC
Bank Pairing ID: {vault.BankPairingId ?? "N/A"}
";
            }

            if (digest.ComplianceSummary.NextActions.Length > 0)
            {
                text += "\n=== Recommended Actions ===\n";
                foreach (var action in digest.ComplianceSummary.NextActions)
                {
                    text += $"• {action}\n";
                }
            }

            if (digest.ComplianceSummary.HighRiskVaults.Length > 0)
            {
                text += $"\n=== High Risk Vaults ===\n";
                text += $"Vaults requiring attention: {string.Join(", ", digest.ComplianceSummary.HighRiskVaults)}\n";
            }

            text += $"\nNext Audit Date: {digest.NextAuditDate:yyyy-MM-dd}\n";
            text += $"📄 Compliance digest generated by KoreNet API v{digest.SystemVersion}\n";

            return text;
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
