using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Models;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Mvc;

namespace KoreNet.API.Controllers
{
    [ApiController]
    public class SettlementController : ControllerBase
    {
        private readonly SettlementCompletionService _svc;

        public SettlementController(SettlementCompletionService svc)
        {
            _svc = svc;
        }

        [HttpPost("api/settlement/complete")]
        public async Task<IActionResult> Complete([FromBody] SettlementCompleteRequest req, CancellationToken ct)
        {
            var result = await _svc.CompleteAsync(req, ct);
            return Ok(result);
        }
    }
}
