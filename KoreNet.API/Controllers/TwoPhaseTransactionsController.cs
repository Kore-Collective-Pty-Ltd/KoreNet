using System;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Models;
using KoreNet.API.Handlers;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/vaults/{vaultId}/transactions")]
    public class TwoPhaseTransactionsController : ControllerBase
    {
        private readonly ITwoPhaseTransactionHandler _handler;

        public TwoPhaseTransactionsController(ITwoPhaseTransactionHandler handler)
        {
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
    }
}
