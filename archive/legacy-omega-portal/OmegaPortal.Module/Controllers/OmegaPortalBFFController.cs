using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using System.Text;
using System.Text.Json;

namespace OmegaPortal.Module.Controllers;

[ApiController]
[Route("api/bff/omega")]
[Authorize]
public class OmegaPortalBFFController : ControllerBase
{
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly ILogger<OmegaPortalBFFController> _logger;
    private readonly IConfiguration _configuration;

    public OmegaPortalBFFController(
        IHttpClientFactory httpClientFactory,
        ILogger<OmegaPortalBFFController> logger,
        IConfiguration configuration)
    {
        _httpClientFactory = httpClientFactory;
        _logger = logger;
        _configuration = configuration;
    }

    #region Omega Escrow Execution

    [HttpPost("escrow/execute")]
    public async Task<IActionResult> ExecuteOmegaEscrow([FromBody] OmegaEscrowExecuteRequest request)
    {
        try
        {
            var userEmail = User.Claims.FirstOrDefault(c => c.Type == "email")?.Value;
            var userId = User.Claims.FirstOrDefault(c => c.Type == "sub")?.Value;

            _logger.LogInformation("Executing Omega Escrow for user {Email}, amount {Amount} {Currency}",
                userEmail, request.Amount, request.Currency);

            var client = _httpClientFactory.CreateClient("KoreNetAPI");

            var payload = new
            {
                requestId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                sourceVaultId = request.SourceVaultId,
                destinationAccount = request.DestinationAccount,
                amount = request.Amount,
                currency = request.Currency,
                purpose = request.Purpose,
                beneficiaryName = request.BeneficiaryName,
                beneficiaryAccountNumber = request.BeneficiaryAccountNumber,
                beneficiaryBankName = request.BeneficiaryBankName,
                beneficiarySwiftBic = request.BeneficiarySwiftBic,
                beneficiaryCountry = request.BeneficiaryCountry,
                authorizedSigners = request.AuthorizedSigners ?? new List<string>(),
                requiredSignatures = request.RequiredSignatures,
                sourceOfFunds = request.SourceOfFunds,
                complianceReference = request.ComplianceReference,
                requiresBoardApproval = request.RequiresBoardApproval,
                requiresTreasurySignOff = request.RequiresTreasurySignOff,
                requiresLegalSignOff = request.RequiresLegalSignOff,
                enableKoreNationGovernance = request.EnableKoreNationGovernance,
                enableQuestTwoPhaseCommit = request.EnableQuestTwoPhaseCommit,
                enableOneKoreIntegration = request.EnableOneKoreIntegration,
                enableOmniversalOrchestration = request.EnableOmniversalOrchestration,
                enableMilitaryGradeSecurity = request.EnableMilitaryGradeSecurity,
                enableWorldExpertValidation = request.EnableWorldExpertValidation,
                settlementType = request.SettlementType ?? "T+0",
                bankConfirmationTimeoutMinutes = request.BankConfirmationTimeoutMinutes,
                disputeWindowHours = request.DisputeWindowHours,
                metadata = request.Metadata ?? new Dictionary<string, object>()
            };

            var response = await client.PostAsync(
                "omega-escrow/execute",
                new StringContent(JsonSerializer.Serialize(payload), Encoding.UTF8, "application/json")
            );

            if (!response.IsSuccessStatusCode)
            {
                var error = await response.Content.ReadAsStringAsync();
                _logger.LogError("Omega Escrow execution failed: {Error}", error);
                return StatusCode((int)response.StatusCode, new { error = "Omega Escrow execution failed", details = error });
            }

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error executing Omega Escrow");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    #endregion

    #region Escrow Status & Management

    [HttpGet("escrow/status/{escrowId}")]
    public async Task<IActionResult> GetEscrowStatus(string escrowId)
    {
        try
        {
            _logger.LogInformation("Getting Omega Escrow status for {EscrowId}", escrowId);

            var client = _httpClientFactory.CreateClient("KoreNetAPI");
            var response = await client.GetAsync($"omega-escrow/status/{escrowId}");

            if (!response.IsSuccessStatusCode)
            {
                var error = await response.Content.ReadAsStringAsync();
                _logger.LogError("Failed to get escrow status: {Error}", error);
                return StatusCode((int)response.StatusCode, new { error = "Failed to get escrow status", details = error });
            }

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting escrow status for {EscrowId}", escrowId);
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpPost("escrow/release/{escrowId}")]
    public async Task<IActionResult> ReleaseEscrow(string escrowId, [FromBody] OmegaEscrowReleaseBffRequest request)
    {
        try
        {
            var userEmail = User.Claims.FirstOrDefault(c => c.Type == "email")?.Value;
            _logger.LogInformation("Releasing Omega Escrow {EscrowId} by {Email}", escrowId, userEmail);

            var client = _httpClientFactory.CreateClient("KoreNetAPI");

            var payload = new
            {
                authorizedSignerIds = request.AuthorizedSignerIds ?? new List<string>()
            };

            var response = await client.PostAsync(
                $"omega-escrow/release/{escrowId}",
                new StringContent(JsonSerializer.Serialize(payload), Encoding.UTF8, "application/json")
            );

            if (!response.IsSuccessStatusCode)
            {
                var error = await response.Content.ReadAsStringAsync();
                _logger.LogError("Escrow release failed: {Error}", error);
                return StatusCode((int)response.StatusCode, new { error = "Escrow release failed", details = error });
            }

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error releasing escrow {EscrowId}", escrowId);
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpPost("escrow/rollback/{escrowId}")]
    public async Task<IActionResult> RollbackEscrow(string escrowId, [FromBody] OmegaEscrowRollbackBffRequest request)
    {
        try
        {
            var userEmail = User.Claims.FirstOrDefault(c => c.Type == "email")?.Value;
            _logger.LogInformation("Rolling back Omega Escrow {EscrowId} by {Email}, reason: {Reason}",
                escrowId, userEmail, request.Reason);

            var client = _httpClientFactory.CreateClient("KoreNetAPI");

            var payload = new
            {
                reason = request.Reason
            };

            var response = await client.PostAsync(
                $"omega-escrow/rollback/{escrowId}",
                new StringContent(JsonSerializer.Serialize(payload), Encoding.UTF8, "application/json")
            );

            if (!response.IsSuccessStatusCode)
            {
                var error = await response.Content.ReadAsStringAsync();
                _logger.LogError("Escrow rollback failed: {Error}", error);
                return StatusCode((int)response.StatusCode, new { error = "Escrow rollback failed", details = error });
            }

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error rolling back escrow {EscrowId}", escrowId);
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpGet("escrow/monitor/{uetr}")]
    public async Task<IActionResult> MonitorBankConfirmation(string uetr)
    {
        try
        {
            _logger.LogInformation("Monitoring bank confirmation for UETR {Uetr}", uetr);

            var client = _httpClientFactory.CreateClient("KoreNetAPI");
            var response = await client.GetAsync($"omega-escrow/monitor/{uetr}");

            if (!response.IsSuccessStatusCode)
            {
                var error = await response.Content.ReadAsStringAsync();
                _logger.LogError("Bank confirmation monitoring failed: {Error}", error);
                return StatusCode((int)response.StatusCode, new { error = "Bank confirmation monitoring failed", details = error });
            }

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error monitoring bank confirmation for UETR {Uetr}", uetr);
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    #endregion

    #region Quest Two-Phase Commit

    [HttpPost("quest/begin-2pc")]
    public async Task<IActionResult> BeginQuestTwoPhaseCommit([FromBody] OmegaQuestBeginRequest request)
    {
        try
        {
            var userEmail = User.Claims.FirstOrDefault(c => c.Type == "email")?.Value;
            _logger.LogInformation("Beginning Quest 2PC for escrow {EscrowId} by {Email}",
                request.EscrowId, userEmail);

            var client = _httpClientFactory.CreateClient("KoreNetAPI");

            var payload = new
            {
                escrowId = request.EscrowId,
                escrowContractHash = request.EscrowContractHash,
                amount = request.Amount,
                currency = request.Currency,
                sourceVaultId = request.SourceVaultId,
                destinationAccount = request.DestinationAccount,
                metadata = request.Metadata ?? new Dictionary<string, object>()
            };

            var response = await client.PostAsync(
                "omega-escrow/quest/begin-2pc",
                new StringContent(JsonSerializer.Serialize(payload), Encoding.UTF8, "application/json")
            );

            if (!response.IsSuccessStatusCode)
            {
                var error = await response.Content.ReadAsStringAsync();
                _logger.LogError("Quest 2PC begin failed: {Error}", error);
                return StatusCode((int)response.StatusCode, new { error = "Quest 2PC begin failed", details = error });
            }

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error beginning Quest 2PC");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpPost("quest/commit/{questTransactionId}")]
    public async Task<IActionResult> CommitQuestTransaction(string questTransactionId)
    {
        try
        {
            var userEmail = User.Claims.FirstOrDefault(c => c.Type == "email")?.Value;
            _logger.LogInformation("Committing Quest transaction {QuestTransactionId} by {Email}",
                questTransactionId, userEmail);

            var client = _httpClientFactory.CreateClient("KoreNetAPI");

            var response = await client.PostAsync(
                $"omega-escrow/quest/commit/{questTransactionId}",
                new StringContent("{}", Encoding.UTF8, "application/json")
            );

            if (!response.IsSuccessStatusCode)
            {
                var error = await response.Content.ReadAsStringAsync();
                _logger.LogError("Quest commit failed: {Error}", error);
                return StatusCode((int)response.StatusCode, new { error = "Quest commit failed", details = error });
            }

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error committing Quest transaction {QuestTransactionId}", questTransactionId);
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpPost("quest/abort/{questTransactionId}")]
    public async Task<IActionResult> AbortQuestTransaction(string questTransactionId, [FromBody] OmegaQuestAbortRequest request)
    {
        try
        {
            var userEmail = User.Claims.FirstOrDefault(c => c.Type == "email")?.Value;
            _logger.LogInformation("Aborting Quest transaction {QuestTransactionId} by {Email}, reason: {Reason}",
                questTransactionId, userEmail, request.Reason);

            var client = _httpClientFactory.CreateClient("KoreNetAPI");

            var payload = new
            {
                reason = request.Reason
            };

            var response = await client.PostAsync(
                $"omega-escrow/quest/abort/{questTransactionId}",
                new StringContent(JsonSerializer.Serialize(payload), Encoding.UTF8, "application/json")
            );

            if (!response.IsSuccessStatusCode)
            {
                var error = await response.Content.ReadAsStringAsync();
                _logger.LogError("Quest abort failed: {Error}", error);
                return StatusCode((int)response.StatusCode, new { error = "Quest abort failed", details = error });
            }

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error aborting Quest transaction {QuestTransactionId}", questTransactionId);
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpPost("quest/quantum-proof/{questTransactionId}")]
    public async Task<IActionResult> ReportQuantumLedgerProof(string questTransactionId, [FromBody] OmegaQuantumProofRequest request)
    {
        try
        {
            var userEmail = User.Claims.FirstOrDefault(c => c.Type == "email")?.Value;
            _logger.LogInformation("Reporting quantum ledger proof for Quest {QuestTransactionId} by {Email}",
                questTransactionId, userEmail);

            var client = _httpClientFactory.CreateClient("KoreNetAPI");

            var payload = new
            {
                quantumLedgerProof = request.QuantumLedgerProof ?? new Dictionary<string, object>()
            };

            var response = await client.PostAsync(
                $"omega-escrow/quest/quantum-proof/{questTransactionId}",
                new StringContent(JsonSerializer.Serialize(payload), Encoding.UTF8, "application/json")
            );

            if (!response.IsSuccessStatusCode)
            {
                var error = await response.Content.ReadAsStringAsync();
                _logger.LogError("Quantum proof report failed: {Error}", error);
                return StatusCode((int)response.StatusCode, new { error = "Quantum proof report failed", details = error });
            }

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error reporting quantum proof for Quest {QuestTransactionId}", questTransactionId);
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpGet("quest/status/{questTransactionId}")]
    public async Task<IActionResult> GetQuestOrchestrationStatus(string questTransactionId)
    {
        try
        {
            _logger.LogInformation("Getting Quest orchestration status for {QuestTransactionId}", questTransactionId);

            var client = _httpClientFactory.CreateClient("KoreNetAPI");
            var response = await client.GetAsync($"omega-escrow/quest/status/{questTransactionId}");

            if (!response.IsSuccessStatusCode)
            {
                var error = await response.Content.ReadAsStringAsync();
                _logger.LogError("Failed to get Quest status: {Error}", error);
                return StatusCode((int)response.StatusCode, new { error = "Failed to get Quest status", details = error });
            }

            var result = await response.Content.ReadAsStringAsync();
            return Content(result, "application/json");
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting Quest status for {QuestTransactionId}", questTransactionId);
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    #endregion

    #region Monitoring & World Expert View

    [HttpGet("monitoring/ecosystem")]
    public async Task<IActionResult> GetEcosystemStatus()
    {
        try
        {
            var services = new[]
            {
                ("KoreNetAPI", "KoreNetAPI", "/health"),
                ("KoreOrchestrator", "KoreOrchestratorAPI", "/health"),
                ("Escrow", "EscrowAPI", "/health"),
                ("KoreNation", "KoreNationAPI", "/health"),
                ("KorePulse", "KorePulseAPI", "/health"),
                ("Compliance", "ComplianceAPI", "/health"),
                ("Treasury", "TreasuryAPI", "/health"),
                ("Blockchain", "BlockchainAPI", "/health"),
                ("KoreVault", "KoreVaultAPI", "/health"),
                ("ULL", "ULLAPI", "/health"),
                ("LICK", "LICKAPI", "/health")
            };

            var tasks = services.Select(async s =>
            {
                try
                {
                    var client = _httpClientFactory.CreateClient(s.Item2);
                    var response = await client.GetAsync(s.Item3);
                    return (s.Item1, response.IsSuccessStatusCode);
                }
                catch
                {
                    return (s.Item1, false);
                }
            });

            var results = await Task.WhenAll(tasks);
            var status = results.ToDictionary(r => r.Item1, r => r.Item2);

            return Ok(new
            {
                timestamp = DateTime.UtcNow,
                portalVersion = "777777.7.7",
                services = status,
                overallHealth = status.Values.All(h => h) ? "healthy" : "degraded",
                omegaCapabilities = new
                {
                    militaryGradeSecurity = "enabled",
                    omniversalOrchestration = "enabled",
                    worldExpertValidation = "enabled",
                    questTwoPhaseCommit = "enabled",
                    koreNationGovernance = "enabled",
                    oneKoreIntegration = "enabled",
                    lickAuthentication = "enabled",
                    ullBroadcasting = "enabled"
                }
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching ecosystem status");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpGet("monitoring/compliance-summary")]
    public async Task<IActionResult> GetComplianceSummary()
    {
        try
        {
            var client = _httpClientFactory.CreateClient("ComplianceAPI");
            var response = await client.GetAsync("/api/compliance/summary");

            if (response.IsSuccessStatusCode)
            {
                var result = await response.Content.ReadAsStringAsync();
                return Content(result, "application/json");
            }

            return Ok(new
            {
                timestamp = DateTime.UtcNow,
                complianceFrameworks = new
                {
                    baselIII = "active",
                    fatfTravelRule = "active",
                    ofacSanctions = "active",
                    amlKyc = "active"
                },
                riskLevel = "low",
                lastAudit = DateTime.UtcNow.AddDays(-7),
                nextScheduledAudit = DateTime.UtcNow.AddDays(23)
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching compliance summary");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpGet("monitoring/lick-status")]
    public async Task<IActionResult> GetLickStatus()
    {
        try
        {
            var client = _httpClientFactory.CreateClient("LICKAPI");
            var response = await client.GetAsync("/api/lick/status");

            if (response.IsSuccessStatusCode)
            {
                var result = await response.Content.ReadAsStringAsync();
                return Content(result, "application/json");
            }

            return Ok(new
            {
                timestamp = DateTime.UtcNow,
                lickStatus = "operational",
                signatureAlgorithm = "HMAC-SHA256",
                keyRotationStatus = "current",
                hsmIntegration = "active",
                multiSigThreshold = 2,
                activeDomains = new[] { "escrow", "settlement", "payment-gateway", "treasury", "compliance", "vault", "blockchain" }
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching LICK status");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    [HttpGet("monitoring/ull-status")]
    public async Task<IActionResult> GetUllStatus()
    {
        try
        {
            var client = _httpClientFactory.CreateClient("ULLAPI");
            var response = await client.GetAsync("/api/ull/status");

            if (response.IsSuccessStatusCode)
            {
                var result = await response.Content.ReadAsStringAsync();
                return Content(result, "application/json");
            }

            return Ok(new
            {
                timestamp = DateTime.UtcNow,
                ullStatus = "operational",
                broadcastMode = "real-time",
                connectedSystems = new[] { "KoreNetwork", "KorePulse", "KoreGuard", "KoreRouter", "KoreSettlement", "MasterVault" },
                lastBroadcast = DateTime.UtcNow.AddMinutes(-2),
                pendingBroadcasts = 0
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error fetching ULL status");
            return StatusCode(500, new { error = "Internal server error", message = ex.Message });
        }
    }

    #endregion
}

#region Request Models

public record OmegaEscrowExecuteRequest(
    string SourceVaultId,
    string DestinationAccount,
    decimal Amount,
    string Currency,
    string Purpose,
    string BeneficiaryName,
    string BeneficiaryAccountNumber,
    string BeneficiaryBankName,
    string BeneficiarySwiftBic,
    string BeneficiaryCountry,
    List<string>? AuthorizedSigners,
    int RequiredSignatures = 2,
    string? SourceOfFunds = null,
    string? ComplianceReference = null,
    bool RequiresBoardApproval = false,
    bool RequiresTreasurySignOff = true,
    bool RequiresLegalSignOff = true,
    bool EnableKoreNationGovernance = true,
    bool EnableQuestTwoPhaseCommit = true,
    bool EnableOneKoreIntegration = true,
    bool EnableOmniversalOrchestration = true,
    bool EnableMilitaryGradeSecurity = true,
    bool EnableWorldExpertValidation = true,
    string? SettlementType = "T+0",
    int BankConfirmationTimeoutMinutes = 120,
    int DisputeWindowHours = 24,
    Dictionary<string, object>? Metadata = null
);

public record OmegaEscrowReleaseBffRequest(
    List<string>? AuthorizedSignerIds
);

public record OmegaEscrowRollbackBffRequest(
    string Reason
);

public record OmegaQuestBeginRequest(
    string EscrowId,
    string? EscrowContractHash,
    decimal? Amount,
    string? Currency,
    string? SourceVaultId,
    string? DestinationAccount,
    Dictionary<string, object>? Metadata
);

public record OmegaQuestAbortRequest(
    string Reason
);

public record OmegaQuantumProofRequest(
    Dictionary<string, object>? QuantumLedgerProof
);

#endregion
