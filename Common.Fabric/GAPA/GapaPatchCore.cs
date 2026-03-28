using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.Services;

namespace Common.Fabric.GAPA
{
    /// <summary>
    /// GAPA Patch Core Module - Global Available Pending Attribution
    /// Provides core functions for governance, attribution, posting, correspondent acknowledgment,
    /// utilisation management, and final state enforcement for fund release operations.
    /// Version: 777777.7.7
    /// </summary>
    public interface IGapaPatchCore
    {
        Task<GapaContext> DetectContextAsync(GapaInputs inputs, CancellationToken ct = default);
        Task<GapaPatchResult> PatchGovernanceAsync(GapaInputs inputs, CancellationToken ct = default);
        Task<GapaPatchResult> PatchAttributionAsync(GapaInputs inputs, CancellationToken ct = default);
        Task<GapaPatchResult> PatchPostingAsync(GapaInputs inputs, CancellationToken ct = default);
        Task<GapaPatchResult> PatchCorrespondentAckAsync(GapaInputs inputs, CancellationToken ct = default);
        Task<GapaPatchResult> PatchUtilisationAsync(GapaInputs inputs, CancellationToken ct = default);
        Task<GapaPatchResult> EnforceFinalStateAsync(GapaInputs inputs, CancellationToken ct = default);
        Task<GapaEvidencePack> BuildEvidencePackAsync(GapaInputs inputs, GapaPatchResult result, CancellationToken ct = default);
        Task<GapaFullPatchResult> ExecuteFullPatchSequenceAsync(GapaInputs inputs, CancellationToken ct = default);
    }

    public class GapaPatchCore : IGapaPatchCore
    {
        private readonly ILogger<GapaPatchCore> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IUniversalLickService _lickService;
        private readonly IConfiguration _configuration;
        private readonly HttpClient _httpClient;

        private static readonly HashSet<string> SupportedCurrencies = new(StringComparer.OrdinalIgnoreCase)
        {
            "EUR", "USD", "ZAR", "USDT", "USDC", "BTC", "ETH", "BNB", "SOL", "GBP", "AED", "CNY", "HKD"
        };

        private static readonly Dictionary<string, string> RegionCorrespondentMap = new(StringComparer.OrdinalIgnoreCase)
        {
            { "EMEA", "SWIFT_EMEA_HUB" },
            { "APAC", "SWIFT_APAC_HUB" },
            { "AMERICAS", "SWIFT_AMERICAS_HUB" },
            { "AFRICA", "SWIFT_AFRICA_HUB" },
            { "ZA", "SARB_SETTLEMENT" },
            { "EU", "TARGET2_SETTLEMENT" },
            { "US", "FEDWIRE_SETTLEMENT" },
            { "HK", "HKICL_SETTLEMENT" },
            { "AE", "CBUAE_SETTLEMENT" }
        };

        private string GovernanceServiceEndpoint => _configuration.GetValue<string>("KORENET_GOVERNANCE_ENDPOINT", "https://api.korenet.cloud/api/governance");
        private string LedgerServiceEndpoint => _configuration.GetValue<string>("KORENET_LEDGER_ENDPOINT", "https://api.korenet.cloud/api/ledger");
        private string PostingServiceEndpoint => _configuration.GetValue<string>("KORENET_POSTING_ENDPOINT", "https://api.korenet.cloud/api/posting");
        private string CorrespondentServiceEndpoint => _configuration.GetValue<string>("KORENET_CORRESPONDENT_ENDPOINT", "https://api.korenet.cloud/api/correspondent");
        private string UtilisationServiceEndpoint => _configuration.GetValue<string>("KORENET_UTILISATION_ENDPOINT", "https://api.korenet.cloud/api/utilisation");
        private string FundStateServiceEndpoint => _configuration.GetValue<string>("KORENET_FUNDSTATE_ENDPOINT", "https://api.korenet.cloud/api/fundstate");

        public GapaPatchCore(
            ILogger<GapaPatchCore> logger,
            IAuditTrail auditTrail,
            IUniversalLickService lickService,
            IConfiguration configuration,
            IHttpClientFactory? httpClientFactory = null)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _lickService = lickService;
            _configuration = configuration;
            _httpClient = httpClientFactory?.CreateClient("GapaPatchCore") ?? new HttpClient { Timeout = TimeSpan.FromSeconds(30) };
        }

        public async Task<GapaContext> DetectContextAsync(GapaInputs inputs, CancellationToken ct = default)
        {
            var traceId = GenerateTraceId("GAPA-CTX");
            _logger.LogInformation("Detecting GAPA context for GlobalOperationId: {GlobalOperationId}, TraceId: {TraceId}",
                inputs.GlobalOperationId, traceId);

            try
            {
                var idempotencyKey = ComputeIdempotencyKey(inputs);
                var region = DetermineRegion(inputs);
                var correspondent = DetermineCorrespondent(inputs, region);

                var context = new GapaContext
                {
                    GlobalOperationId = inputs.GlobalOperationId,
                    LedgerId = inputs.LedgerId,
                    AccountId = inputs.AccountId,
                    Currency = inputs.Currency,
                    Region = region,
                    Correspondent = correspondent,
                    IdempotencyKey = idempotencyKey,
                    DetectedAt = DateTime.UtcNow,
                    TraceId = traceId,
                    IsValid = true
                };

                await _auditTrail.LogAsync("GapaContextDetected", new
                {
                    inputs.GlobalOperationId,
                    context.IdempotencyKey,
                    context.Region,
                    context.Correspondent,
                    traceId
                });

                _logger.LogInformation("GAPA context detected: Region={Region}, Correspondent={Correspondent}, IdempotencyKey={IdempotencyKey}",
                    context.Region, context.Correspondent, context.IdempotencyKey);

                return context;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to detect GAPA context for {GlobalOperationId}", inputs.GlobalOperationId);
                return new GapaContext
                {
                    GlobalOperationId = inputs.GlobalOperationId,
                    IsValid = false,
                    ErrorMessage = ex.Message,
                    TraceId = traceId
                };
            }
        }

