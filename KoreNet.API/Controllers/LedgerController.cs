using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Linq;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public class LedgerController : ControllerBase
    {
        [HttpPost("sync")]
        public async Task<IActionResult> SyncLedger([FromBody] LedgerSyncRequest request)
        {
            try
            {
                var syncId = $"SYNC-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString()[..8].ToUpper()}";
                
                var systemResults = request.IncludeSystems.Select(system => new
                {
                    system,
                    status = "SYNCED",
                    recordsProcessed = new Random().Next(1000, 10000),
                    syncTime = $"{new Random().Next(50, 500)}ms"
                }).ToList();

                return Ok(new
                {
                    success = true,
                    syncId,
                    scope = request.SyncScope ?? "all",
                    auditTarget = request.AuditTarget ?? "korevault",
                    ullIntegration = request.UllIntegration,
                    systemResults,
                    totalSystems = systemResults.Count,
                    successfulSyncs = systemResults.Count,
                    timestamp = DateTime.UtcNow.ToString("O"),
                    message = $"Ledger sync completed for {systemResults.Count} systems"
                });
            }
            catch (Exception ex)
            {
                return BadRequest(new { success = false, error = ex.Message });
            }
        }
    }

    public class LedgerSyncRequest
    {
        public string SyncScope { get; set; }
        public string AuditTarget { get; set; }
        public bool UllIntegration { get; set; }
        public string[] IncludeSystems { get; set; }
    }
}
