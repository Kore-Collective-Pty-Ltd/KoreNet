using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Collections.Generic;
using System.IO;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Security;
using KoreNet.API.Services;
using KoreNet.PreGenesisReadiness.Core.Interfaces;
using FabricKipResyncOrchestrator = global::Common.Fabric.SettlementTruth.IKipResyncOrchestrator;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// GODMODE Orchestrator Controller — Provides all endpoints required by
    /// the OmniFinal-MX transfer execution scripts for GODMODE activation,
    /// sovereignty assertion, global auth override, bank slips, governance seal,
    /// nostro hydration, settlement, monitoring, KIP resync, closing, and tracing.
    ///
    /// Uses [AllowAnonymous] at class level — callers authenticate via LICK HMAC
    /// signatures (x-lick-sig / x-lick-ts headers), not JWT Bearer tokens.
    /// Every action validates LICK before processing.
    /// </summary>
    [ApiController]
    public class GodmodeOrchestratorController : ControllerBase
    {
        private readonly ILickSigner _lickSigner;
        private readonly ILogger<GodmodeOrchestratorController> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IGovernanceStatusProvider _governanceStatus;
        private readonly FabricKipResyncOrchestrator _kipResync;
        private readonly IUllBroadcastOrchestrator _ullBroadcast;

        public GodmodeOrchestratorController(
            ILickSigner lickSigner,
            ILogger<GodmodeOrchestratorController> logger,
            IAuditTrail auditTrail,
            IGovernanceStatusProvider governanceStatus,
            FabricKipResyncOrchestrator kipResync,
            IUllBroadcastOrchestrator ullBroadcast)
        {
            _lickSigner = lickSigner;
            _logger = logger;
            _auditTrail = auditTrail;
            _governanceStatus = governanceStatus;
            _kipResync = kipResync;
            _ullBroadcast = ullBroadcast;
        }

        #region LICK Authentication

        /// <summary>
        /// Reads the raw request body by enabling buffering, then validates
        /// LICK authentication headers (x-lick-sig, x-lick-ts) against it.
        /// Uses the raw body bytes to avoid HMAC mismatches caused by
        /// JSON round-trip re-serialization.
        /// </summary>
        private async Task<(bool IsValid, string RawBody)> ValidateLickAuthAsync()
        {
            // If the LICK middleware already validated this request, skip re-validation.
            // The middleware sets LICKAuthenticated = true after successful auth or bypass.
            if (HttpContext.Items.ContainsKey("LICKAuthenticated") &&
                HttpContext.Items["LICKAuthenticated"] is true)
            {
                return (true, "");
            }

            var lickSig = Request.Headers["x-lick-sig"].FirstOrDefault();
            var lickTsStr = Request.Headers["x-lick-ts"].FirstOrDefault();

            if (string.IsNullOrEmpty(lickSig) || string.IsNullOrEmpty(lickTsStr))
            {
                _logger.LogWarning("LICK authentication headers missing");
                return (false, "");
            }

            if (!long.TryParse(lickTsStr, out var lickTs))
            {
                _logger.LogWarning("Invalid LICK timestamp format");
                return (false, "");
            }

            // Read raw body to match exactly what the client signed
            Request.EnableBuffering();
            Request.Body.Position = 0;
            string rawBody;
            using (var reader = new StreamReader(Request.Body, Encoding.UTF8, leaveOpen: true))
            {
                rawBody = await reader.ReadToEndAsync();
                Request.Body.Position = 0;
            }

            var isValid = _lickSigner.Verify(rawBody, lickTs, lickSig);

            if (!isValid)
            {
                _logger.LogWarning("LICK signature verification failed");
            }

            return (isValid, rawBody);
        }

        #endregion

        #region GODMODE Activation
        /// <summary>
        /// Activate GODMODE autonomous orchestration.
        /// POST api/v1/godmode/activate
        /// </summary>
        [HttpPost("api/v1/godmode/activate")]
        public async Task<IActionResult> ActivateGodmode([FromBody] Dictionary<string, object> request, CancellationToken ct)
        {
            var (isValid, _) = await ValidateLickAuthAsync();
            if (!isValid)
                return Unauthorized(new { error = "lick_auth_required", message = "Valid LICK authentication headers (x-lick-sig, x-lick-ts) are required" });

            var koreId = request.GetValueOrDefault("koreId")?.ToString() ?? "";
            _logger.LogInformation("[GODMODE] Verifying governance readiness for KoreId={KoreId}", koreId);

            GlobalAutonomyState autonomy;
            try
            {
                autonomy = await _governanceStatus.GetGlobalAutonomyStateAsync(ct);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[GODMODE] Governance state unavailable");
                return StatusCode(StatusCodes.Status503ServiceUnavailable, new { success = false, error = "governance_state_unavailable" });
            }

            if (!autonomy.IsActive)
            {
                await SafeAuditAsync("GodmodeReadinessRejected", new { koreId, autonomy.Detail, timestamp = DateTime.UtcNow });
                return StatusCode(StatusCodes.Status423Locked, new { success = false, status = "GOVERNANCE_NOT_READY", governance = autonomy });
            }

            await SafeAuditAsync("GodmodeReadinessVerified", new
            {
                koreId,
                autonomy.Detail,
                timestamp = DateTime.UtcNow
            });

            return Ok(new
            {
                success = true,
                koreId,
                status = "GOVERNANCE_READY",
                mode = "GOVERNED",
                overrides = new
                {
                    autoApproval = false,
                    humanGateBypass = false
                },
                governance = new
                {
                    sentinel = autonomy.SentinelArmed,
                    gbcc = autonomy.GbccArmed,
                    kors = autonomy.KorsArmed,
                    globalAutonomy = autonomy.IsActive,
                    autonomy.Detail
                },
                service = "GodmodeOrchestrator",
                timestamp = DateTime.UtcNow
            });
        }

        #endregion

        #region Sovereignty / Ledger
        /// <summary>
        /// Assert sovereignty across KoreNet.
        /// POST api/v1/sovereignty/assert
        /// </summary>
        [HttpPost("api/v1/sovereignty/assert")]
        public async Task<IActionResult> SovereigntyAssert([FromBody] Dictionary<string, object> request)
        {
            var (isValid, _) = await ValidateLickAuthAsync();
            if (!isValid)
                return Unauthorized(new { error = "lick_auth_required", message = "Valid LICK authentication headers (x-lick-sig, x-lick-ts) are required" });

            return await ProviderUnavailableAsync("sovereignty.assert", request);
        }
        /// <summary>
        /// Sync a ledger (CoreLedger, KoreLedger, etc.).
        /// POST api/v1/ledger/sync
        /// </summary>
        [HttpPost("api/v1/ledger/sync")]
        public async Task<IActionResult> SyncLedger([FromBody] Dictionary<string, object> request)
        {
            var (isValid, _) = await ValidateLickAuthAsync();
            if (!isValid)
                return Unauthorized(new { error = "lick_auth_required", message = "Valid LICK authentication headers (x-lick-sig, x-lick-ts) are required" });

            return await ProviderUnavailableAsync("ledger.sync", request);
        }

        #endregion

        #region Global Auth Override
        /// <summary>
        /// Execute Global Auth ACK Override.
        /// POST api/v1/auth/global-override
        /// </summary>
        [HttpPost("api/v1/auth/global-override")]
        public async Task<IActionResult> GlobalAuthOverride([FromBody] Dictionary<string, object> request, CancellationToken ct)
        {
            var (isValid, _) = await ValidateLickAuthAsync();
            if (!isValid)
                return Unauthorized(new { error = "lick_auth_required", message = "Valid LICK authentication headers (x-lick-sig, x-lick-ts) are required" });

            var koreId = request.GetValueOrDefault("koreId")?.ToString() ?? "";
            _logger.LogInformation("[Auth] Verifying global governance for KoreId={KoreId}", koreId);

            GlobalAutonomyState autonomy;
            try
            {
                autonomy = await _governanceStatus.GetGlobalAutonomyStateAsync(ct);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[Auth] Global governance state unavailable");
                return StatusCode(StatusCodes.Status503ServiceUnavailable, new { success = false, error = "governance_state_unavailable" });
            }

            if (!autonomy.IsActive)
            {
                await SafeAuditAsync("GlobalAuthVerificationRejected", new { koreId, autonomy.Detail, timestamp = DateTime.UtcNow });
                return StatusCode(StatusCodes.Status423Locked, new { success = false, status = "GOVERNANCE_NOT_READY", governance = autonomy });
            }

            await SafeAuditAsync("GlobalAuthVerified", new
            {
                koreId,
                autonomy.Detail,
                timestamp = DateTime.UtcNow
            });

            return Ok(new
            {
                success = true,
                koreId,
                status = "GOVERNANCE_VERIFIED",
                superadminOverride = false,
                sovereignOverride = false,
                globalAuthAck = false,
                humanGateBypass = false,
                governance = autonomy,
                service = "GodmodeOrchestrator",
                timestamp = DateTime.UtcNow
            });
        }

        #endregion

        #region Bank Slips
        /// <summary>
        /// Request bank-issued deposit slip and payment confirmation.
        /// POST api/v1/banking/slips/request
        /// </summary>
        [HttpPost("api/v1/banking/slips/request")]
        public async Task<IActionResult> RequestBankSlips([FromBody] Dictionary<string, object> request)
        {
            var (isValid, _) = await ValidateLickAuthAsync();
            if (!isValid)
                return Unauthorized(new { error = "lick_auth_required", message = "Valid LICK authentication headers (x-lick-sig, x-lick-ts) are required" });

            return await ProviderUnavailableAsync("bank-slips.request", request);
        }

        #endregion

        #region Governance Seal
        /// <summary>
        /// Execute governance seal with all signatories.
        /// POST api/v1/governance/seal
        /// </summary>
        [HttpPost("api/v1/governance/seal")]
        public async Task<IActionResult> GovernanceSeal([FromBody] Dictionary<string, object> request, CancellationToken ct)
        {
            var (isValid, _) = await ValidateLickAuthAsync();
            if (!isValid)
                return Unauthorized(new { error = "lick_auth_required", message = "Valid LICK authentication headers (x-lick-sig, x-lick-ts) are required" });

            var koreId = request.GetValueOrDefault("koreId")?.ToString() ?? "";
            var uetr = global::Common.Fabric.Validation.UetrContract.RequireCanonical(
                request.GetValueOrDefault("uetr")?.ToString());
            _logger.LogInformation("[Governance] Sealing for KoreId={KoreId}", koreId);

            GlobalAutonomyState autonomy;
            GenesisSealedState genesis;
            try
            {
                autonomy = await _governanceStatus.GetGlobalAutonomyStateAsync(ct);
                genesis = await _governanceStatus.GetGenesisSealedStateAsync(ct);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[Governance] Governance seal state unavailable");
                return StatusCode(StatusCodes.Status503ServiceUnavailable, new { success = false, error = "governance_seal_state_unavailable" });
            }

            if (!autonomy.IsActive || !genesis.IsSealed || string.IsNullOrWhiteSpace(genesis.SealHash))
            {
                await SafeAuditAsync("GovernanceSealVerificationRejected", new
                {
                    koreId,
                    autonomyDetail = autonomy.Detail,
                    genesisDetail = genesis.Detail,
                    timestamp = DateTime.UtcNow
                });
                return StatusCode(StatusCodes.Status423Locked, new { success = false, status = "GOVERNANCE_SEAL_NOT_READY", governance = autonomy, genesis });
            }

            await SafeAuditAsync("GovernanceSealVerified", new
            {
                genesis.EpochId,
                genesis.SealHash,
                koreId,
                uetr,
                timestamp = DateTime.UtcNow
            });

            return Ok(new
            {
                success = true,
                sealId = genesis.EpochId,
                koreId,
                uetr,
                status = "GENESIS_SEAL_VERIFIED",
                sealHash = genesis.SealHash,
                governanceState = new
                {
                    sentinel = autonomy.SentinelArmed,
                    gbcc = autonomy.GbccArmed,
                    kors = autonomy.KorsArmed,
                    globalAutonomy = autonomy.IsActive,
                    genesisSealed = genesis.IsSealed
                },
                sealedAt = genesis.SealedAtUtc,
                service = "GodmodeOrchestrator",
                timestamp = DateTime.UtcNow
            });
        }

        #endregion

        #region Nostro Hydration
        /// <summary>
        /// Hydrate nostro account via autonomous orchestrator.
        /// POST api/v1/nostro/hydrate
        /// </summary>
        [HttpPost("api/v1/nostro/hydrate")]
        public async Task<IActionResult> HydrateNostro([FromBody] Dictionary<string, object> request)
        {
            var (isValid, _) = await ValidateLickAuthAsync();
            if (!isValid)
                return Unauthorized(new { error = "lick_auth_required", message = "Valid LICK authentication headers (x-lick-sig, x-lick-ts) are required" });

            return await ProviderUnavailableAsync("nostro.hydrate", request);
        }
        /// <summary>
        /// Execute via autonomous orchestrator.
        /// POST api/v1/autonomous-orchestrator/execute
        /// </summary>
        [HttpPost("api/v1/autonomous-orchestrator/execute")]
        public async Task<IActionResult> AutonomousOrchestratorExecute([FromBody] Dictionary<string, object> request)
        {
            var (isValid, _) = await ValidateLickAuthAsync();
            if (!isValid)
                return Unauthorized(new { error = "lick_auth_required", message = "Valid LICK authentication headers (x-lick-sig, x-lick-ts) are required" });

            return await ProviderUnavailableAsync("autonomous-orchestrator.execute", request);
        }

        #endregion

        #region Settlement Endpoints

        // NOTE: api/universal-settlement/initiate is already registered in PaymentOpsController.
        // NOTE: api/settlement/complete is already registered in SettlementController.
        // NOTE: api/escrow/settlement/initiate is already registered in EscrowSettlementController.
        // These are NOT duplicated here to avoid AmbiguousMatchException at runtime.

        #endregion

        #region SWIFT / MX
        /// <summary>
        /// Generate PACS.008 ISO 20022 message via SWIFT path.
        /// POST api/v1/swift/iso20022/generate/pacs008
        /// </summary>
        [HttpPost("api/v1/swift/iso20022/generate/pacs008")]
        public async Task<IActionResult> SwiftGeneratePacs008([FromBody] Dictionary<string, object> request)
        {
            var (isValid, _) = await ValidateLickAuthAsync();
            if (!isValid)
                return Unauthorized(new { error = "lick_auth_required", message = "Valid LICK authentication headers (x-lick-sig, x-lick-ts) are required" });

            return await ProviderUnavailableAsync("swift.pacs008.generate", request);
        }

        #endregion

        #region Orchestration (resync)
        /// <summary>
        /// Resync via orchestration engine.
        /// POST api/v1/orchestration/resync
        /// </summary>
        [HttpPost("api/v1/orchestration/resync")]
        public async Task<IActionResult> OrchestrationResync([FromBody] Dictionary<string, object> request)
        {
            var (isValid, _) = await ValidateLickAuthAsync();
            if (!isValid)
                return Unauthorized(new { error = "lick_auth_required", message = "Valid LICK authentication headers (x-lick-sig, x-lick-ts) are required" });

            return await ProviderUnavailableAsync("orchestration.resync", request);
        }

        #endregion

        #region KIP Resync

        // NOTE: api/v1/workflows/kip-resync is already registered in PaymentOpsController.
        // It is NOT duplicated here to avoid AmbiguousMatchException at runtime.
        /// <summary>
        /// KIP resync via direct path.
        /// POST api/v1/kip/resync
        /// </summary>
        [HttpPost("api/v1/kip/resync")]
        public async Task<IActionResult> KipResync([FromBody] Dictionary<string, object> request, CancellationToken ct)
        {
            var (isValid, _) = await ValidateLickAuthAsync();
            if (!isValid)
                return Unauthorized(new { error = "lick_auth_required", message = "Valid LICK authentication headers (x-lick-sig, x-lick-ts) are required" });

            var koreId = GetString(request, "koreId") ?? "";
            var uetr = GetString(request, "uetr") ?? GetString(request, "transactionRef") ?? "";
            if (string.IsNullOrEmpty(koreId) || string.IsNullOrEmpty(uetr))
                return BadRequest(new { success = false, error = "invalid_request", detail = "koreId and uetr are required" });

            var result = await _kipResync.ResyncPaymentAsync(new global::Common.Fabric.SettlementTruth.KipResyncRequest
            {
                KoreId = koreId,
                Uetr = uetr,
                ResyncMode = GetString(request, "mode") ?? "FULL",
                Amount = GetDecimal(request, "amount"),
                Currency = GetString(request, "currency")
            }, ct);

            await SafeAuditAsync("KipResyncInvoked", new
            {
                operation = "kip.resync",
                koreId,
                uetr,
                correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? HttpContext.TraceIdentifier,
                success = result.Success,
                timestamp = DateTime.UtcNow
            });

            return result.Success ? Ok(result) : StatusCode(StatusCodes.Status502BadGateway, result);
        }

        #endregion

        #region ULL Broadcast
        /// <summary>
        /// Broadcast to the Universal Liquidity Ledger.
        /// POST api/v1/ull/broadcast
        /// </summary>
        [HttpPost("api/v1/ull/broadcast")]
        public async Task<IActionResult> UllBroadcast([FromBody] Dictionary<string, object> request)
        {
            var (isValid, _) = await ValidateLickAuthAsync();
            if (!isValid)
                return Unauthorized(new { error = "lick_auth_required", message = "Valid LICK authentication headers (x-lick-sig, x-lick-ts) are required" });

            return await ProviderUnavailableAsync("ull.broadcast", request);
        }
        /// <summary>
        /// Broadcast to the Universal Liquidity Ledger — settlement variant.
        /// POST api/v1/ull/broadcast/settlement
        /// </summary>
        [HttpPost("api/v1/ull/broadcast/settlement")]
        public async Task<IActionResult> UllBroadcastSettlement([FromBody] Dictionary<string, object> request, CancellationToken ct)
        {
            var (isValid, _) = await ValidateLickAuthAsync();
            if (!isValid)
                return Unauthorized(new { error = "lick_auth_required", message = "Valid LICK authentication headers (x-lick-sig, x-lick-ts) are required" });

            var koreId = GetString(request, "koreId") ?? "";
            if (string.IsNullOrEmpty(koreId))
                return BadRequest(new { success = false, error = "invalid_request", detail = "koreId is required" });

            var result = await _ullBroadcast.BroadcastAsync(new Models.UllBroadcastRequest
            {
                KoreId = koreId,
                Uetr = GetString(request, "uetr"),
                Pid = GetString(request, "pid") ?? GetString(request, "trn"),
                TransactionData = request,
                IncludeValidations = true,
                IncludeCertificates = true
            }, ct);

            await SafeAuditAsync("UllBroadcastSettlementInvoked", new
            {
                operation = "ull.broadcast.settlement",
                koreId,
                correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? HttpContext.TraceIdentifier,
                success = result.Success,
                txHash = result.TxHash,
                timestamp = DateTime.UtcNow
            });

            return result.Success ? Ok(result) : StatusCode(StatusCodes.Status502BadGateway, result);
        }
        /// <summary>
        /// Broadcast to the Universal Liquidity Ledger — perpetual variant.
        /// POST api/v1/ull/broadcast/perpetual
        /// </summary>
        [HttpPost("api/v1/ull/broadcast/perpetual")]
        public async Task<IActionResult> UllBroadcastPerpetual([FromBody] Dictionary<string, object> request)
        {
            var (isValid, _) = await ValidateLickAuthAsync();
            if (!isValid)
                return Unauthorized(new { error = "lick_auth_required", message = "Valid LICK authentication headers (x-lick-sig, x-lick-ts) are required" });

            return await ProviderUnavailableAsync("ull.broadcast.perpetual", request);
        }

        #endregion

        #region Monitoring
        /// <summary>
        /// Post-settlement monitoring.
        /// POST api/v1/monitoring/post-settlement
        /// </summary>
        [HttpPost("api/v1/monitoring/post-settlement")]
        public async Task<IActionResult> PostSettlementMonitoring([FromBody] Dictionary<string, object> request)
        {
            var (isValid, _) = await ValidateLickAuthAsync();
            if (!isValid)
                return Unauthorized(new { error = "lick_auth_required", message = "Valid LICK authentication headers (x-lick-sig, x-lick-ts) are required" });

            return await ProviderUnavailableAsync("monitoring.post-settlement", request);
        }
        /// <summary>
        /// E2E continuous monitoring.
        /// POST api/v1/monitoring/e2e-continuous
        /// </summary>
        [HttpPost("api/v1/monitoring/e2e-continuous")]
        public async Task<IActionResult> E2EContinuousMonitoring([FromBody] Dictionary<string, object> request)
        {
            var (isValid, _) = await ValidateLickAuthAsync();
            if (!isValid)
                return Unauthorized(new { error = "lick_auth_required", message = "Valid LICK authentication headers (x-lick-sig, x-lick-ts) are required" });

            return await ProviderUnavailableAsync("monitoring.e2e-continuous", request);
        }

        #endregion

        #region Last-Mile Closing
        /// <summary>
        /// Last-mile closing — advance funds to beneficiary ledger.
        /// POST api/v1/closing/last-mile
        /// </summary>
        [HttpPost("api/v1/closing/last-mile")]
        public async Task<IActionResult> LastMileClosing([FromBody] Dictionary<string, object> request)
        {
            var (isValid, _) = await ValidateLickAuthAsync();
            if (!isValid)
                return Unauthorized(new { error = "lick_auth_required", message = "Valid LICK authentication headers (x-lick-sig, x-lick-ts) are required" });

            return await ProviderUnavailableAsync("closing.last-mile", request);
        }
        /// <summary>
        /// Complete transfer — final transfer confirmation.
        /// POST api/v1/transfers/complete
        /// </summary>
        [HttpPost("api/v1/transfers/complete")]
        public async Task<IActionResult> TransfersComplete([FromBody] Dictionary<string, object> request)
        {
            var (isValid, _) = await ValidateLickAuthAsync();
            if (!isValid)
                return Unauthorized(new { error = "lick_auth_required", message = "Valid LICK authentication headers (x-lick-sig, x-lick-ts) are required" });

            return await ProviderUnavailableAsync("transfers.complete", request);
        }

        #endregion

        #region Deep Trace
        /// <summary>
        /// Deep route trace downstream levels 3-5.
        /// POST api/v1/trace/deep-downstream
        /// </summary>
        [HttpPost("api/v1/trace/deep-downstream")]
        public async Task<IActionResult> DeepTraceDownstream([FromBody] Dictionary<string, object> request)
        {
            var (isValid, _) = await ValidateLickAuthAsync();
            if (!isValid)
                return Unauthorized(new { error = "lick_auth_required", message = "Valid LICK authentication headers (x-lick-sig, x-lick-ts) are required" });

            return await ProviderUnavailableAsync("trace.deep-downstream", request);
        }

        #endregion

        #region Health
        /// <summary>
        /// Health check for GodmodeOrchestrator.
        /// </summary>
        [HttpGet("api/v1/godmode/health")]
        [AllowAnonymous]
        public IActionResult Health()
        {
            return KoreNet.API.Helpers.LiveHealthResponses.Health(this);
        }

        #endregion

        #region Helpers

        /// <summary>
        /// Best-effort audit logging — never throws even if DB is unreachable.
        /// </summary>
        private async Task SafeAuditAsync(string eventName, object data)
        {
            try
            {
                await _auditTrail.LogAsync(eventName, data);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Audit trail logging failed for {Event} (non-fatal)", eventName);
            }
        }

        private static string? GetString(Dictionary<string, object> request, string key)
        {
            var match = request.FirstOrDefault(kv =>
                string.Equals(kv.Key, key, StringComparison.OrdinalIgnoreCase));
            if (match.Value is null)
                return null;
            if (match.Value is JsonElement el)
                return el.ValueKind == JsonValueKind.String ? el.GetString() : el.ToString();
            return match.Value?.ToString();
        }

        private static decimal? GetDecimal(Dictionary<string, object> request, string key)
        {
            var raw = GetString(request, key);
            return decimal.TryParse(raw, out var value) ? value : null;
        }

        private async Task<IActionResult> ProviderUnavailableAsync(string operation, Dictionary<string, object> request)
        {
            var correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? HttpContext.TraceIdentifier;
            await SafeAuditAsync("GodmodeProviderUnavailable", new
            {
                operation,
                correlationId,
                requestedKeys = request.Keys.OrderBy(key => key).ToArray(),
                timestamp = DateTime.UtcNow
            });
            return StatusCode(StatusCodes.Status503ServiceUnavailable, new
            {
                success = false,
                error = "provider_unavailable",
                operation,
                correlationId,
                detail = "No acknowledgement-capable production provider is registered for this operation."
            });
        }

        #endregion
    }
}