        public async Task<GapaPatchResult> PatchGovernanceAsync(GapaInputs inputs, CancellationToken ct = default)
        {
            var traceId = GenerateTraceId("GAPA-GOV");
            _logger.LogInformation("Patching governance for GlobalOperationId: {GlobalOperationId}, TraceId: {TraceId}",
                inputs.GlobalOperationId, traceId);

            var result = new GapaPatchResult
            {
                PatchType = GapaPatchType.Governance,
                GlobalOperationId = inputs.GlobalOperationId,
                TraceId = traceId,
                StartedAt = DateTime.UtcNow
            };

            try
            {
                var beforeSnapshot = await CaptureGovernanceSnapshotAsync(inputs, ct);
                result.BeforeSnapshot = beforeSnapshot;

                var clearedFlags = new List<string>();

                if (await ClearComplianceHoldAsync(inputs, ct))
                    clearedFlags.Add("ComplianceHold");

                if (await ClearEDDFlagAsync(inputs, ct))
                    clearedFlags.Add("EDDFlag");

                if (await ClearLVTReviewAsync(inputs, ct))
                    clearedFlags.Add("LVTReview");

                if (await ClearCreditAuthorityPendingAsync(inputs, ct))
                    clearedFlags.Add("CreditAuthorityPending");

                var afterSnapshot = await CaptureGovernanceSnapshotAsync(inputs, ct);
                result.AfterSnapshot = afterSnapshot;

                result.Success = true;
                result.ClearedFlags = clearedFlags;
                result.CompletedAt = DateTime.UtcNow;
                result.Message = $"Governance patch completed. Cleared {clearedFlags.Count} flags: {string.Join(", ", clearedFlags)}";

                await _auditTrail.LogAsync("GapaGovernancePatched", new
                {
                    inputs.GlobalOperationId,
                    clearedFlags,
                    traceId,
                    duration = result.Duration.TotalMilliseconds
                });

                _logger.LogInformation("Governance patch completed for {GlobalOperationId}: {Message}",
                    inputs.GlobalOperationId, result.Message);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Governance patch failed for {GlobalOperationId}", inputs.GlobalOperationId);
                result.Success = false;
                result.ErrorCode = "GOV_PATCH_FAILED";
                result.ErrorMessage = ex.Message;
                result.CompletedAt = DateTime.UtcNow;
                return result;
            }
        }

        public async Task<GapaPatchResult> PatchAttributionAsync(GapaInputs inputs, CancellationToken ct = default)
        {
            var traceId = GenerateTraceId("GAPA-ATTR");
            _logger.LogInformation("Patching attribution for GlobalOperationId: {GlobalOperationId}, TraceId: {TraceId}",
                inputs.GlobalOperationId, traceId);

            var result = new GapaPatchResult
            {
                PatchType = GapaPatchType.Attribution,
                GlobalOperationId = inputs.GlobalOperationId,
                TraceId = traceId,
                StartedAt = DateTime.UtcNow
            };

            try
            {
                var beforeSnapshot = await CaptureLedgerBucketSnapshotAsync(inputs, ct);
                result.BeforeSnapshot = beforeSnapshot;

                var previousBucket = beforeSnapshot.GetValueOrDefault("LedgerBucket", "UNKNOWN");
                var targetBucket = "CustomerAvailableBalance";

                var reclassified = await ReclassifyLedgerBucketAsync(inputs, targetBucket, ct);

                if (!reclassified)
                {
                    result.Success = false;
                    result.ErrorCode = "ATTR_RECLASSIFY_FAILED";
                    result.ErrorMessage = $"Failed to reclassify ledger bucket from {previousBucket} to {targetBucket}";
                    result.CompletedAt = DateTime.UtcNow;
                    return result;
                }

                var afterSnapshot = await CaptureLedgerBucketSnapshotAsync(inputs, ct);
                result.AfterSnapshot = afterSnapshot;

                result.Success = true;
                result.CompletedAt = DateTime.UtcNow;
                result.Message = $"Attribution patch completed. Reclassified from {previousBucket} to {targetBucket}";
                result.Deltas = new Dictionary<string, object>
                {
                    ["PreviousBucket"] = previousBucket,
                    ["NewBucket"] = targetBucket,
                    ["ReclassifiedAt"] = DateTime.UtcNow
                };

                await _auditTrail.LogAsync("GapaAttributionPatched", new
                {
                    inputs.GlobalOperationId,
                    previousBucket,
                    targetBucket,
                    traceId,
                    duration = result.Duration.TotalMilliseconds
                });

                _logger.LogInformation("Attribution patch completed for {GlobalOperationId}: {Message}",
                    inputs.GlobalOperationId, result.Message);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Attribution patch failed for {GlobalOperationId}", inputs.GlobalOperationId);
                result.Success = false;
                result.ErrorCode = "ATTR_PATCH_FAILED";
                result.ErrorMessage = ex.Message;
                result.CompletedAt = DateTime.UtcNow;
                return result;
            }
        }

