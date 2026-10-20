using Fabric.Data.Data;
using KoreReconcile.Core.Validation;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using System;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// SWIFT gpi tracker endpoints backed by SettlementTransactions (bank-api).
    /// Mirrors FastAPI /api/v1/swift/trackers for YARP / bank-api callers.
    /// </summary>
    [ApiController]
    [Authorize]
    [Route("api/v1/swift")]
    public class SwiftGpiTrackerController : ControllerBase
    {
        private readonly FabricDbContext _dbContext;
        private readonly ILogger<SwiftGpiTrackerController> _logger;

        public SwiftGpiTrackerController(
            FabricDbContext dbContext,
            ILogger<SwiftGpiTrackerController> logger)
        {
            _dbContext = dbContext;
            _logger = logger;
        }

        [HttpGet("trackers")]
        public async Task<IActionResult> ListTrackers(CancellationToken ct)
        {
            var txns = await _dbContext.SettlementTransactions
                .Where(t => t.Uetr != null && t.Uetr != "")
                .OrderByDescending(t => t.CreatedAt)
                .Take(500)
                .ToListAsync(ct);

            var trackers = txns.Select(MapTracker).ToList();
            var completed = trackers.Count(t => t.IsComplete);

            return Ok(new
            {
                total = trackers.Count,
                active = trackers.Count - completed,
                completed,
                rejected = 0,
                trackers = trackers.Select(t => t.Payload),
                source = "SettlementTransactions"
            });
        }

        [HttpGet("trackers/{uetr}")]
        public async Task<IActionResult> GetTracker(string uetr, CancellationToken ct)
        {
            if (string.IsNullOrWhiteSpace(uetr))
                return BadRequest(new { error = "UETR is required" });

            var uetrForms = UetrValidator.MatchForms(uetr);
            var txn = await _dbContext.SettlementTransactions
                .Where(t => uetrForms.Contains(t.Uetr) || uetrForms.Contains(t.SettlementReference))
                .OrderByDescending(t => t.CreatedAt)
                .FirstOrDefaultAsync(ct);

            if (txn == null)
            {
                _logger.LogInformation("SWIFT gpi tracker not found for UETR {Uetr}", uetr);
                return NotFound(new { detail = $"Tracker not found: {uetr}" });
            }

            var mapped = MapTracker(txn);
            return Ok(mapped.Payload);
        }

        private sealed record GpiTrackerView(bool IsComplete, object Payload);

        private static GpiTrackerView MapTracker(Fabric.Data.Entities.SettlementTransactionEntity txn)
        {
            var gpiStatus = txn.SettledAt.HasValue ? "ACCC" : "ACSP";
            var isComplete = txn.SettledAt.HasValue;
            var settledAt = (txn.SettledAt ?? txn.PostedAt ?? txn.CreatedAt).ToString("O");

            return new GpiTrackerView(isComplete, new
            {
                uetr = txn.Uetr,
                status = gpiStatus,
                originator_bic = "FIRNZAJJ",
                beneficiary_bic = txn.BankSwift,
                amount = txn.Amount,
                currency = txn.Currency,
                charges_amount = 0m,
                correspondent_chain = Array.Empty<object>(),
                last_update = settledAt,
                settlement_date = settledAt,
                completion_time = isComplete ? settledAt : (string?)null,
                tracking_events = new[]
                {
                    new
                    {
                        from_status = "PDNG",
                        to_status = gpiStatus,
                        details = txn.Description ?? "Settlement posted",
                        timestamp = settledAt
                    }
                },
                is_complete = isComplete,
                isSimulated = false,
                trackerSource = "SETTLEMENT_DB",
                trackerAvailable = true,
                koreId = txn.PaymentId,
                beneficiaryName = txn.CustomerName,
                beneficiaryAccount = txn.AccountNumber,
                gpiStatusDescription = isComplete
                    ? "Accepted Settlement Completed"
                    : "Accepted Settlement in Process"
            });
        }
    }
}
