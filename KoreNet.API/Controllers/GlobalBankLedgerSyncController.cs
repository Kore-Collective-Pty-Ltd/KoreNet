using System;
using System.Collections.Generic;
using System.Net.Mime;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Audit;
using global::Common.Fabric.SettlementTruth;
using System.Security.Cryptography;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/global-bank-ledger-sync")]
    public class GlobalBankLedgerSyncController : ControllerBase
    {
        private readonly IGlobalBankLedgerSyncOrchestrator _orchestrator;
        private readonly ILogger<GlobalBankLedgerSyncController> _logger;
        private readonly IAuditTrail _auditTrail;

        public GlobalBankLedgerSyncController(
            IGlobalBankLedgerSyncOrchestrator orchestrator,
            ILogger<GlobalBankLedgerSyncController> logger,
            IAuditTrail auditTrail)
        {
            _orchestrator = orchestrator;
            _logger = logger;
            _auditTrail = auditTrail;
        }

        [HttpPost("sync-all")]
        [Consumes(MediaTypeNames.Application.Json)]
        [Produces(MediaTypeNames.Application.Json)]
        [AllowAnonymous]
        public async Task<ActionResult<GlobalBankSyncResult>> SyncWithAllBanks(
            [FromBody] GlobalBankLedgerSyncApiRequest request,
            CancellationToken ct)
        {
            var operationId = $"GBS-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}"[..32];
            _logger.LogInformation("GLOBAL_BANK_LEDGER_SYNC: Starting operation {OperationId}", operationId);

            try
            {
                var serviceRequest = new GlobalBankSyncRequest
                {
                    KoreId = request.KoreId ?? operationId,
                    Uetr = request.Uetr ?? new Guid(RandomNumberGenerator.GetBytes(16)).ToString().ToUpper(),
                    Amount = request.Amount,
                    Currency = request.Currency ?? "USD",
                    InitiatedAt = DateTime.UtcNow
                };

                var result = await _orchestrator.SyncWithAllBanksAsync(serviceRequest, ct);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "GLOBAL_BANK_LEDGER_SYNC: Failed for {OperationId}", operationId);
                return StatusCode(500, new { error = ex.Message, operationId });
            }
        }

        [HttpPost("sync-all-auto")]
        [AllowAnonymous]
        public async Task<IActionResult> SyncWithAllBanksAuto(CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("API: Executing auto-configured global bank ledger sync");
                var operationId = $"GBS-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}"[..32];

                var request = new GlobalBankSyncRequest
                {
                    KoreId = operationId,
                    Uetr = new Guid(RandomNumberGenerator.GetBytes(16)).ToString().ToUpper(),
                    Amount = 0,
                    Currency = "USD",
                    InitiatedAt = DateTime.UtcNow
                };

                var result = await _orchestrator.SyncWithAllBanksAsync(request, ct);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "API: Failed to execute auto global bank ledger sync");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        [HttpPost("sync/{bankCode}")]
        [Consumes(MediaTypeNames.Application.Json)]
        [Produces(MediaTypeNames.Application.Json)]
        [AllowAnonymous]
        public async Task<ActionResult<GlobalBankSyncResult>> SyncWithBank(
            string bankCode,
            [FromBody] BankSyncApiRequest request,
            CancellationToken ct)
        {
            var operationId = $"BSK-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}"[..32];
            _logger.LogInformation("BANK_LEDGER_SYNC: Starting sync with {BankCode}", bankCode);

            try
            {
                var serviceRequest = new GlobalBankSyncRequest
                {
                    KoreId = request.KoreId ?? operationId,
                    Uetr = new Guid(RandomNumberGenerator.GetBytes(16)).ToString().ToUpper(),
                    Amount = request.Amount,
                    Currency = request.Currency ?? "USD",
                    InitiatedAt = DateTime.UtcNow
                };
                var result = await _orchestrator.SyncWithBankAsync(bankCode, serviceRequest, ct);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "BANK_LEDGER_SYNC: Failed to sync with {BankCode}", bankCode);
                return StatusCode(500, new { error = ex.Message, bankCode, operationId });
            }
        }

        [HttpGet("verify-connectivity")]
        [Produces(MediaTypeNames.Application.Json)]
        [AllowAnonymous]
        public async Task<ActionResult<GlobalBankConnectivityResult>> VerifyAllBankConnectivity(CancellationToken ct)
        {
            try
            {
                var result = await _orchestrator.VerifyAllBankConnectivityAsync(ct);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "BANK_LEDGER_SYNC: Failed to verify connectivity");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        [HttpGet("health")]
        [Produces(MediaTypeNames.Application.Json)]
        [AllowAnonymous]
        public ActionResult<object> HealthCheck()
        {
            return Ok(new
            {
                service = "GlobalBankLedgerSyncOrchestrator",
                version = "7.7.7",
                status = "healthy",
                timestamp = DateTime.UtcNow
            });
        }
    }

    public class GlobalBankLedgerSyncApiRequest
    {
        public string? KoreId { get; set; }
        public string? Uetr { get; set; }
        public decimal Amount { get; set; }
        public string? Currency { get; set; }
    }

    public class BankSyncApiRequest
    {
        public string? KoreId { get; set; }
        public decimal Amount { get; set; }
        public string? Currency { get; set; }

    }
}
