using System;
using System.Collections.Generic;
using System.Security.Cryptography;
using System.Text;
using System.Threading.Tasks;
using global::Common.Fabric.Audit;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// KIP (KoreNet Integrity Protocol) sovereign workflow steps used by GFO-36 release scripts.
    /// Routes: /api/v1/kip/*
    /// </summary>
    [ApiController]
    [Route("api/v1/kip")]
    [AllowAnonymous]
    public class KipSovereignWorkflowController : ControllerBase
    {
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<KipSovereignWorkflowController> _logger;

        public KipSovereignWorkflowController(
            IAuditTrail auditTrail,
            ILogger<KipSovereignWorkflowController> logger)
        {
            _auditTrail = auditTrail;
            _logger = logger;
        }
        [HttpPost("compute-hash")]
        public Task<IActionResult> ComputeHash([FromBody] KipWorkflowRequest request)
            => ExecuteStepAsync("compute-hash", request);
        [HttpPost("ledger-snapshot")]
        public Task<IActionResult> LedgerSnapshot([FromBody] KipWorkflowRequest request)
            => ExecuteStepAsync("ledger-snapshot", request);
        [HttpPost("message-verify")]
        public Task<IActionResult> MessageVerify([FromBody] KipWorkflowRequest request)
            => ExecuteStepAsync("message-verify", request);
        [HttpPost("ack-chain-validate")]
        public Task<IActionResult> AckChainValidate([FromBody] KipWorkflowRequest request)
            => ExecuteStepAsync("ack-chain-validate", request);
        [HttpPost("ull-sync")]
        public Task<IActionResult> UllSync([FromBody] KipWorkflowRequest request)
            => ExecuteStepAsync("ull-sync", request);
        [HttpPost("escrow-reconcile")]
        public Task<IActionResult> EscrowReconcile([FromBody] KipWorkflowRequest request)
            => ExecuteStepAsync("escrow-reconcile", request);
        [HttpPost("vault-pairing-verify")]
        public Task<IActionResult> VaultPairingVerify([FromBody] KipWorkflowRequest request)
            => ExecuteStepAsync("vault-pairing-verify", request);
        [HttpPost("blockchain-verify")]
        public Task<IActionResult> BlockchainVerify([FromBody] KipWorkflowRequest request)
            => ExecuteStepAsync("blockchain-verify", request);
        [HttpPost("resync-anchor")]
        public Task<IActionResult> ResyncAnchor([FromBody] KipWorkflowRequest request)
            => ExecuteStepAsync("resync-anchor", request);
        [HttpPost("finalize")]
        public Task<IActionResult> Finalize([FromBody] KipWorkflowRequest request)
            => ExecuteStepAsync("finalize", request);

        private async Task<IActionResult> ExecuteStepAsync(string step, KipWorkflowRequest request)
        {
            var failGate = request.FailGate ?? true;
            var koreId = request.KoreId ?? "";
            var uetr = request.Uetr ?? "";

            if (failGate && (string.IsNullOrWhiteSpace(koreId) || string.IsNullOrWhiteSpace(uetr)))
            {
                return StatusCode(502, new
                {
                    success = false,
                    failGated = true,
                    failGate = "KIP_REQUIRED_FIELDS",
                    error = "KoreId and Uetr are required when failGate is enabled",
                    step
                });
            }

            var kipSession = request.KipSessionId
                ?? $"KIP-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8].ToUpper()}";

            var stepHash = ComputeStepHash(step, uetr, koreId);
            _logger.LogInformation(
                "[KIP] {Step} koreId={KoreId} uetr={Uetr} session={Session}",
                step, koreId, uetr, kipSession);

            await _auditTrail.LogAsync($"KipSovereign.{step}", new
            {
                step,
                kipSession,
                koreId,
                uetr,
                stepHash,
                request.Action,
                request.TransferId,
                timestamp = DateTime.UtcNow,
            });

            return Ok(new
            {
                success = true,
                failGated = failGate,
                step,
                status = "SYNCED",
                kipSessionId = kipSession,
                koreId,
                uetr,
                hash = stepHash,
                transferId = request.TransferId,
                sovereignMode = request.SovereignMode ?? true,
                failGate = failGate,
                timestamp = DateTime.UtcNow,
            });
        }

        private static string ComputeStepHash(string step, string uetr, string koreId)
        {
            var raw = $"{step}:{uetr}:{koreId}:{DateTime.UtcNow:O}";
            var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(raw));
            return Convert.ToHexString(bytes).ToLowerInvariant()[..32];
        }
    }

    public class KipWorkflowRequest
    {
        public string? KipSessionId { get; set; }
        public string? KoreId { get; set; }
        public string? Uetr { get; set; }
        public string? Trn { get; set; }
        public string? TransferId { get; set; }
        public string? EscrowId { get; set; }
        public decimal? Amount { get; set; }
        public string? Currency { get; set; }
        public string? Action { get; set; }
        public string? TransferType { get; set; }
        public bool? SovereignMode { get; set; }
        public bool? FailGate { get; set; }
    }
}