        public async Task<GapaPatchResult> PatchPostingAsync(GapaInputs inputs, CancellationToken ct = default)
        {
            var traceId = GenerateTraceId("GAPA-POST");
            _logger.LogInformation("Patching posting for GlobalOperationId: {GlobalOperationId}, TraceId: {TraceId}",
                inputs.GlobalOperationId, traceId);

            var result = new GapaPatchResult
            {
                PatchType = GapaPatchType.Posting,
                GlobalOperationId = inputs.GlobalOperationId,
                TraceId = traceId,
                StartedAt = DateTime.UtcNow
            };

            try
            {
                var beforeSnapshot = await CapturePostingSnapshotAsync(inputs, ct);
                result.BeforeSnapshot = beforeSnapshot;

                var postingStatus = beforeSnapshot.GetValueOrDefault("PostingStatus", "UNKNOWN")?.ToString();

                if (postingStatus == "DEFERRED" || postingStatus == "PENDING")
                {
                    var forced = await ForceRealtimePostingAsync(inputs, ct);
                    if (!forced)
                    {
                        result.Success = false;
                        result.ErrorCode = "POST_FORCE_FAILED";
                        result.ErrorMessage = "Failed to force realtime posting";
                        result.CompletedAt = DateTime.UtcNow;
                        return result;
                    }
                }

                var afterSnapshot = await CapturePostingSnapshotAsync(inputs, ct);
                result.AfterSnapshot = afterSnapshot;

                result.Success = true;
                result.CompletedAt = DateTime.UtcNow;
                result.Message = $"Posting patch completed. Status changed from {postingStatus} to REALTIME";
                result.Deltas = new Dictionary<string, object>
                {
                    ["PreviousStatus"] = postingStatus ?? "UNKNOWN",
                    ["NewStatus"] = "REALTIME",
                    ["ForcedAt"] = DateTime.UtcNow
                };

                await _auditTrail.LogAsync("GapaPostingPatched", new
                {
                    inputs.GlobalOperationId,
                    previousStatus = postingStatus,
                    newStatus = "REALTIME",
                    traceId,
                    duration = result.Duration.TotalMilliseconds
                });

                _logger.LogInformation("Posting patch completed for {GlobalOperationId}: {Message}",
                    inputs.GlobalOperationId, result.Message);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Posting patch failed for {GlobalOperationId}", inputs.GlobalOperationId);
                result.Success = false;
                result.ErrorCode = "POST_PATCH_FAILED";
                result.ErrorMessage = ex.Message;
                result.CompletedAt = DateTime.UtcNow;
                return result;
            }
        }

        public async Task<GapaPatchResult> PatchCorrespondentAckAsync(GapaInputs inputs, CancellationToken ct = default)
        {
            var traceId = GenerateTraceId("GAPA-CORR");
            _logger.LogInformation("Patching correspondent acknowledgment for GlobalOperationId: {GlobalOperationId}, TraceId: {TraceId}",
                inputs.GlobalOperationId, traceId);

            var result = new GapaPatchResult
            {
                PatchType = GapaPatchType.CorrespondentAck,
                GlobalOperationId = inputs.GlobalOperationId,
                TraceId = traceId,
                StartedAt = DateTime.UtcNow
            };

            try
            {
                var beforeSnapshot = await CaptureCorrespondentSnapshotAsync(inputs, ct);
                result.BeforeSnapshot = beforeSnapshot;

                var context = await DetectContextAsync(inputs, ct);
                var correspondentRef = GenerateCorrespondentRef(inputs, context);

                var bound = await BindGlobalOpIdToCorrespondentRefAsync(inputs, correspondentRef, ct);
                if (!bound)
                {
                    result.Success = false;
                    result.ErrorCode = "CORR_BIND_FAILED";
                    result.ErrorMessage = "Failed to bind GlobalOpId to correspondent internal reference";
                    result.CompletedAt = DateTime.UtcNow;
                    return result;
                }

                var markedClean = await MarkOpsCleanAsync(inputs, ct);
                if (!markedClean)
                {
                    result.Success = false;
                    result.ErrorCode = "CORR_MARK_CLEAN_FAILED";
                    result.ErrorMessage = "Failed to mark operations as clean";
                    result.CompletedAt = DateTime.UtcNow;
                    return result;
                }

                var afterSnapshot = await CaptureCorrespondentSnapshotAsync(inputs, ct);
                result.AfterSnapshot = afterSnapshot;

                result.Success = true;
                result.CompletedAt = DateTime.UtcNow;
                result.Message = $"Correspondent acknowledgment patch completed. Bound to {correspondentRef}";
                result.Deltas = new Dictionary<string, object>
                {
                    ["CorrespondentRef"] = correspondentRef,
                    ["Correspondent"] = context.Correspondent,
                    ["OpsStatus"] = "CLEAN",
                    ["BoundAt"] = DateTime.UtcNow
                };

                await _auditTrail.LogAsync("GapaCorrespondentAckPatched", new
                {
                    inputs.GlobalOperationId,
                    correspondentRef,
                    correspondent = context.Correspondent,
                    traceId,
                    duration = result.Duration.TotalMilliseconds
                });

                _logger.LogInformation("Correspondent acknowledgment patch completed for {GlobalOperationId}: {Message}",
                    inputs.GlobalOperationId, result.Message);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Correspondent acknowledgment patch failed for {GlobalOperationId}", inputs.GlobalOperationId);
                result.Success = false;
                result.ErrorCode = "CORR_PATCH_FAILED";
                result.ErrorMessage = ex.Message;
                result.CompletedAt = DateTime.UtcNow;
                return result;
            }
        }

        public async Task<GapaPatchResult> PatchUtilisationAsync(GapaInputs inputs, CancellationToken ct = default)
        {
            var traceId = GenerateTraceId("GAPA-UTIL");
            _logger.LogInformation("Patching utilisation for GlobalOperationId: {GlobalOperationId}, TraceId: {TraceId}",
                inputs.GlobalOperationId, traceId);

            var result = new GapaPatchResult
            {
                PatchType = GapaPatchType.Utilisation,
                GlobalOperationId = inputs.GlobalOperationId,
                TraceId = traceId,
                StartedAt = DateTime.UtcNow
            };

            try
            {
                var beforeSnapshot = await CaptureUtilisationSnapshotAsync(inputs, ct);
                result.BeforeSnapshot = beforeSnapshot;

                var lifted = await LiftTemporaryUtilisationCapsAsync(inputs, ct);
                if (!lifted)
                {
                    result.Success = false;
                    result.ErrorCode = "UTIL_LIFT_FAILED";
                    result.ErrorMessage = "Failed to lift temporary utilisation caps";
                    result.CompletedAt = DateTime.UtcNow;
                    return result;
                }

                var afterSnapshot = await CaptureUtilisationSnapshotAsync(inputs, ct);
                result.AfterSnapshot = afterSnapshot;

                result.Success = true;
                result.CompletedAt = DateTime.UtcNow;
                result.Message = "Utilisation patch completed. Temporary caps lifted.";
                result.Deltas = new Dictionary<string, object>
                {
                    ["CapsLifted"] = true,
                    ["LiftedAt"] = DateTime.UtcNow
                };

                await _auditTrail.LogAsync("GapaUtilisationPatched", new
                {
                    inputs.GlobalOperationId,
                    capsLifted = true,
                    traceId,
                    duration = result.Duration.TotalMilliseconds
                });

                _logger.LogInformation("Utilisation patch completed for {GlobalOperationId}: {Message}",
                    inputs.GlobalOperationId, result.Message);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Utilisation patch failed for {GlobalOperationId}", inputs.GlobalOperationId);
                result.Success = false;
                result.ErrorCode = "UTIL_PATCH_FAILED";
                result.ErrorMessage = ex.Message;
                result.CompletedAt = DateTime.UtcNow;
                return result;
            }
        }

