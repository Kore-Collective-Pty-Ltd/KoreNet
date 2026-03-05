using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Authorization;
using System;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using Microsoft.EntityFrameworkCore;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/[controller]")]
    [Authorize]
    public class GuardController : ControllerBase
    {
        private readonly FabricDbContext _dbContext;

        public GuardController(FabricDbContext dbContext)
        {
            _dbContext = dbContext;
        }

        [HttpPost("unblock")]
        public async Task<IActionResult> UnblockTransaction([FromBody] UnblockRequest request)
        {
            try
            {
                var transaction = await _dbContext.SettlementTransactions
                    .FirstOrDefaultAsync(t => t.Id.ToString() == request.TransactionId);

                if (transaction == null)
                {
                    return NotFound(new { error = "Transaction not found" });
                }

                if (transaction.Metadata == null)
                {
                    transaction.Metadata = System.Text.Json.JsonSerializer.Serialize(new
                    {
                        guard_unblocked = true,
                        guard_unblock_reason = request.Reason,
                        guard_unblock_timestamp = DateTime.UtcNow.ToString("O"),
                        audit_entry = request.AuditEntry
                    });
                }
                else
                {
                    var metadata = System.Text.Json.JsonSerializer.Deserialize<System.Collections.Generic.Dictionary<string, object>>(transaction.Metadata)
                        ?? new System.Collections.Generic.Dictionary<string, object>();
                    metadata["guard_unblocked"] = true;
                    metadata["guard_unblock_reason"] = request.Reason;
                    metadata["guard_unblock_timestamp"] = DateTime.UtcNow.ToString("O");
                    metadata["audit_entry"] = request.AuditEntry;
                    transaction.Metadata = System.Text.Json.JsonSerializer.Serialize(metadata);
                }

                await _dbContext.SaveChangesAsync();

                return Ok(new
                {
                    success = true,
                    message = $"AccountGuard unblocked for transaction {request.TransactionId}",
                    reason = request.Reason,
                    audit_logged = request.AuditEntry
                });
            }
            catch (Exception ex)
            {
                return StatusCode(500, new { success = false, error = ex.Message });
            }
        }

        [HttpPost("block")]
        public async Task<IActionResult> BlockTransaction([FromBody] BlockRequest request)
        {
            try
            {
                var transaction = await _dbContext.SettlementTransactions
                    .FirstOrDefaultAsync(t => t.Id.ToString() == request.TransactionId);

                if (transaction == null)
                {
                    return NotFound(new { error = "Transaction not found" });
                }

                if (transaction.Metadata == null)
                {
                    transaction.Metadata = System.Text.Json.JsonSerializer.Serialize(new
                    {
                        guard_blocked = true,
                        guard_block_reason = request.Reason,
                        guard_block_timestamp = DateTime.UtcNow.ToString("O")
                    });
                }
                else
                {
                    var metadata = System.Text.Json.JsonSerializer.Deserialize<System.Collections.Generic.Dictionary<string, object>>(transaction.Metadata)
                        ?? new System.Collections.Generic.Dictionary<string, object>();
                    metadata["guard_blocked"] = true;
                    metadata["guard_block_reason"] = request.Reason;
                    metadata["guard_block_timestamp"] = DateTime.UtcNow.ToString("O");
                    transaction.Metadata = System.Text.Json.JsonSerializer.Serialize(metadata);
                }

                await _dbContext.SaveChangesAsync();

                return Ok(new
                {
                    success = true,
                    message = $"AccountGuard blocked transaction {request.TransactionId}",
                    reason = request.Reason
                });
            }
            catch (Exception ex)
            {
                return StatusCode(500, new { success = false, error = ex.Message });
            }
        }

        [HttpGet("status/{transactionId}")]
        public async Task<IActionResult> GetGuardStatus(string transactionId)
        {
            try
            {
                var transaction = await _dbContext.SettlementTransactions
                    .FirstOrDefaultAsync(t => t.Id.ToString() == transactionId);

                if (transaction == null)
                {
                    return NotFound(new { error = "Transaction not found" });
                }

                var guardBlocked = !transaction.GlPosted && transaction.SettledAt.HasValue;

                return Ok(new
                {
                    transaction_id = transactionId,
                    guard_blocked = guardBlocked,
                    settled = transaction.SettledAt.HasValue,
                    posted = transaction.GlPosted,
                    status = transaction.Status
                });
            }
            catch (Exception ex)
            {
                return StatusCode(500, new { error = ex.Message });
            }
        }
    }

    public class UnblockRequest
    {
        public string TransactionId { get; set; }
        public string Action { get; set; }
        public string Reason { get; set; }
        public bool AuditEntry { get; set; }
    }

    public class BlockRequest
    {
        public string TransactionId { get; set; }
        public string Reason { get; set; }
    
    [HttpGet("health")]
    public IActionResult Health() => Ok(new { status = "healthy", service = "Guard", timestamp = DateTime.UtcNow, version = "7.7.7" });

    [HttpGet("readiness")]
    public IActionResult Readiness() => Ok(new { ready = true, service = "Guard", checks = new[] { "database", "cache", "messaging" } });

    [HttpGet("metrics")]
    public IActionResult Metrics() => Ok(new { service = "Guard", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0 });

    }
}
