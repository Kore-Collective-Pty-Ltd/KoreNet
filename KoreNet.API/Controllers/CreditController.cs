using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public class CreditController : ControllerBase
    {
        [HttpPost("issue")]
        public async Task<IActionResult> IssueCredit([FromBody] IssueCreditRequest request)
        {
            try
            {
                // PRODUCTION: ID generation requires real KoreID service integration
                _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
                throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
                
                return Ok(new
                {
                    success = true,
                    creditId,
                    invoice = request.Invoice,
                    amount = request.Amount,
                    reason = request.Reason,
                    creditType = request.CreditType ?? "EMERGENCY",
                    status = "ISSUED",
                    issuedAt = DateTime.UtcNow.ToString("O"),
                    message = $"Emergency credit of {request.Amount} issued for invoice {request.Invoice}"
                });
            }
            catch (Exception ex)
            {
                return BadRequest(new { success = false, error = ex.Message });
            }
        }
    }

    public class IssueCreditRequest
    {
        public string Invoice { get; set; }
        public double Amount { get; set; }
        public string Reason { get; set; }
        public string CreditType { get; set; }
        public string Priority { get; set; }
        public bool AutoApprove { get; set; }
    }
}
