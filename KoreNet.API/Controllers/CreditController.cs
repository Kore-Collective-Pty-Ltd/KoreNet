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
                var creditId = $"CREDIT-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString()[..8].ToUpper()}";
                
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