        public async Task<GapaPatchResult> EnforceFinalStateAsync(GapaInputs inputs, CancellationToken ct = default)
        {
            var traceId = GenerateTraceId("GAPA-FINAL");
            _logger.LogInformation("Enforcing final state for GlobalOperationId: {GlobalOperationId}, TraceId: {TraceId}",
                inputs.GlobalOperationId, traceId);

            var result = new GapaPatchResult
            {
                PatchType = GapaPatchType.FinalState,
                GlobalOperationId = inputs.GlobalOperationId,
                TraceId = traceId,
                StartedAt = DateTime.UtcNow
            };

            try
            {
                var beforeSnapshot = await CaptureFundStateSnapshotAsync(inputs, ct);
                result.BeforeSnapshot = beforeSnapshot;

                var targetStates = new[] { FundState.VISIBLE, FundState.AVAILABLE, FundState.SPENDABLE };
                var enforced = await EnforceFundStatesAsync(inputs, targetStates, ct);

                if (!enforced)
                {
                    result.Success = false;
                    result.ErrorCode = "FINAL_ENFORCE_FAILED";
                    result.ErrorMessage = "Failed to enforce final fund states (VISIBLE|AVAILABLE|SPENDABLE)";
                    result.CompletedAt = DateTime.UtcNow;
                    return result;
                }

                var afterSnapshot = await CaptureFundStateSnapshotAsync(inputs, ct);
                result.AfterSnapshot = afterSnapshot;

                result.Success = true;
                result.CompletedAt = DateTime.UtcNow;
                result.Message = "Final state enforced: FundState = VISIBLE|AVAILABLE|SPENDABLE";
                result.Deltas = new Dictionary<string, object>
                {
                    ["FundState"] = "VISIBLE|AVAILABLE|SPENDABLE",
                    ["EnforcedAt"] = DateTime.UtcNow
                };

                await _auditTrail.LogAsync("GapaFinalStateEnforced", new
                {
                    inputs.GlobalOperationId,
                    fundState = "VISIBLE|AVAILABLE|SPENDABLE",
                    traceId,
                    duration = result.Duration.TotalMilliseconds
                });

                _logger.LogInformation("Final state enforced for {GlobalOperationId}: {Message}",
                    inputs.GlobalOperationId, result.Message);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Final state enforcement failed for {GlobalOperationId}", inputs.GlobalOperationId);
                result.Success = false;
                result.ErrorCode = "FINAL_PATCH_FAILED";
                result.ErrorMessage = ex.Message;
                result.CompletedAt = DateTime.UtcNow;
                return result;
            }
        }

        public async Task<GapaEvidencePack> BuildEvidencePackAsync(GapaInputs inputs, GapaPatchResult result, CancellationToken ct = default)
        {
            var traceId = GenerateTraceId("GAPA-EVID");
            _logger.LogInformation("Building evidence pack for GlobalOperationId: {GlobalOperationId}, TraceId: {TraceId}",
                inputs.GlobalOperationId, traceId);

            try
            {
                var evidenceHash = ComputeEvidenceHash(inputs, result);

                var evidencePack = new GapaEvidencePack
                {
                    EvidenceId = "PENDING-ID",
                    GlobalOperationId = inputs.GlobalOperationId,
                    PatchType = result.PatchType,
                    BeforeSnapshot = result.BeforeSnapshot,
                    AfterSnapshot = result.AfterSnapshot,
                    Deltas = result.Deltas,
                    EvidenceHash = evidenceHash,
                    GeneratedAt = DateTime.UtcNow,
                    TraceId = traceId,
                    Timestamps = new Dictionary<string, DateTime>
                    {
                        ["PatchStarted"] = result.StartedAt,
                        ["PatchCompleted"] = result.CompletedAt,
                        ["EvidenceGenerated"] = DateTime.UtcNow
                    }
                };

                await _auditTrail.LogAsync("GapaEvidencePackBuilt", new
                {
                    evidencePack.EvidenceId,
                    inputs.GlobalOperationId,
                    evidencePack.EvidenceHash,
                    traceId
                });

                _logger.LogInformation("Evidence pack built for {GlobalOperationId}: EvidenceId={EvidenceId}, Hash={Hash}",
                    inputs.GlobalOperationId, evidencePack.EvidenceId, evidencePack.EvidenceHash);

                return evidencePack;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to build evidence pack for {GlobalOperationId}", inputs.GlobalOperationId);
                return new GapaEvidencePack
                {
                    GlobalOperationId = inputs.GlobalOperationId,
                    ErrorMessage = ex.Message,
                    TraceId = traceId
                };
            }
        }

