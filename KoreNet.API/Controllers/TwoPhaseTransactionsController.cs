using System;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/vaults/{vaultId}/transactions")]
    public class TwoPhaseTransactionsController : ControllerBase
    {
        [HttpPost]
        [Authorize(Roles = "ADMIN,OPERATOR")]
        public async Task<IActionResult> Prepare([FromRoute] string vaultId, [FromBody] object body, CancellationToken ct)
        {
            var txnId = Guid.NewGuid().ToString("N");
            return Ok(new { vaultId, txnId, state = "Prepared" });
        }

        [HttpPost("{txnId}/commit")]
        [Authorize(Roles = "ADMIN,OPERATOR")]
        public async Task<IActionResult> Commit([FromRoute] string vaultId, [FromRoute] string txnId, CancellationToken ct)
        {
            return Ok(new { vaultId, txnId, state = "Committed" });
        }

        [HttpPost("{txnId}/abort")]
        [Authorize(Roles = "ADMIN,OPERATOR")]
        public async Task<IActionResult> Abort([FromRoute] string vaultId, [FromRoute] string txnId, CancellationToken ct)
        {
            return Ok(new { vaultId, txnId, state = "Aborted" });
        }
    }
}
