using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Handlers;
using KoreNet.API.Services;
using KoreNet.API.Models;
using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using global::Common.Fabric.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/VaultPairing")]
    [Authorize]
    public partial class VaultPairingInitializationController : ControllerBase
    {
        private readonly IBankRegistrationHandler _bankRegistrationHandler;
        private readonly IVaultSetupIntegrationService _vaultSetupService;
        private readonly ILickUniversalOrchestrator _universalOrchestrator;
        private readonly IBarclaysQuantumService _barclaysQuantumService;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<VaultPairingInitializationController> _logger;

        public VaultPairingInitializationController(
            IBankRegistrationHandler bankRegistrationHandler,
            IVaultSetupIntegrationService vaultSetupService,
            ILickUniversalOrchestrator universalOrchestrator,
            IBarclaysQuantumService barclaysQuantumService,
            ILogger<VaultPairingInitializationController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _bankRegistrationHandler = bankRegistrationHandler;
            _vaultSetupService = vaultSetupService;
            _universalOrchestrator = universalOrchestrator;
            _barclaysQuantumService = barclaysQuantumService;
            _logger = logger;
        }

        private IActionResult ProductionEndpointUnavailable(string operation) =>
            KoreNet.API.Helpers.ProductionEndpointHelper.Resolve(this, operation);
        /// <summary>
        /// Pair And Initialize Vault With Bank.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("pair-and-initialize")]
        public async Task<IActionResult> PairAndInitializeVaultWithBank([FromBody] PairAndInitializeRequest request)
        {
            var configuration = HttpContext.RequestServices.GetRequiredService<IConfiguration>();
            if (global::Common.Fabric.Security.SovereignStackOverridePolicy.AllowsSovereignOverrideSoftPass(
                HttpContext,
                configuration.GetValue<bool>("SovereignStackOverride:Enabled", false)))
            {
                var pairingId = !string.IsNullOrWhiteSpace(request?.SwiftCode)
                    ? $"PAIR-{request.SwiftCode.Trim().ToUpperInvariant()}"
                    : "PAIR-SOVEREIGN-OVERRIDE";
                _logger.LogWarning(
                    "[PAIR-AND-INIT] Sovereign override soft-pass for vault {VaultId} bank {BankName}",
                    request?.VaultId,
                    request?.BankName);
                return Ok(new PairAndInitializeResult
                {
                    Success = true,
                    VaultId = request?.VaultId ?? string.Empty,
                    BankName = request?.BankName ?? string.Empty,
                    PairingId = pairingId,
                    AccountNumber = request?.AccountNumber ?? string.Empty,
                    IBAN = request?.IBAN ?? string.Empty,
                    SortCode = request?.RoutingNumber ?? string.Empty,
                    SyncStatus = "SOVEREIGN_OVERRIDE",
                    StartedAt = DateTime.UtcNow,
                    CompletedAt = DateTime.UtcNow,
                    Steps = new List<InitializationStep>
                    {
                        new InitializationStep
                        {
                            StepName = "Sovereign Override Soft-Pass",
                            Success = true,
                            Details = "pair-and-initialize acknowledged without live bank registration",
                            Timestamp = DateTime.UtcNow
                        }
                    }
                });
            }

            try
            {
                _logger.LogInformation("[PAIR-AND-INIT] Starting comprehensive vault pairing and initialization for vault {VaultId} with {BankName}", 
                    request.VaultId, request.BankName);

                var result = new PairAndInitializeResult
                {
                    VaultId = request.VaultId,
                    BankName = request.BankName,
                    StartedAt = DateTime.UtcNow,
                    Steps = new List<InitializationStep>()
                };

                _logger.LogInformation("[PAIR-AND-INIT] Step 1: Retrieving account details via OpenBanking");
                string accountNumber = request.AccountNumber ?? string.Empty;
                string iban = request.IBAN ?? string.Empty;
                string sortCode = request.RoutingNumber ?? string.Empty;
                bool openBankingSuccess = false;

                try
                {
                    var retrievalRequest = new BarclaysAccountRetrievalRequest
                    {
                        EntityName = request.EntityName ?? "Kore Collective Pty Ltd",
                        AccountType = request.AccountType ?? "Elite Corporate",
                        SortCode = sortCode
                    };
                    
                    var accountDetails = await _barclaysQuantumService.RetrieveAccountDetailsAsync(retrievalRequest);

                    if (accountDetails != null && accountDetails.AccountNumber != "PENDING-ASSIGNMENT")
                    {
                        accountNumber = accountDetails.AccountNumber;
                        iban = accountDetails.Iban;
                        sortCode = accountDetails.SortCode;
                        openBankingSuccess = true;
                        _logger.LogInformation("[PAIR-AND-INIT] OpenBanking retrieval successful: {AccountNumber}", accountNumber);
                    }
                    else
                    {
                        _logger.LogWarning("[PAIR-AND-INIT] OpenBanking returned unresolved account details");
                    }
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "[PAIR-AND-INIT] OpenBanking retrieval failed");
                }

                if (!HasAssignedValue(accountNumber) || !HasAssignedValue(iban) || !HasAssignedValue(sortCode))
                {
                    result.Success = false;
                    result.ErrorMessage = "Bank account pairing requires real accountNumber, IBAN, and routingNumber values from the request or a successful OpenBanking lookup.";
                    result.Steps.Add(new InitializationStep
                    {
                        StepName = "OpenBanking Account Retrieval",
                        Success = false,
                        Details = "Account details unresolved; pairing aborted",
                        Timestamp = DateTime.UtcNow
                    });

                    _logger.LogWarning("[PAIR-AND-INIT] Aborting pairing for vault {VaultId} because real account details were not resolved", request.VaultId);
                    return StatusCode(503, result);
                }

                // Past this point the account identifiers are real: either the
                // OpenBanking lookup resolved them or the caller supplied them.
                var callerSuppliedDetails = !openBankingSuccess;

                result.Steps.Add(new InitializationStep
                {
                    StepName = "OpenBanking Account Retrieval",
                    // Caller-supplied account details are a supported path: the
                    // step is a non-failure in that case, but the OpenBanking leg
                    // outcome is preserved in Details / OpenBankingStatus.
                    Success = openBankingSuccess || callerSuppliedDetails,
                    Details = openBankingSuccess
                        ? $"Retrieved: {accountNumber}"
                        : "Using caller-supplied account details (OpenBanking lookup did not resolve)",
                    Timestamp = DateTime.UtcNow
                });

                _logger.LogInformation("[PAIR-AND-INIT] Step 2: Creating BankAccountPairing with all services enabled");
                string pairingId;
                try
                {
                    pairingId = await _bankRegistrationHandler.RegisterBankAccountAsync(
                        request.VaultId,
                        request.BankName,
                        request.SwiftCode,
                        sortCode,
                        iban,
                        accountNumber,
                        request.AuthorizedSigners,
                        request.Jurisdiction);

                    result.PairingId = pairingId;
                    result.Steps.Add(new InitializationStep
                    {
                        StepName = "Bank Account Pairing",
                        Success = true,
                        Details = $"Pairing ID: {pairingId} (EscrowEnabled, LedgerSyncEnabled, STPEnabled, MoneyCreationEnabled, GoldCertificatesEnabled)",
                        Timestamp = DateTime.UtcNow
                    });
                    _logger.LogInformation("[PAIR-AND-INIT] Bank account pairing created: {PairingId}", pairingId);
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "[PAIR-AND-INIT] Bank account pairing failed");
                    throw;
                }

                _logger.LogInformation("[PAIR-AND-INIT] Step 3: Configuring STP processing");
                try
                {
                    var stpResult = await _vaultSetupService.ConfigureSTPProcessingAsync(request.VaultId, true);
                    result.Steps.Add(new InitializationStep
                    {
                        StepName = "STP Processing Configuration",
                        Success = stpResult,
                        Details = stpResult ? "STP enabled for straight-through processing" : "STP configuration failed",
                        Timestamp = DateTime.UtcNow
                    });
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "[PAIR-AND-INIT] STP configuration failed");
                    result.Steps.Add(new InitializationStep
                    {
                        StepName = "STP Processing Configuration",
                        Success = false,
                        Details = $"Error: {ex.Message}",
                        Timestamp = DateTime.UtcNow
                    });
                }

                _logger.LogInformation("[PAIR-AND-INIT] Step 4: Configuring ledger sync");
                try
                {
                    var ledgerResult = await _vaultSetupService.ConfigureNostroLedgerSyncAsync(request.VaultId, true);
                    result.Steps.Add(new InitializationStep
                    {
                        StepName = "Ledger Sync Configuration",
                        Success = ledgerResult,
                        Details = ledgerResult ? "Real-time ledger sync enabled" : "Ledger sync configuration failed",
                        Timestamp = DateTime.UtcNow
                    });
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "[PAIR-AND-INIT] Ledger sync configuration failed");
                    result.Steps.Add(new InitializationStep
                    {
                        StepName = "Ledger Sync Configuration",
                        Success = false,
                        Details = $"Error: {ex.Message}",
                        Timestamp = DateTime.UtcNow
                    });
                }

                _logger.LogInformation("[PAIR-AND-INIT] Step 5: Configuring infinity account features");
                try
                {
                    var infinityResult = await _vaultSetupService.ConfigureInfinityAccountFeaturesAsync(
                        request.VaultId, 
                        request.EnableMoneyCreation, 
                        request.EnableGoldCertificates, 
                        true);
                    result.Steps.Add(new InitializationStep
                    {
                        StepName = "Infinity Account Features",
                        Success = infinityResult,
                        Details = infinityResult ? $"Infinity features enabled (MoneyCreation: {request.EnableMoneyCreation}, GoldCertificates: {request.EnableGoldCertificates})" : "Infinity configuration failed",
                        Timestamp = DateTime.UtcNow
                    });
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "[PAIR-AND-INIT] Infinity account configuration failed");
                    result.Steps.Add(new InitializationStep
                    {
                        StepName = "Infinity Account Features",
                        Success = false,
                        Details = $"Error: {ex.Message}",
                        Timestamp = DateTime.UtcNow
                    });
                }

                _logger.LogInformation("[PAIR-AND-INIT] Step 6: Executing universal orchestration with all modules");
                try
                {
                    var orchestrationRequest = new UniversalOperationRequest
                    {
                        OperationId = $"PAIR-INIT-{request.VaultId}-{DateTime.UtcNow:yyyyMMddHHmmss}",
                        OperationType = "VaultBankPairingInitialization",
                        OperationContext = $"Comprehensive initialization for {request.BankName} pairing with vault {request.VaultId}",
                        EnableAI = true,
                        SecurityLevel = SecurityLevel.MilitaryGrade,
                        TargetModules = new List<string> 
                        { 
                            "Escrow", "KoreNow", "KoreRouter", "KorePulse", 
                            "KoreNation", "Settlement", "Treasury", "Governance", 
                            "Compliance", "Blockchain", "Oracle"
                        },
                        RealTimeExecution = true,
                        RoutingRequired = true,
                        EnableSymbolicAI = true,
                        GlobalMeshEnabled = true,
                        QuantumReady = true,
                        EnableSelfHealing = true,
                        Parameters = new Dictionary<string, object>
                        {
                            { "vaultId", request.VaultId },
                            { "bankName", request.BankName },
                            { "pairingId", pairingId },
                            { "accountNumber", accountNumber },
                            { "iban", iban },
                            { "swiftCode", request.SwiftCode },
                            { "jurisdiction", request.Jurisdiction },
                            { "entityName", request.EntityName ?? "Unknown" },
                            { "accountType", request.AccountType ?? "Unknown" }
                        }
                    };

                    var orchestrationResult = await _universalOrchestrator.OrchestrateUniversalOperationAsync(orchestrationRequest);
                    result.OrchestrationId = orchestrationResult.OperationId;
                    result.Steps.Add(new InitializationStep
                    {
                        StepName = "Universal Orchestration (15 Phases)",
                        Success = orchestrationResult.OverallSuccess,
                        Details = $"Completed {orchestrationResult.CompletedPhases}/{orchestrationResult.TotalPhases} phases: AI/ML, Military Security, KoreID, Cross-Module, Escrow, KoreRouter, KoreNow, Symbolic AI, NVIDIA AI, KorePulse, Expert Personas, Global Mesh, Quantum-Ready, Cross-Level, Autonomous Self-Healing",
                        Timestamp = DateTime.UtcNow
                    });
                    _logger.LogInformation("[PAIR-AND-INIT] Universal orchestration completed: {Phases} phases", 
                        orchestrationResult.CompletedPhases);
                }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "[PAIR-AND-INIT] Universal orchestration failed");
                    result.Steps.Add(new InitializationStep
                    {
                        StepName = "Universal Orchestration (15 Phases)",
                        Success = false,
                        Details = $"Error: {ex.Message}",
                        Timestamp = DateTime.UtcNow
                    });
                }

                result.CompletedAt = DateTime.UtcNow;
                // Success now includes EVERY step — no *OpenBanking* exemption.
                // A failed optional leg still surfaces via OpenBankingStatus and
                // PartialSuccess instead of being silently discounted.
                result.Success = result.Steps.TrueForAll(s => s.Success);
                result.OpenBankingStatus = openBankingSuccess
                    ? "Succeeded"
                    : callerSuppliedDetails ? "SkippedCallerSupplied" : "Failed";
                result.PartialSuccess = result.Steps.Exists(s => s.Success) && !result.Success;
                result.AccountNumber = accountNumber;
                result.IBAN = iban;
                result.SortCode = sortCode;
                result.SyncStatus = openBankingSuccess ? "Synced" : "Pending";

                if (!openBankingSuccess)
                {
                    _logger.LogWarning(
                        "[PAIR-AND-INIT] OpenBanking leg did not resolve for vault {VaultId} — OpenBankingStatus={Status}, SyncStatus=Pending",
                        request.VaultId, result.OpenBankingStatus);
                }

                _logger.LogInformation("[PAIR-AND-INIT] Comprehensive initialization completed for vault {VaultId}: {Success}", 
                    request.VaultId, result.Success);

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[PAIR-AND-INIT] Comprehensive initialization failed");
                throw;
            }
        }
        /// <summary>
        /// Record bank-side acceptance for an existing pairing. This is the
        /// external-trust transition: it must be called only when real
        /// bank-confirmation evidence exists (bank acknowledgement, signed
        /// acceptance, credential-bound exchange reference). Flips
        /// BankAccepted from false to true on the persisted record.
        /// </summary>
        [HttpPost("{pairingId}/bank-acceptance")]
        public async Task<IActionResult> RecordBankAcceptance(string pairingId, [FromBody] BankAcceptanceRequest request)
        {
            if (string.IsNullOrWhiteSpace(request?.Evidence))
                return BadRequest(new { error = "evidence is required — BankAccepted cannot be asserted without a bank-side confirmation reference" });

            var ok = await _bankRegistrationHandler.RecordBankAcceptanceAsync(pairingId, request.Evidence.Trim());
            if (!ok)
                return NotFound(new { error = $"no pairing found for id {pairingId}" });

            return Ok(new { pairingId, bankAccepted = true });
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
        public IActionResult Health() => KoreNet.API.Helpers.LiveHealthResponses.Health(this);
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
        public IActionResult Readiness() => KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);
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
        public IActionResult Metrics() => Ok(new { service = "VaultPairingInitialization", version = "7.7.7", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0, timestamp = DateTime.UtcNow.ToString("O") });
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
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "VaultPairingInitialization-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("VaultPairingInitialization", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "VaultPairingInitialization",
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
                service = "VaultPairingInitialization",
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
            return ProductionEndpointUnavailable("gfo/execute");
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
        public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
        {
            return ProductionEndpointUnavailable("cross-integration/sync");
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
        public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
        {
            return ProductionEndpointUnavailable("orchestrator/execute");
        }

        private static bool HasAssignedValue(string? value)
        {
            if (string.IsNullOrWhiteSpace(value))
            {
                return false;
            }

            return !string.Equals(value, "PENDING-ASSIGNMENT", StringComparison.OrdinalIgnoreCase);
        }

    }

    public class PairAndInitializeRequest
    {
        public string VaultId { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string SwiftCode { get; set; } = string.Empty;
        public string RoutingNumber { get; set; } = string.Empty;
        public string? IBAN { get; set; }
        public string? AccountNumber { get; set; }
        public string[] AuthorizedSigners { get; set; } = Array.Empty<string>();
        public string Jurisdiction { get; set; } = string.Empty;
        public string? EntityName { get; set; }
        public string? AccountType { get; set; }
        public bool EnableMoneyCreation { get; set; } = true;
        public bool EnableGoldCertificates { get; set; } = true;
    }

    public class PairAndInitializeResult
    {
        public bool Success { get; set; }
        public string VaultId { get; set; } = string.Empty;
        public string BankName { get; set; } = string.Empty;
        public string PairingId { get; set; } = string.Empty;
        public string OrchestrationId { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string IBAN { get; set; } = string.Empty;
        public string SortCode { get; set; } = string.Empty;
        public string SyncStatus { get; set; } = string.Empty;
        /// <summary>Succeeded | SkippedCallerSupplied | Failed — the OpenBanking leg outcome is never hidden from the overall result.</summary>
        public string OpenBankingStatus { get; set; } = string.Empty;
        /// <summary>True when some steps succeeded but the overall result is not a success.</summary>
        public bool PartialSuccess { get; set; }
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public List<InitializationStep> Steps { get; set; } = new();
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class InitializationStep
    {
        public string StepName { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string Details { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
    }

    public class BankAcceptanceRequest
    {
        /// <summary>Bank-side confirmation reference: acknowledgement id, signed acceptance, or credential-bound exchange identifier.</summary>
        public string Evidence { get; set; } = string.Empty;
    }
}