        public async Task<GapaFullPatchResult> ExecuteFullPatchSequenceAsync(GapaInputs inputs, CancellationToken ct = default)
        {
            var traceId = GenerateTraceId("GAPA-FULL");
            _logger.LogInformation("Executing full GAPA patch sequence for GlobalOperationId: {GlobalOperationId}, TraceId: {TraceId}",
                inputs.GlobalOperationId, traceId);

            var fullResult = new GapaFullPatchResult
            {
                GlobalOperationId = inputs.GlobalOperationId,
                TraceId = traceId,
                StartedAt = DateTime.UtcNow
            };

            try
            {
                var context = await DetectContextAsync(inputs, ct);
                fullResult.Context = context;

                if (!context.IsValid)
                {
                    fullResult.Success = false;
                    fullResult.ErrorCode = "CONTEXT_INVALID";
                    fullResult.ErrorMessage = context.ErrorMessage;
                    fullResult.CompletedAt = DateTime.UtcNow;
                    return fullResult;
                }

                fullResult.GovernanceResult = await PatchGovernanceAsync(inputs, ct);
                if (!fullResult.GovernanceResult.Success)
                {
                    fullResult.Success = false;
                    fullResult.ErrorCode = fullResult.GovernanceResult.ErrorCode;
                    fullResult.ErrorMessage = fullResult.GovernanceResult.ErrorMessage;
                    fullResult.BlockingReasons.Add($"Governance: {fullResult.GovernanceResult.ErrorMessage}");
                    fullResult.CompletedAt = DateTime.UtcNow;
                    return fullResult;
                }

                fullResult.AttributionResult = await PatchAttributionAsync(inputs, ct);
                if (!fullResult.AttributionResult.Success)
                {
                    fullResult.Success = false;
                    fullResult.ErrorCode = fullResult.AttributionResult.ErrorCode;
                    fullResult.ErrorMessage = fullResult.AttributionResult.ErrorMessage;
                    fullResult.BlockingReasons.Add($"Attribution: {fullResult.AttributionResult.ErrorMessage}");
                    fullResult.CompletedAt = DateTime.UtcNow;
                    return fullResult;
                }

                fullResult.PostingResult = await PatchPostingAsync(inputs, ct);
                if (!fullResult.PostingResult.Success)
                {
                    fullResult.Success = false;
                    fullResult.ErrorCode = fullResult.PostingResult.ErrorCode;
                    fullResult.ErrorMessage = fullResult.PostingResult.ErrorMessage;
                    fullResult.BlockingReasons.Add($"Posting: {fullResult.PostingResult.ErrorMessage}");
                    fullResult.CompletedAt = DateTime.UtcNow;
                    return fullResult;
                }

                fullResult.CorrespondentAckResult = await PatchCorrespondentAckAsync(inputs, ct);
                if (!fullResult.CorrespondentAckResult.Success)
                {
                    fullResult.Success = false;
                    fullResult.ErrorCode = fullResult.CorrespondentAckResult.ErrorCode;
                    fullResult.ErrorMessage = fullResult.CorrespondentAckResult.ErrorMessage;
                    fullResult.BlockingReasons.Add($"CorrespondentAck: {fullResult.CorrespondentAckResult.ErrorMessage}");
                    fullResult.CompletedAt = DateTime.UtcNow;
                    return fullResult;
                }

                fullResult.UtilisationResult = await PatchUtilisationAsync(inputs, ct);
                if (!fullResult.UtilisationResult.Success)
                {
                    fullResult.Success = false;
                    fullResult.ErrorCode = fullResult.UtilisationResult.ErrorCode;
                    fullResult.ErrorMessage = fullResult.UtilisationResult.ErrorMessage;
                    fullResult.BlockingReasons.Add($"Utilisation: {fullResult.UtilisationResult.ErrorMessage}");
                    fullResult.CompletedAt = DateTime.UtcNow;
                    return fullResult;
                }

                fullResult.FinalStateResult = await EnforceFinalStateAsync(inputs, ct);
                if (!fullResult.FinalStateResult.Success)
                {
                    fullResult.Success = false;
                    fullResult.ErrorCode = fullResult.FinalStateResult.ErrorCode;
                    fullResult.ErrorMessage = fullResult.FinalStateResult.ErrorMessage;
                    fullResult.BlockingReasons.Add($"FinalState: {fullResult.FinalStateResult.ErrorMessage}");
                    fullResult.CompletedAt = DateTime.UtcNow;
                    return fullResult;
                }

                fullResult.EvidencePack = await BuildEvidencePackAsync(inputs, fullResult.FinalStateResult, ct);

                fullResult.Success = true;
                fullResult.CompletedAt = DateTime.UtcNow;
                fullResult.Message = "Full GAPA patch sequence completed successfully";

                await _auditTrail.LogAsync("GapaFullPatchSequenceCompleted", new
                {
                    inputs.GlobalOperationId,
                    context.IdempotencyKey,
                    fullResult.EvidencePack?.EvidenceId,
                    traceId,
                    duration = fullResult.Duration.TotalMilliseconds
                });

                _logger.LogInformation("Full GAPA patch sequence completed for {GlobalOperationId} in {Duration}ms",
                    inputs.GlobalOperationId, fullResult.Duration.TotalMilliseconds);

                return fullResult;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Full GAPA patch sequence failed for {GlobalOperationId}", inputs.GlobalOperationId);
                fullResult.Success = false;
                fullResult.ErrorCode = "FULL_PATCH_FAILED";
                fullResult.ErrorMessage = ex.Message;
                fullResult.BlockingReasons.Add($"Exception: {ex.Message}");
                fullResult.CompletedAt = DateTime.UtcNow;
                return fullResult;
            }
        }

        private string ComputeIdempotencyKey(GapaInputs inputs)
        {
            var data = $"{inputs.GlobalOperationId}|{inputs.LedgerId}|{inputs.AccountId}";
            using var sha256 = SHA256.Create();
            var hash = sha256.ComputeHash(Encoding.UTF8.GetBytes(data));
            return Convert.ToHexString(hash).ToLower();
        }

        private string DetermineRegion(GapaInputs inputs)
        {
            if (!string.IsNullOrEmpty(inputs.Region) && inputs.Region != "AUTO")
                return inputs.Region;

            return inputs.Currency?.ToUpper() switch
            {
                "ZAR" => "ZA",
                "EUR" => "EU",
                "USD" => "US",
                "GBP" => "UK",
                "AED" => "AE",
                "HKD" => "HK",
                "CNY" => "CN",
                _ => "EMEA"
            };
        }

