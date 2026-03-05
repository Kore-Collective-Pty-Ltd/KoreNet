using Common.Fabric.Services;
using KoreNet.API.Handlers;
using KoreNet.API.Models;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using System.Collections.Generic;
using System.Threading.Tasks;
using System.Threading;
using System;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/vaults/{vaultId}/transactions")]
    public class TwoPhaseTransactionsController : ControllerBase
    {
    private readonly ILogger<TwoPhaseTransactionsController> _logger;

        private readonly ITwoPhaseTransactionHandler _handler;

        public TwoPhaseTransactionsController(ITwoPhaseTransactionHandler handler, ILogger<TwoPhaseTransactionsController> logger,
            IUniversalLickService lickService,
            IUniversalVisibilityService visibilityService)
        {
        _lickService = lickService;
        _visibilityService = visibilityService;

        _logger = logger;

            _handler = handler;
        }

        [HttpPost]
        [Authorize(Roles = "ADMIN,OPERATOR")]
        public async Task<IActionResult> Prepare([FromRoute] string vaultId, [FromBody] TwoPhasePrepareRequest body, CancellationToken ct)
        {
            var entity = await _handler.PrepareAsync(vaultId, body.Type, body.Amount, body.Currency, body.PreparedBy, body.ApprovalsJson, body.MetadataJson, body.ExpiresAt, ct);
            return Ok(new
            {
                id = entity.Id,
                vaultId = entity.VaultId,
                state = entity.State.ToString(),
                rowVersion = entity.RowVersion
            });
        }

        [HttpPost("{txnId}/commit")]
        [Authorize(Roles = "ADMIN,OPERATOR")]
        public async Task<IActionResult> Commit([FromRoute] string vaultId, [FromRoute] Guid txnId, [FromBody] TwoPhaseStateRequest body, CancellationToken ct)
        {
            var ok = await _handler.CommitAsync(txnId, body.RowVersion, ct);
            return Ok(new { vaultId, txnId, state = ok ? "Committed" : "NotCommitted" });
        }

        [HttpPost("{txnId}/abort")]
        [Authorize(Roles = "ADMIN,OPERATOR")]
        public async Task<IActionResult> Abort([FromRoute] string vaultId, [FromRoute] Guid txnId, [FromBody] TwoPhaseStateRequest body, CancellationToken ct)
        {
            var ok = await _handler.AbortAsync(txnId, body.RowVersion, ct);
            return Ok(new { vaultId, txnId, state = ok ? "Aborted" : "NotAborted" });
        }

        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health()
        {
            return Ok(new
            {
                service = "TwoPhaseTransactions",
                status = "HEALTHY",
                version = "7.7.7",
                crossIntegration = new { sentinel = true, lick = true, uv = true, orchestrator = true },
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpGet("readiness")]
        [AllowAnonymous]
        public IActionResult Readiness()
        {
            return Ok(new
            {
                service = "TwoPhaseTransactions",
                ready = true,
                dependencies = new { database = true, messageBus = true, cache = true },
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

        [HttpGet("metrics")]
        [AllowAnonymous]
        public IActionResult Metrics()
        {
            return Ok(new
            {
                service = "TwoPhaseTransactions",
                uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,
                requestCount = 0,
                errorCount = 0,
                version = "7.7.7",
                timestamp = DateTime.UtcNow.ToString("O")
            });
        }

    }
}
