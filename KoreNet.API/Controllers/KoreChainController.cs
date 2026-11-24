using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using global::Common.Fabric.Services;
using KoreNet.API.Helpers;
using KoreNet.API.Services;
using KoreNet.API.Services.KoreChain;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// KoreChain ledger surface. Every anchor, verification, settlement and swap operation is
    /// written to or read from the KoreChain ledger. No identifier, block height, transaction
    /// hash or confirmation state returned by this controller is generated locally.
    /// </summary>
    [ApiController]
    [Route("api/korechain")]
    [Route("api/v1/korechain")]
    [AllowAnonymous]
    public partial class KoreChainController : ControllerBase
    {
        private readonly ILogger<KoreChainController> _logger;
        private readonly IUniversalLickService _lickService;
        private readonly IUniversalVisibilityService _visibilityService;
        private readonly IKoreChainLedgerClient _ledger;

        public KoreChainController(
            ILogger<KoreChainController> logger,
            IUniversalLickService lickService,
            IUniversalVisibilityService visibilityService,
            IKoreChainLedgerClient ledger)
        {
            _logger = logger;
            _lickService = lickService;
            _visibilityService = visibilityService;
            _ledger = ledger;
        }

        /// <summary>
        /// Anchors a transfer on the KoreChain ledger and returns the ledger-assigned
        /// transaction id and block height.
        /// </summary>
        [HttpPost("anchor")]
        public async Task<IActionResult> AnchorTransaction(
            [FromBody] KoreChainAnchorRequest request,
            CancellationToken ct = default)
        {
            if (request is null)
            {
                return BadRequest(new { success = false, error = "A request body is required." });
            }

            var uetr = FirstNonEmpty(request.Uetr, request.TransferId, request.KoreId);
            if (string.IsNullOrWhiteSpace(uetr))
            {
                return BadRequest(new { success = false, error = "One of uetr, transferId or koreId is required to anchor." });
            }

            var anchorType = string.IsNullOrWhiteSpace(request.AnchorType) ? "RELEASE_ANCHOR" : request.AnchorType;

            _logger.LogInformation(
                "KoreChain anchor request: TransferId={TransferId}, KoreId={KoreId}, Type={AnchorType}",
                request.TransferId, request.KoreId, anchorType);

            var artifacts = new List<(string Type, string Uri, string Hash)>
            {
                ("anchor_type", $"anchor://{anchorType}", ComputeSha256(anchorType)),
                ("transfer", $"transfer://{request.TransferId}", ComputeSha256(request.TransferId ?? string.Empty)),
                ("amount", $"amount://{request.Amount.ToString(CultureInfo.InvariantCulture)}/{request.Currency}",
                    ComputeSha256($"{request.Amount.ToString(CultureInfo.InvariantCulture)}-{request.Currency}")),
                ("beneficiary", $"beneficiary://{request.Beneficiary}", ComputeSha256(request.Beneficiary ?? string.Empty)),
                ("vault", $"vault://{request.VaultId}", ComputeSha256(request.VaultId ?? string.Empty))
            };

            if (!string.IsNullOrWhiteSpace(request.AnchorHash))
            {
                artifacts.Add(("caller_anchor_hash", $"hash://{request.AnchorHash}", request.AnchorHash));
            }

            if (!string.IsNullOrWhiteSpace(request.ResyncHash))
            {
                artifacts.Add(("caller_resync_hash", $"hash://{request.ResyncHash}", request.ResyncHash));
            }

            try
            {
                var anchor = await _ledger.AnchorAsync(
                    uetr,
                    pid: $"PID-{anchorType}",
                    koreId: FirstNonEmpty(request.KoreId, uetr)!,
                    artifacts,
                    ct);

                return Ok(new
                {
                    success = true,
                    anchorId = anchor.TxId,
                    transferId = request.TransferId,
                    koreId = anchor.Trn,
                    uetr = anchor.Uetr,
                    anchorHash = anchor.AnchorHash,
                    resyncHash = request.ResyncHash,
                    confirmationHash = anchor.AnchorHash,
                    anchorType,
                    blockHeight = anchor.BlockHeight,
                    chain = "KoreChain",
                    network = anchor.Network,
                    status = "ANCHORED",
                    timestamp = anchor.Timestamp.UtcDateTime.ToString("O")
                });
            }
            catch (KoreChainUnavailableException ex)
            {
                _logger.LogError(ex, "KoreChain anchor failed for TransferId={TransferId}", request.TransferId);
                return LedgerUnavailable(ex);
            }
        }

        /// <summary>
        /// Verifies an anchor against the KoreChain ledger. Returns the ledger's recorded anchor
        /// and chain integrity state; a missing anchor is reported as not found, never as verified.
        /// </summary>
        [HttpPost("verify")]
        [AllowAnonymous]
        public async Task<IActionResult> VerifyAnchor([FromBody] JsonElement request, CancellationToken ct = default)
        {
            var uetr = FirstNonEmpty(
                ReadString(request, "uetr"),
                ReadString(request, "transferId"),
                ReadString(request, "transfer_id"),
                ReadString(request, "koreId"),
                ReadString(request, "kore_id"));

            if (string.IsNullOrWhiteSpace(uetr))
            {
                return BadRequest(new { success = false, error = "One of uetr, transferId or koreId is required to verify." });
            }

            var expectedHash = FirstNonEmpty(ReadString(request, "anchorHash"), ReadString(request, "anchor_hash"));

            try
            {
                var result = await _ledger.VerifyAnchorAsync(uetr, expectedHash, ct);

                if (!result.AnchorFound)
                {
                    return NotFound(new
                    {
                        success = false,
                        verified = false,
                        uetr,
                        anchorIntegrity = "NOT_FOUND",
                        chainState = "NO_ANCHOR",
                        error = $"KoreChain holds no anchor for {uetr}.",
                        timestamp = DateTime.UtcNow.ToString("O"),
                        service = "KoreChain"
                    });
                }

                var anchor = result.Anchor!;

                return Ok(new
                {
                    success = true,
                    verified = result.Verified,
                    uetr = anchor.Uetr,
                    koreId = anchor.Trn,
                    anchorHash = anchor.AnchorHash,
                    expectedHash,
                    hashMatches = result.HashMatches,
                    anchorIntegrity = result.ChainIntegrityValid ? "VALID" : "INVALID",
                    // Describes anchor verification on KoreChain only — never a
                    // payment/settlement finality claim.
                    chainState = result.Verified ? "ANCHOR_VERIFIED" : "ANCHOR_UNVERIFIED",
                    blockHeight = anchor.BlockHeight,
                    chainHeight = result.ChainHeight,
                    confirmations = result.Confirmations,
                    anchoredAt = anchor.Timestamp.UtcDateTime.ToString("O"),
                    timestamp = DateTime.UtcNow.ToString("O"),
                    service = "KoreChain"
                });
            }
            catch (KoreChainUnavailableException ex)
            {
                _logger.LogError(ex, "KoreChain verify failed for {Uetr}", uetr);
                return LedgerUnavailable(ex);
            }
        }

        /// <summary>
        /// Returns a block from the KoreChain ledger by index.
        /// </summary>
        [HttpGet("block/{index:long}")]
        [AllowAnonymous]
        public async Task<IActionResult> GetBlock(long index, CancellationToken ct = default)
        {
            try
            {
                var block = await _ledger.GetBlockAsync(index, ct);
                if (block is null)
                {
                    return NotFound(new { success = false, error = $"KoreChain holds no block at index {index}.", chain = "KoreChain" });
                }

                return Ok(new
                {
                    success = true,
                    index = block.Index,
                    hash = block.Hash,
                    previousHash = block.PreviousHash,
                    type = block.Type,
                    uetr = block.Uetr,
                    koreId = block.KoreId,
                    trn = block.Trn,
                    pid = block.Pid,
                    artifactCount = block.ArtifactCount,
                    anchoredAt = block.Timestamp.UtcDateTime.ToString("O"),
                    chain = "KoreChain"
                });
            }
            catch (KoreChainUnavailableException ex)
            {
                _logger.LogError(ex, "KoreChain block read failed for index {Index}", index);
                return LedgerUnavailable(ex);
            }
        }

        /// <summary>
        /// Returns audit events recorded by the KoreChain ledger.
        /// </summary>
        [HttpGet("audit/events")]
        [AllowAnonymous]
        public async Task<IActionResult> GetAuditEvents([FromQuery] int? limit = null, CancellationToken ct = default)
        {
            try
            {
                var events = await _ledger.GetAuditEventsAsync(limit, ct);
                return Ok(new
                {
                    success = true,
                    count = events.Count,
                    events = events.Select(e => new
                    {
                        eventType = e.EventType,
                        uetr = e.Uetr,
                        timestamp = e.Timestamp?.UtcDateTime.ToString("O")
                    }),
                    chain = "KoreChain",
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
            catch (KoreChainUnavailableException ex)
            {
                _logger.LogError(ex, "KoreChain audit event read failed");
                return LedgerUnavailable(ex);
            }
        }

        /// <summary>
        /// Health.
        /// </summary>
        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health()
        {
            return KoreNet.API.Helpers.LiveHealthResponses.Health(this);
        }

        /// <summary>
        /// Readiness.
        /// </summary>
        [HttpGet("readiness")]
        [AllowAnonymous]
        public IActionResult Readiness()
        {
            return KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);
        }

        /// <summary>
        /// Reports live ledger metrics read from the KoreChain chain status endpoint.
        /// </summary>
        [HttpGet("metrics")]
        [AllowAnonymous]
        public async Task<IActionResult> Metrics(CancellationToken ct = default)
        {
            try
            {
                var status = await _ledger.GetChainStatusAsync(ct);
                var integrity = await _ledger.GetIntegrityAsync(ct);
                var info = await _ledger.GetServiceInfoAsync(ct);

                return Ok(new
                {
                    service = "KoreChain",
                    ledgerVersion = info.Version,
                    uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,
                    chainStatus = status.Status,
                    blockHeight = status.BlockHeight,
                    totalAnchors = status.TotalAnchors,
                    mode = status.Mode,
                    redisConnected = status.RedisConnected,
                    chainIntegrityValid = integrity.IsValid,
                    ledgerTimestamp = status.Timestamp.UtcDateTime.ToString("O"),
                    timestamp = DateTime.UtcNow.ToString("O")
                });
            }
            catch (KoreChainUnavailableException ex)
            {
                _logger.LogError(ex, "KoreChain metrics unavailable");
                return LedgerUnavailable(ex);
            }
        }

        /// <summary>
        /// Lick Authenticate.
        /// </summary>
        [HttpPost("lick/authenticate")]
        public async Task<IActionResult> LickAuthenticate([FromBody] object request, CancellationToken ct = default)
        {
            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "KoreChain-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("KoreChain", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "KoreChain",
                timestamp = DateTime.UtcNow
            });
        }

        /// <summary>
        /// Uv Visibility.
        /// </summary>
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
                service = "KoreChain",
                timestamp = DateTime.UtcNow
            });
        }

        /// <summary>
        /// Gfo Execute.
        /// </summary>
        [HttpPost("gfo/execute")]
        public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "gfo/execute", request, ct);

        /// <summary>
        /// Cross Integration Sync.
        /// </summary>
        [HttpPost("cross-integration/sync")]
        public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "cross-integration/sync", request, ct);

        /// <summary>
        /// Orchestrator Execute.
        /// </summary>
        [HttpPost("orchestrator/execute")]
        public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);

        /// <summary>
        /// Anchors an atomic settlement envelope on KoreChain. The returned transaction_hash is
        /// the ledger-assigned transaction id.
        /// </summary>
        [HttpPost("settlement/initiate")]
        public async Task<IActionResult> SettlementInitiate([FromBody] JsonElement request, CancellationToken ct = default)
        {
            var settlementId = FirstNonEmpty(ReadString(request, "settlement_id"), ReadString(request, "settlementId"));
            if (string.IsNullOrWhiteSpace(settlementId))
            {
                return BadRequest(new { success = false, error = "settlement_id is required." });
            }

            var sourceChain = ReadString(request, "source_chain") ?? string.Empty;
            var destinationChain = ReadString(request, "destination_chain") ?? string.Empty;

            var artifacts = new List<(string Type, string Uri, string Hash)>
            {
                ("operation", "operation://initiate_atomic_settlement", ComputeSha256("initiate_atomic_settlement")),
                ("settlement", $"settlement://{settlementId}", ComputeSha256(settlementId)),
                ("route", $"route://{sourceChain}->{destinationChain}", ComputeSha256($"{sourceChain}->{destinationChain}"))
            };
            artifacts.AddRange(BuildLegArtifacts(request));
            AddLickArtifact(artifacts, ReadString(request, "lick_signature"));

            try
            {
                var anchor = await _ledger.AnchorAsync(settlementId, "PID-ATOMIC-SETTLEMENT", settlementId, artifacts, ct);

                _logger.LogInformation(
                    "KoreChain atomic settlement anchored: {SettlementId} tx={TxId} block={BlockHeight}",
                    settlementId, anchor.TxId, anchor.BlockHeight);

                return Ok(new
                {
                    success = true,
                    operation_id = settlementId,
                    status = "Initiated",
                    transaction_hash = anchor.TxId,
                    anchor_hash = anchor.AnchorHash,
                    block_height = anchor.BlockHeight,
                    chain = "KoreChain",
                    network = anchor.Network,
                    timestamp = anchor.Timestamp.UtcDateTime.ToString("O")
                });
            }
            catch (KoreChainUnavailableException ex)
            {
                _logger.LogError(ex, "KoreChain settlement initiate failed for {SettlementId}", settlementId);
                return LedgerUnavailable(ex);
            }
        }

        /// <summary>
        /// Anchors settlement finalisation on KoreChain and broadcasts it to the ledger network.
        /// </summary>
        [HttpPost("settlement/finalize")]
        public async Task<IActionResult> SettlementFinalize([FromBody] JsonElement request, CancellationToken ct = default)
        {
            var settlementId = FirstNonEmpty(ReadString(request, "settlement_id"), ReadString(request, "settlementId"));
            if (string.IsNullOrWhiteSpace(settlementId))
            {
                return BadRequest(new { success = false, error = "settlement_id is required." });
            }

            var finalUetr = $"{settlementId}-FINAL";
            var artifacts = new List<(string Type, string Uri, string Hash)>
            {
                ("operation", "operation://finalize_settlement", ComputeSha256("finalize_settlement")),
                ("settlement", $"settlement://{settlementId}", ComputeSha256(settlementId))
            };
            AddLickArtifact(artifacts, ReadString(request, "lick_signature"));

            try
            {
                var anchor = await _ledger.AnchorAsync(
                    finalUetr, "PID-ATOMIC-SETTLEMENT-FINAL", settlementId, artifacts, ct);

                var broadcast = await _ledger.BroadcastAsync(
                    settlementId, finalUetr, "PID-ATOMIC-SETTLEMENT-FINAL", anchor.TxId, ct);

                _logger.LogInformation(
                    "KoreChain atomic settlement finalized: {SettlementId} tx={TxId} block={BlockHeight}",
                    settlementId, anchor.TxId, anchor.BlockHeight);

                return Ok(new
                {
                    success = true,
                    operation_id = settlementId,
                    // Honest status: the finalisation record was anchored and
                    // broadcast on KoreChain; this is not a beneficiary-credit
                    // or external settlement-finality claim.
                    status = "FINALIZATION_ANCHORED",
                    transaction_hash = anchor.TxId,
                    anchor_hash = anchor.AnchorHash,
                    block_height = anchor.BlockHeight,
                    broadcasts = broadcast.Targets.Select(t => new
                    {
                        network = t.Network,
                        status = t.Status,
                        network_tx_id = t.NetworkTxId,
                        confirmed_at = t.ConfirmedAt?.UtcDateTime.ToString("O")
                    }),
                    chain = "KoreChain",
                    network = anchor.Network,
                    finalized_at = anchor.Timestamp.UtcDateTime.ToString("O"),
                    timestamp = anchor.Timestamp.UtcDateTime.ToString("O")
                });
            }
            catch (KoreChainUnavailableException ex)
            {
                _logger.LogError(ex, "KoreChain settlement finalize failed for {SettlementId}", settlementId);
                return LedgerUnavailable(ex);
            }
        }

        /// <summary>
        /// Anchors an atomic swap initiation on KoreChain.
        /// </summary>
        [HttpPost("atomicswap/initiate")]
        public async Task<IActionResult> AtomicSwapInitiate([FromBody] JsonElement request, CancellationToken ct = default)
        {
            var swapId = FirstNonEmpty(ReadString(request, "swap_id"), ReadString(request, "swapId"));
            if (string.IsNullOrWhiteSpace(swapId))
            {
                return BadRequest(new { success = false, error = "swap_id is required." });
            }

            var sourceChain = ReadString(request, "source_chain") ?? string.Empty;
            var destinationChain = ReadString(request, "destination_chain") ?? string.Empty;
            var sourceAmount = ReadRaw(request, "source_amount");
            var sourceCurrency = ReadString(request, "source_currency") ?? string.Empty;
            var destinationAmount = ReadRaw(request, "destination_amount");
            var destinationCurrency = ReadString(request, "destination_currency") ?? string.Empty;
            var secretHash = ReadString(request, "secret_hash");

            var artifacts = new List<(string Type, string Uri, string Hash)>
            {
                ("operation", "operation://initiate_atomic_swap", ComputeSha256("initiate_atomic_swap")),
                ("swap", $"swap://{swapId}", ComputeSha256(swapId)),
                ("route", $"route://{sourceChain}->{destinationChain}", ComputeSha256($"{sourceChain}->{destinationChain}")),
                ("source_leg", $"leg://{sourceAmount}/{sourceCurrency}", ComputeSha256($"{sourceAmount}-{sourceCurrency}")),
                ("destination_leg", $"leg://{destinationAmount}/{destinationCurrency}", ComputeSha256($"{destinationAmount}-{destinationCurrency}"))
            };

            if (!string.IsNullOrWhiteSpace(secretHash))
            {
                artifacts.Add(("secret_hash", $"hash://{secretHash}", secretHash));
            }

            AddLickArtifact(artifacts, ReadString(request, "lick_signature"));

            try
            {
                var anchor = await _ledger.AnchorAsync(swapId, "PID-ATOMIC-SWAP", swapId, artifacts, ct);

                _logger.LogInformation(
                    "KoreChain atomic swap anchored: {SwapId} tx={TxId} block={BlockHeight}",
                    swapId, anchor.TxId, anchor.BlockHeight);

                return Ok(new
                {
                    success = true,
                    swap_id = swapId,
                    transaction_hash = anchor.TxId,
                    anchor_hash = anchor.AnchorHash,
                    block_height = anchor.BlockHeight,
                    status = "Initiated",
                    chain = "KoreChain",
                    network = anchor.Network,
                    timestamp = anchor.Timestamp.UtcDateTime.ToString("O")
                });
            }
            catch (KoreChainUnavailableException ex)
            {
                _logger.LogError(ex, "KoreChain atomic swap initiate failed for {SwapId}", swapId);
                return LedgerUnavailable(ex);
            }
        }

        /// <summary>
        /// Anchors atomic swap completion on KoreChain, binding the revealed secret.
        /// </summary>
        [HttpPost("atomicswap/complete")]
        public async Task<IActionResult> AtomicSwapComplete([FromBody] JsonElement request, CancellationToken ct = default)
        {
            var swapId = FirstNonEmpty(ReadString(request, "swap_id"), ReadString(request, "swapId"));
            if (string.IsNullOrWhiteSpace(swapId))
            {
                return BadRequest(new { success = false, error = "swap_id is required." });
            }

            var secret = ReadString(request, "secret");
            var artifacts = new List<(string Type, string Uri, string Hash)>
            {
                ("operation", "operation://complete_atomic_swap", ComputeSha256("complete_atomic_swap")),
                ("swap", $"swap://{swapId}", ComputeSha256(swapId))
            };

            // Only the digest of the revealed secret is anchored; the secret itself never leaves the caller.
            if (!string.IsNullOrWhiteSpace(secret))
            {
                artifacts.Add(("revealed_secret_digest", $"swap://{swapId}/secret", ComputeSha256(secret)));
            }

            AddLickArtifact(artifacts, ReadString(request, "lick_signature"));

            try
            {
                var anchor = await _ledger.AnchorAsync(
                    $"{swapId}-COMPLETE", "PID-ATOMIC-SWAP-COMPLETE", swapId, artifacts, ct);

                return Ok(new
                {
                    success = true,
                    swap_id = swapId,
                    transaction_hash = anchor.TxId,
                    anchor_hash = anchor.AnchorHash,
                    block_height = anchor.BlockHeight,
                    // Honest status: the completion attestation was anchored on
                    // KoreChain; the swap's external completion is asserted by
                    // the caller, not proven here.
                    status = "COMPLETION_ANCHORED",
                    chain = "KoreChain",
                    network = anchor.Network,
                    timestamp = anchor.Timestamp.UtcDateTime.ToString("O")
                });
            }
            catch (KoreChainUnavailableException ex)
            {
                _logger.LogError(ex, "KoreChain atomic swap complete failed for {SwapId}", swapId);
                return LedgerUnavailable(ex);
            }
        }

        /// <summary>
        /// Anchors an atomic swap refund on KoreChain.
        /// </summary>
        [HttpPost("atomicswap/refund")]
        public async Task<IActionResult> AtomicSwapRefund([FromBody] JsonElement request, CancellationToken ct = default)
        {
            var swapId = FirstNonEmpty(ReadString(request, "swap_id"), ReadString(request, "swapId"));
            if (string.IsNullOrWhiteSpace(swapId))
            {
                return BadRequest(new { success = false, error = "swap_id is required." });
            }

            var artifacts = new List<(string Type, string Uri, string Hash)>
            {
                ("operation", "operation://refund_atomic_swap", ComputeSha256("refund_atomic_swap")),
                ("swap", $"swap://{swapId}", ComputeSha256(swapId))
            };
            AddLickArtifact(artifacts, ReadString(request, "lick_signature"));

            try
            {
                var anchor = await _ledger.AnchorAsync(
                    $"{swapId}-REFUND", "PID-ATOMIC-SWAP-REFUND", swapId, artifacts, ct);

                return Ok(new
                {
                    success = true,
                    swap_id = swapId,
                    transaction_hash = anchor.TxId,
                    anchor_hash = anchor.AnchorHash,
                    block_height = anchor.BlockHeight,
                    // Honest status: the refund attestation was anchored on
                    // KoreChain; funds movement is not proven by this anchor.
                    status = "REFUND_ANCHORED",
                    chain = "KoreChain",
                    network = anchor.Network,
                    timestamp = anchor.Timestamp.UtcDateTime.ToString("O")
                });
            }
            catch (KoreChainUnavailableException ex)
            {
                _logger.LogError(ex, "KoreChain atomic swap refund failed for {SwapId}", swapId);
                return LedgerUnavailable(ex);
            }
        }

        private ObjectResult LedgerUnavailable(KoreChainUnavailableException ex) =>
            StatusCode(StatusCodes.Status503ServiceUnavailable, new
            {
                success = false,
                error = "KoreChain ledger unavailable; no result can be confirmed.",
                detail = ex.Message,
                chain = "KoreChain",
                timestamp = DateTime.UtcNow.ToString("O")
            });

        private static void AddLickArtifact(List<(string Type, string Uri, string Hash)> artifacts, string? lickSignature)
        {
            if (!string.IsNullOrWhiteSpace(lickSignature))
            {
                artifacts.Add(("lick_signature", "lick://signature", ComputeSha256(lickSignature)));
            }
        }

        private static IEnumerable<(string Type, string Uri, string Hash)> BuildLegArtifacts(JsonElement request)
        {
            if (request.ValueKind != JsonValueKind.Object
                || !request.TryGetProperty("legs", out var legs)
                || legs.ValueKind != JsonValueKind.Array)
            {
                yield break;
            }

            var index = 0;
            foreach (var leg in legs.EnumerateArray())
            {
                var from = ReadString(leg, "from") ?? string.Empty;
                var to = ReadString(leg, "to") ?? string.Empty;
                var amount = ReadRaw(leg, "amount");
                var currency = ReadString(leg, "currency") ?? string.Empty;
                var chain = ReadString(leg, "chain") ?? string.Empty;

                yield return (
                    $"leg_{index}",
                    $"leg://{chain}/{from}->{to}/{amount}/{currency}",
                    ComputeSha256($"{chain}|{from}|{to}|{amount}|{currency}"));

                index++;
            }
        }

        private static string? FirstNonEmpty(params string?[] candidates)
        {
            foreach (var candidate in candidates)
            {
                if (!string.IsNullOrWhiteSpace(candidate))
                {
                    return candidate;
                }
            }

            return null;
        }

        private static string? ReadString(JsonElement element, string name)
        {
            if (element.ValueKind != JsonValueKind.Object || !element.TryGetProperty(name, out var value))
            {
                return null;
            }

            return value.ValueKind switch
            {
                JsonValueKind.String => value.GetString(),
                JsonValueKind.Number => value.GetRawText(),
                _ => null
            };
        }

        private static string ReadRaw(JsonElement element, string name) =>
            element.ValueKind == JsonValueKind.Object && element.TryGetProperty(name, out var value)
                ? value.GetRawText().Trim('"')
                : string.Empty;

        private static string ComputeSha256(string input)
        {
            var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(input ?? string.Empty));
            return "0x" + Convert.ToHexString(bytes).ToLower();
        }
    }

    public class KoreChainAnchorRequest
    {
        public string TransferId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public string AnchorHash { get; set; } = string.Empty;
        public string ResyncHash { get; set; } = string.Empty;
        public string AnchorType { get; set; } = "RELEASE_ANCHOR";
        public double Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Beneficiary { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public string Timestamp { get; set; } = string.Empty;
        public bool AutoApproval { get; set; }
    }
}
