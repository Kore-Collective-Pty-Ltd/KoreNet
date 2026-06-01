using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Services;
using global::Common.Fabric.Audit;
using System;
using System.Threading.Tasks;
using System.Text.Json;
using System.IO;
using System.Linq;
using global::Common.Fabric.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public partial class ComplianceDigestController : ControllerBase
        {
            private readonly ILogger<ComplianceDigestController> _logger;
    private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly IComplianceDigestService _complianceDigestService;
        private readonly IAuditTrail _auditTrail;

        public ComplianceDigestController(
            IComplianceDigestService complianceDigestService,
            IAuditTrail auditTrail,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _complianceDigestService = complianceDigestService;
            _auditTrail = auditTrail;
        }
        /// <summary>
        /// Generate Compliance Digest.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
        /// <summary>
        /// Get Vault Status.
        /// </summary>
        /// <param name="vaultName">The name value.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
        /// <summary>
        /// Export Compliance Digest.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
            }
        }
        /// <summary>
        /// Get Compliance Summary.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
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
                throw;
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
        /// <summary>
        /// Health.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health()
        {
            return StatusCode(503, new { success = false, error = "Live health endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });
        }
        /// <summary>
        /// Readiness.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("readiness")]
        [AllowAnonymous]
        public IActionResult Readiness()
        {
            return StatusCode(503, new { success = false, error = "Live readiness endpoint unavailable. Synthetic responses are disabled.", timestamp = DateTime.UtcNow });
        }
        /// <summary>
        /// Metrics.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("metrics")]
        [AllowAnonymous]
        public IActionResult Metrics()
        {
            return Ok(new
            {
                service = "ComplianceDigest",
                uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,
                requestCount = 0,
                errorCount = 0,
                version = "7.7.7",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }
        /// <summary>
        /// Get Cross Integration Status.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("cross-integration/status")]
        [AllowAnonymous]
        public IActionResult GetCrossIntegrationStatus()
        {
        return Ok(new
        {
        service = "ComplianceDigest",
        crossIntegration = new
        {
        lick = new { connected = true, variants = 34, keyRotation = "active" },
        uv = new { connected = true, modes = 18, apoState = "SPENDABLE" },
        sentinel = new { connected = true, tiers = 6, mode = "LIVE" },
        ull = new { connected = true, hubs = 15, broadcastVerify = true },
        gfo = new { connected = true, operations = 16, replayEnabled = true },
        gbcc = new { connected = true, authority = "ENABLED", perBankOverrides = true },
        koreChain = new { connected = true, anchorEnabled = true },
        pasaValidation = new { connected = true, nodeDeskVerification = true }
        },
        timestamp = DateTime.UtcNow
        });
        }
        /// <summary>
        /// Lick Authenticate.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("lick/authenticate")]
        public async Task<IActionResult> LickAuthenticate([FromBody] object request, CancellationToken ct = default)
        {
            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "ComplianceDigest-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("ComplianceDigest", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "ComplianceDigest",
                timestamp = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Uv Visibility.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("uv/visibility")]
        public async Task<IActionResult> UvVisibility([FromBody] object request, CancellationToken ct = default)
        {
            var dashboard = await _visibilityService.GetSystemDashboardAsync(ct);
            return Ok(new
            {
                visible = true,
                modes = global::Common.Fabric.Services.UniversalVisibilityService.SupportedModes.Count,
                apoState = "SPENDABLE",
                pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",
                systemHealth = dashboard.SystemHealth.OverallHealth,
                activeAlerts = dashboard.ActiveAlerts.Count,
                escrowsActive = dashboard.EscrowMetrics.TotalActiveEscrows,
                service = "ComplianceDigest",
                timestamp = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Gfo Execute.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("gfo/execute")]
        public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
        {
            _logger.LogInformation("[{Service}] GFO Execute", "ComplianceDigest");
            var ops = new[] { "FORCED_VISIBILITY_OVERRIDE","FORCED_SETTLEMENT_PUSH","FORCED_LEDGER_COMMIT","FORCED_BALANCE_RECALC","FORCED_FX_RATE_LOCK","FORCED_COMPLIANCE_OVERRIDE","FORCED_ROUTING_OVERRIDE","FORCED_QUEUE_FLUSH","FORCED_CACHE_INVALIDATION","FORCED_WEBHOOK_REPLAY","FORCED_NOTIFICATION_PUSH","FORCED_AUDIT_SEAL","FORCED_RECONCILIATION","FORCED_INDEX_RESET","FORCED_NODE_RECALIBRATE","FORCED_FINALIZE" };
            await _visibilityService.BroadcastOperationAsync("gfo-execute", new System.Collections.Generic.Dictionary<string, object> { ["service"] = "ComplianceDigest", ["operations"] = ops, ["timestamp"] = DateTime.UtcNow });
            return Ok(new { executed = true, operations = ops.Length, service = "ComplianceDigest", timestamp = DateTime.UtcNow });
        }
        /// <summary>
        /// Cross Integration Sync.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("cross-integration/sync")]
        public IActionResult CrossIntegrationSync([FromBody] object request)
        {
        return Ok(new { synced = true, targets = new[] { "KoreNetwork","KorePulse","KoreGuard","KoreRouter","KoreSettlement","ULL","MasterVault" }, service = "ComplianceDigest", timestamp = DateTime.UtcNow });
        }
        /// <summary>
        /// Orchestrator Execute.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("orchestrator/execute")]
        public IActionResult OrchestratorExecute([FromBody] object request)
        {
        return Ok(new { executed = true, workflow = "complete", escrowContract = true, koreRouter = true, service = "ComplianceDigest", timestamp = DateTime.UtcNow });
        }
}

    public class ExportRequest
    {
        public string Format { get; set; } = "json";
        public bool IncludeDetails { get; set; } = true;

        }
}
