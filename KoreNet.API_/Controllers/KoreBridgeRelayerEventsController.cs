using System;
using System.Collections.Generic;
using System.Text.Json.Serialization;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.KoreChain;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Configuration;
using KoreNet.API.Helpers;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Receives correlation feedback from the korebridge-relayer (the off-chain
    /// service that watches source-chain locks and executes destination-chain
    /// mints, and vice-versa for burn/release). The relayer POSTs the REAL
    /// on-chain tx hashes here; we make them durable + tamper-evident by
    /// anchoring them to KoreChain and writing an immutable audit record. This
    /// is the authoritative correlation point between the bridge corridor and
    /// the KoreNet ledger (the orchestrator keeps no in-memory transfer store).
    ///
    /// Service-to-service auth: a shared bearer token (KoreBridge:RelayerToken /
    /// KOREBRIDGE_RELAYER_TOKEN). Fail-closed: refuses (503) if unconfigured.
    /// </summary>
    [ApiController]
    [Route("api/v1/korebridge")]
    // TODO(owner): requires signature verification — currently anonymous.
    // The shared bearer token below authenticates the caller; when
    // KoreBridge:RelayerSignatureSecret / KOREBRIDGE_RELAYER_SIGNATURE_SECRET
    // is configured the timestamped HMAC scheme (X-Webhook-Signature /
    // X-Webhook-Timestamp over the raw body) is ALSO enforced, per
    // docs/SERVICE-AUTH-CONTRACT-PROPOSAL-2026-11-25.md. Until the secret is
    // provisioned the endpoint relies on the bearer token alone.
    [AllowAnonymous]
    public sealed class KoreBridgeRelayerEventsController : ControllerBase
    {
        private readonly IKoreChainClient _koreChain;
        private readonly IAuditTrail _audit;
        private readonly IConfiguration _config;
        private readonly ILogger<KoreBridgeRelayerEventsController> _logger;

        public KoreBridgeRelayerEventsController(
            IKoreChainClient koreChain,
            IAuditTrail audit,
            IConfiguration config,
            ILogger<KoreBridgeRelayerEventsController> logger)
        {
            _koreChain = koreChain;
            _audit = audit;
            _config = config;
            _logger = logger;
        }

        [HttpPost("relayer-events")]
        [EnableRequestBodyBuffering]
        public async Task<IActionResult> RelayerEvents([FromBody] RelayerBridgeEvent ev, CancellationToken ct = default)
        {
            // env -> config -> Key Vault KOREBRIDGE-RELAYER-TOKEN.
            var expected = await KoreNet.API.Auth.WebhookSecretResolver.ResolveAsync(
                "KOREBRIDGE_RELAYER_TOKEN", "KoreBridge:RelayerToken",
                "KOREBRIDGE-RELAYER-TOKEN", _config, _logger, ct);

            if (string.IsNullOrWhiteSpace(expected))
            {
                _logger.LogError(
                    "KoreBridge relayer-events invoked but KoreBridge:RelayerToken is not configured; refusing fail-closed.");
                return StatusCode(503, new { success = false, error = "RELAYER_TOKEN_UNCONFIGURED" });
            }

            // Constant-time compare of the bearer token — a plain string.Equals
            // leaks timing that can shorten a brute-force search.
            var auth = Request.Headers["Authorization"].ToString();
            var presentedToken = auth.StartsWith("Bearer ", StringComparison.Ordinal)
                ? auth["Bearer ".Length..]
                : auth;
            if (!KoreNet.API.Auth.WebhookSecretResolver.FixedTimeEquals(presentedToken, expected))
            {
                return Unauthorized(new { success = false, error = "UNAUTHORIZED" });
            }

            // Optional second factor: timestamped HMAC over the raw body.
            // Enforced only when the signature secret is provisioned; bearer
            // auth remains mandatory either way.
            var signatureSecret = await KoreNet.API.Auth.WebhookSecretResolver.ResolveAsync(
                "KOREBRIDGE_RELAYER_SIGNATURE_SECRET", "KoreBridge:RelayerSignatureSecret",
                "KOREBRIDGE-RELAYER-SIGNATURE-SECRET", _config, _logger, ct);
            if (!string.IsNullOrWhiteSpace(signatureSecret))
            {
                var (sigOutcome, _) = await WebhookSignatureVerifier.VerifyAsync(
                    Request, signatureSecret, ct: ct);
                if (sigOutcome != WebhookSignatureVerifier.VerifyOutcome.Valid)
                {
                    _logger.LogWarning(
                        "KoreBridge relayer-events rejected: signature verification failed ({Outcome})", sigOutcome);
                    return Unauthorized(new { success = false, error = "INVALID_SIGNATURE" });
                }
            }
            else
            {
                _logger.LogWarning(
                    "KoreBridge relayer-events: KoreBridge:RelayerSignatureSecret not configured — bearer-token auth only (TODO(owner): provision signature secret to enforce HMAC)");
            }

            if (ev is null || string.IsNullOrWhiteSpace(ev.Type))
            {
                return BadRequest(new { success = false, error = "REQUEST_REQUIRED" });
            }

            var refId = ev.Type == "burn_to_release"
                ? $"BURN-{ev.DestChainId}-{ev.BurnId}"
                : $"LOCK-{ev.OriginChainId}-{ev.LockId}";

            await _audit.LogAsync("KoreBridge.RelayerEvent", new
            {
                ev.Type,
                ev.OriginChainId,
                ev.DestChainId,
                ev.LockId,
                ev.BurnId,
                ev.Asset,
                ev.Recipient,
                ev.Amount,
                ev.SourceTxHash,
                ev.DestTxHash,
                ev.BurnTxHash,
                ev.DryRun,
                refId
            });

            // Dry-run events carry no real on-chain tx; audit but never anchor.
            if (ev.DryRun)
            {
                _logger.LogInformation("KoreBridge dry-run relayer event audited ref={Ref}", refId);
                return Ok(new { success = true, anchored = false, refId, note = "dry-run event audited (not anchored)" });
            }

            try
            {
                var artifacts = new List<(string Type, string Uri, string Hash)>
                {
                    ("korebridge_event", $"korebridge://{ev.Type}/{refId}", refId),
                    ("asset", $"asset://{ev.Asset}", ev.Asset ?? string.Empty),
                    ("recipient", $"recipient://{ev.Recipient}", ev.Recipient ?? string.Empty),
                    ("amount", $"amount://{ev.Amount}", ev.Amount ?? string.Empty)
                };
                if (!string.IsNullOrWhiteSpace(ev.SourceTxHash))
                    artifacts.Add(("source_tx", ev.SourceTxHash, ev.SourceTxHash));
                if (!string.IsNullOrWhiteSpace(ev.DestTxHash))
                    artifacts.Add(("dest_tx", ev.DestTxHash, ev.DestTxHash));
                if (!string.IsNullOrWhiteSpace(ev.BurnTxHash))
                    artifacts.Add(("burn_tx", ev.BurnTxHash, ev.BurnTxHash));

                var anchor = await _koreChain.AnchorTamperLockAsync(new global::Common.Fabric.KoreChain.AnchorRequest(
                    Uetr: refId,
                    Pid: refId,
                    KoreId: refId,
                    Artifacts: artifacts), ct);

                _logger.LogInformation(
                    "KoreBridge relayer event anchored ref={Ref} anchor={Anchor} tx={Tx}",
                    refId, anchor.AnchorHash, anchor.TxId);

                return Ok(new
                {
                    success = true,
                    anchored = true,
                    refId,
                    anchorHash = anchor.AnchorHash,
                    txId = anchor.TxId
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to anchor KoreBridge relayer event ref={Ref}", refId);
                return StatusCode(502, new { success = false, error = "ANCHOR_FAILED", detail = ex.Message });
            }
        }

        public sealed class RelayerBridgeEvent
        {
            public string Type { get; set; } = string.Empty;
            public long OriginChainId { get; set; }
            public long DestChainId { get; set; }
            public long LockId { get; set; }
            public long BurnId { get; set; }
            public string? Asset { get; set; }
            public string? Recipient { get; set; }
            public string? Amount { get; set; }

            [JsonPropertyName("source_tx_hash")]
            public string? SourceTxHash { get; set; }

            [JsonPropertyName("dest_tx_hash")]
            public string? DestTxHash { get; set; }

            [JsonPropertyName("burn_tx_hash")]
            public string? BurnTxHash { get; set; }

            public bool DryRun { get; set; }
        }
    }
}