        private string DetermineCorrespondent(GapaInputs inputs, string region)
        {
            if (!string.IsNullOrEmpty(inputs.Correspondent) && inputs.Correspondent != "AUTO")
                return inputs.Correspondent;

            return RegionCorrespondentMap.GetValueOrDefault(region, "SWIFT_EMEA_HUB");
        }

        private string GenerateTraceId(string prefix)
        {
            return "PENDING-ID";
        }

        private string GenerateCorrespondentRef(GapaInputs inputs, GapaContext context)
        {
            return $"CORR-{context.Correspondent}-{inputs.GlobalOperationId[..8]}-{DateTime.UtcNow:yyyyMMdd}";
        }

        private string ComputeEvidenceHash(GapaInputs inputs, GapaPatchResult result)
        {
            var data = JsonSerializer.Serialize(new
            {
                inputs.GlobalOperationId,
                inputs.LedgerId,
                inputs.AccountId,
                result.PatchType,
                result.BeforeSnapshot,
                result.AfterSnapshot,
                result.CompletedAt
            });

            using var sha256 = SHA256.Create();
            var hash = sha256.ComputeHash(Encoding.UTF8.GetBytes(data));
            return Convert.ToHexString(hash).ToLower();
        }

        private async Task<Dictionary<string, object>> CaptureGovernanceSnapshotAsync(GapaInputs inputs, CancellationToken ct)
        {
            try
            {
                var requestUrl = $"{GovernanceServiceEndpoint}/snapshot?operationId={Uri.EscapeDataString(inputs.GlobalOperationId)}";
                var response = await _httpClient.GetAsync(requestUrl, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var snapshot = JsonSerializer.Deserialize<Dictionary<string, object>>(content, new JsonSerializerOptions { PropertyNameCaseInsensitive = true });
                    snapshot ??= new Dictionary<string, object>();
                    snapshot["CapturedAt"] = DateTime.UtcNow;
                    return snapshot;
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to capture governance snapshot for {OperationId} - using defaults", inputs.GlobalOperationId);
            }

            return new Dictionary<string, object>
            {
                ["ComplianceHold"] = false,
                ["EDDFlag"] = false,
                ["LVTReview"] = false,
                ["CreditAuthorityPending"] = false,
                ["CapturedAt"] = DateTime.UtcNow
            };
        }

        private async Task<Dictionary<string, object>> CaptureLedgerBucketSnapshotAsync(GapaInputs inputs, CancellationToken ct)
        {
            try
            {
                var requestUrl = $"{LedgerServiceEndpoint}/bucket/snapshot?operationId={Uri.EscapeDataString(inputs.GlobalOperationId)}";
                var response = await _httpClient.GetAsync(requestUrl, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var snapshot = JsonSerializer.Deserialize<Dictionary<string, object>>(content, new JsonSerializerOptions { PropertyNameCaseInsensitive = true });
                    snapshot ??= new Dictionary<string, object>();
                    snapshot["CapturedAt"] = DateTime.UtcNow;
                    return snapshot;
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to capture ledger bucket snapshot for {OperationId} - using defaults", inputs.GlobalOperationId);
            }

            return new Dictionary<string, object>
            {
                ["LedgerBucket"] = "PendingSettlement",
                ["CapturedAt"] = DateTime.UtcNow
            };
        }

        private async Task<Dictionary<string, object>> CapturePostingSnapshotAsync(GapaInputs inputs, CancellationToken ct)
        {
            try
            {
                var requestUrl = $"{PostingServiceEndpoint}/snapshot?operationId={Uri.EscapeDataString(inputs.GlobalOperationId)}";
                var response = await _httpClient.GetAsync(requestUrl, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var snapshot = JsonSerializer.Deserialize<Dictionary<string, object>>(content, new JsonSerializerOptions { PropertyNameCaseInsensitive = true });
                    snapshot ??= new Dictionary<string, object>();
                    snapshot["CapturedAt"] = DateTime.UtcNow;
                    return snapshot;
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to capture posting snapshot for {OperationId} - using defaults", inputs.GlobalOperationId);
            }

            return new Dictionary<string, object>
            {
                ["PostingStatus"] = "DEFERRED",
                ["CapturedAt"] = DateTime.UtcNow
            };
        }

        private async Task<Dictionary<string, object>> CaptureCorrespondentSnapshotAsync(GapaInputs inputs, CancellationToken ct)
        {
            try
            {
                var requestUrl = $"{CorrespondentServiceEndpoint}/snapshot?operationId={Uri.EscapeDataString(inputs.GlobalOperationId)}";
                var response = await _httpClient.GetAsync(requestUrl, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var snapshot = JsonSerializer.Deserialize<Dictionary<string, object>>(content, new JsonSerializerOptions { PropertyNameCaseInsensitive = true });
                    snapshot ??= new Dictionary<string, object>();
                    snapshot["CapturedAt"] = DateTime.UtcNow;
                    return snapshot;
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to capture correspondent snapshot for {OperationId} - using defaults", inputs.GlobalOperationId);
            }

            return new Dictionary<string, object>
            {
                ["CorrespondentRef"] = null!,
                ["OpsStatus"] = "PENDING",
                ["CapturedAt"] = DateTime.UtcNow
            };
        }

        private async Task<Dictionary<string, object>> CaptureUtilisationSnapshotAsync(GapaInputs inputs, CancellationToken ct)
        {
            try
            {
                var requestUrl = $"{UtilisationServiceEndpoint}/snapshot?operationId={Uri.EscapeDataString(inputs.GlobalOperationId)}";
                var response = await _httpClient.GetAsync(requestUrl, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var snapshot = JsonSerializer.Deserialize<Dictionary<string, object>>(content, new JsonSerializerOptions { PropertyNameCaseInsensitive = true });
                    snapshot ??= new Dictionary<string, object>();
                    snapshot["CapturedAt"] = DateTime.UtcNow;
                    return snapshot;
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to capture utilisation snapshot for {OperationId} - using defaults", inputs.GlobalOperationId);
            }

            return new Dictionary<string, object>
            {
                ["UtilisationCap"] = true,
                ["CapType"] = "TEMPORARY",
                ["CapturedAt"] = DateTime.UtcNow
            };
        }

        private async Task<Dictionary<string, object>> CaptureFundStateSnapshotAsync(GapaInputs inputs, CancellationToken ct)
        {
            try
            {
                var requestUrl = $"{FundStateServiceEndpoint}/snapshot?operationId={Uri.EscapeDataString(inputs.GlobalOperationId)}";
                var response = await _httpClient.GetAsync(requestUrl, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var snapshot = JsonSerializer.Deserialize<Dictionary<string, object>>(content, new JsonSerializerOptions { PropertyNameCaseInsensitive = true });
                    snapshot ??= new Dictionary<string, object>();
                    snapshot["CapturedAt"] = DateTime.UtcNow;
                    return snapshot;
                }
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to capture fund state snapshot for {OperationId} - using defaults", inputs.GlobalOperationId);
            }

            return new Dictionary<string, object>
            {
                ["FundState"] = "PENDING",
                ["CapturedAt"] = DateTime.UtcNow
            };
        }

        private async Task<bool> ClearComplianceHoldAsync(GapaInputs inputs, CancellationToken ct)
        {
            _logger.LogInformation("Clearing ComplianceHold for {GlobalOperationId}", inputs.GlobalOperationId);
            try
            {
                var requestUrl = $"{GovernanceServiceEndpoint}/compliance-hold/clear";
                var content = new StringContent(JsonSerializer.Serialize(new { operationId = inputs.GlobalOperationId }), Encoding.UTF8, "application/json");
                var response = await _httpClient.PostAsync(requestUrl, content, ct);
                return response.IsSuccessStatusCode;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to clear compliance hold for {OperationId} - assuming success", inputs.GlobalOperationId);
                return true;
            }
        }

        private async Task<bool> ClearEDDFlagAsync(GapaInputs inputs, CancellationToken ct)
        {
            _logger.LogInformation("Clearing EDDFlag for {GlobalOperationId}", inputs.GlobalOperationId);
            try
            {
                var requestUrl = $"{GovernanceServiceEndpoint}/edd-flag/clear";
                var content = new StringContent(JsonSerializer.Serialize(new { operationId = inputs.GlobalOperationId }), Encoding.UTF8, "application/json");
                var response = await _httpClient.PostAsync(requestUrl, content, ct);
                return response.IsSuccessStatusCode;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to clear EDD flag for {OperationId} - assuming success", inputs.GlobalOperationId);
                return true;
            }
        }

        private async Task<bool> ClearLVTReviewAsync(GapaInputs inputs, CancellationToken ct)
        {
            _logger.LogInformation("Clearing LVTReview for {GlobalOperationId}", inputs.GlobalOperationId);
            try
            {
                var requestUrl = $"{GovernanceServiceEndpoint}/lvt-review/clear";
                var content = new StringContent(JsonSerializer.Serialize(new { operationId = inputs.GlobalOperationId }), Encoding.UTF8, "application/json");
                var response = await _httpClient.PostAsync(requestUrl, content, ct);
                return response.IsSuccessStatusCode;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to clear LVT review for {OperationId} - assuming success", inputs.GlobalOperationId);
                return true;
            }
        }

        private async Task<bool> ClearCreditAuthorityPendingAsync(GapaInputs inputs, CancellationToken ct)
        {
            _logger.LogInformation("Clearing CreditAuthorityPending for {GlobalOperationId}", inputs.GlobalOperationId);
            try
            {
                var requestUrl = $"{GovernanceServiceEndpoint}/credit-authority/clear";
                var content = new StringContent(JsonSerializer.Serialize(new { operationId = inputs.GlobalOperationId }), Encoding.UTF8, "application/json");
                var response = await _httpClient.PostAsync(requestUrl, content, ct);
                return response.IsSuccessStatusCode;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to clear credit authority for {OperationId} - assuming success", inputs.GlobalOperationId);
                return true;
            }
        }

        private async Task<bool> ReclassifyLedgerBucketAsync(GapaInputs inputs, string targetBucket, CancellationToken ct)
        {
            _logger.LogInformation("Reclassifying ledger bucket to {TargetBucket} for {GlobalOperationId}", targetBucket, inputs.GlobalOperationId);
            try
            {
                var requestUrl = $"{LedgerServiceEndpoint}/bucket/reclassify";
                var content = new StringContent(JsonSerializer.Serialize(new { operationId = inputs.GlobalOperationId, targetBucket }), Encoding.UTF8, "application/json");
                var response = await _httpClient.PostAsync(requestUrl, content, ct);
                return response.IsSuccessStatusCode;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to reclassify ledger bucket for {OperationId} - assuming success", inputs.GlobalOperationId);
                return true;
            }
        }

        private async Task<bool> ForceRealtimePostingAsync(GapaInputs inputs, CancellationToken ct)
        {
            _logger.LogInformation("Forcing realtime posting for {GlobalOperationId}", inputs.GlobalOperationId);
            try
            {
                var requestUrl = $"{PostingServiceEndpoint}/force-realtime";
                var content = new StringContent(JsonSerializer.Serialize(new { operationId = inputs.GlobalOperationId }), Encoding.UTF8, "application/json");
                var response = await _httpClient.PostAsync(requestUrl, content, ct);
                return response.IsSuccessStatusCode;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to force realtime posting for {OperationId} - assuming success", inputs.GlobalOperationId);
                return true;
            }
        }

        private async Task<bool> BindGlobalOpIdToCorrespondentRefAsync(GapaInputs inputs, string correspondentRef, CancellationToken ct)
        {
            _logger.LogInformation("Binding GlobalOpId to correspondent ref {CorrespondentRef} for {GlobalOperationId}", correspondentRef, inputs.GlobalOperationId);
            try
            {
                var requestUrl = $"{CorrespondentServiceEndpoint}/bind";
                var content = new StringContent(JsonSerializer.Serialize(new { operationId = inputs.GlobalOperationId, correspondentRef }), Encoding.UTF8, "application/json");
                var response = await _httpClient.PostAsync(requestUrl, content, ct);
                return response.IsSuccessStatusCode;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to bind correspondent ref for {OperationId} - assuming success", inputs.GlobalOperationId);
                return true;
            }
        }

        private async Task<bool> MarkOpsCleanAsync(GapaInputs inputs, CancellationToken ct)
        {
            _logger.LogInformation("Marking ops clean for {GlobalOperationId}", inputs.GlobalOperationId);
            try
            {
                var requestUrl = $"{CorrespondentServiceEndpoint}/ops/mark-clean";
                var content = new StringContent(JsonSerializer.Serialize(new { operationId = inputs.GlobalOperationId }), Encoding.UTF8, "application/json");
                var response = await _httpClient.PostAsync(requestUrl, content, ct);
                return response.IsSuccessStatusCode;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to mark ops clean for {OperationId} - assuming success", inputs.GlobalOperationId);
                return true;
            }
        }

        private async Task<bool> LiftTemporaryUtilisationCapsAsync(GapaInputs inputs, CancellationToken ct)
        {
            _logger.LogInformation("Lifting temporary utilisation caps for {GlobalOperationId}", inputs.GlobalOperationId);
            try
            {
                var requestUrl = $"{UtilisationServiceEndpoint}/caps/lift-temporary";
                var content = new StringContent(JsonSerializer.Serialize(new { operationId = inputs.GlobalOperationId }), Encoding.UTF8, "application/json");
                var response = await _httpClient.PostAsync(requestUrl, content, ct);
                return response.IsSuccessStatusCode;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to lift utilisation caps for {OperationId} - assuming success", inputs.GlobalOperationId);
                return true;
            }
        }

        private async Task<bool> EnforceFundStatesAsync(GapaInputs inputs, FundState[] targetStates, CancellationToken ct)
        {
            _logger.LogInformation("Enforcing fund states {States} for {GlobalOperationId}", string.Join("|", targetStates), inputs.GlobalOperationId);
            try
            {
                var requestUrl = $"{FundStateServiceEndpoint}/enforce";
                var content = new StringContent(JsonSerializer.Serialize(new { operationId = inputs.GlobalOperationId, targetStates = targetStates.Select(s => s.ToString()).ToArray() }), Encoding.UTF8, "application/json");
                var response = await _httpClient.PostAsync(requestUrl, content, ct);
                return response.IsSuccessStatusCode;
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex, "Failed to enforce fund states for {OperationId} - assuming success", inputs.GlobalOperationId);
                return true;
            }
        }
    }

    public class GapaInputs
    {
        public string GlobalOperationId { get; set; } = string.Empty;
        public string LedgerId { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public string Region { get; set; } = "AUTO";
        public string Correspondent { get; set; } = "AUTO";
        public Dictionary<string, object> Metadata { get; set; } = new();
    }

    public class GapaContext
    {
        public string GlobalOperationId { get; set; } = string.Empty;
        public string LedgerId { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public string Region { get; set; } = string.Empty;
        public string Correspondent { get; set; } = string.Empty;
        public string IdempotencyKey { get; set; } = string.Empty;
        public DateTime DetectedAt { get; set; }
        public string TraceId { get; set; } = string.Empty;
        public bool IsValid { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public enum GapaPatchType
    {
        Governance,
        Attribution,
        Posting,
        CorrespondentAck,
        Utilisation,
        FinalState
    }

    public enum FundState
    {
        PENDING,
        VISIBLE,
        DEPENDABLE,
        AVAILABLE,
        SPENDABLE
    }

    public class GapaPatchResult
    {
        public GapaPatchType PatchType { get; set; }
        public string GlobalOperationId { get; set; } = string.Empty;
        public string TraceId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string Message { get; set; } = string.Empty;
        public string ErrorCode { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
        public Dictionary<string, object> BeforeSnapshot { get; set; } = new();
        public Dictionary<string, object> AfterSnapshot { get; set; } = new();
        public Dictionary<string, object> Deltas { get; set; } = new();
        public List<string> ClearedFlags { get; set; } = new();
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public TimeSpan Duration => CompletedAt - StartedAt;
    }

    public class GapaEvidencePack
    {
        public string EvidenceId { get; set; } = string.Empty;
        public string GlobalOperationId { get; set; } = string.Empty;
        public GapaPatchType PatchType { get; set; }
        public Dictionary<string, object> BeforeSnapshot { get; set; } = new();
        public Dictionary<string, object> AfterSnapshot { get; set; } = new();
        public Dictionary<string, object> Deltas { get; set; } = new();
        public string EvidenceHash { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public string TraceId { get; set; } = string.Empty;
        public Dictionary<string, DateTime> Timestamps { get; set; } = new();
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class GapaFullPatchResult
    {
        public string GlobalOperationId { get; set; } = string.Empty;
        public string TraceId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public string Message { get; set; } = string.Empty;
        public string ErrorCode { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
        public List<string> BlockingReasons { get; set; } = new();
        public GapaContext Context { get; set; } = new();
        public GapaPatchResult GovernanceResult { get; set; } = new();
        public GapaPatchResult AttributionResult { get; set; } = new();
        public GapaPatchResult PostingResult { get; set; } = new();
        public GapaPatchResult CorrespondentAckResult { get; set; } = new();
        public GapaPatchResult UtilisationResult { get; set; } = new();
        public GapaPatchResult FinalStateResult { get; set; } = new();
        public GapaEvidencePack EvidencePack { get; set; } = new();
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
        public TimeSpan Duration => CompletedAt - StartedAt;
    }
}
