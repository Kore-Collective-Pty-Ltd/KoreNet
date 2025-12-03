using System;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using JPM.Module.Models;
using JPM.Module.Services;
using JPM.Module.Sandbox;

namespace JPM.Module.Controllers
{
    /// <summary>
    /// JPMorgan Chase Bank API Controller
    /// Provides comprehensive endpoints for JPM payment processing, sandbox simulation,
    /// visibility, diagnostics, and forced release operations
    /// </summary>
    [ApiController]
    [Route("api/jpm")]
    [Authorize]
    public class JpmController : ControllerBase
    {
        private readonly ILogger<JpmController> _logger;
        private readonly IJpmOrchestrationService _orchestrationService;
        private readonly IJpmSandboxEngine _sandboxEngine;
        private readonly IJpmLedgerService _ledgerService;
        private readonly IJpmCallbackService _callbackService;

        public JpmController(
            ILogger<JpmController> logger,
            IJpmOrchestrationService orchestrationService,
            IJpmSandboxEngine sandboxEngine,
            IJpmLedgerService ledgerService,
            IJpmCallbackService callbackService)
        {
            _logger = logger;
            _orchestrationService = orchestrationService;
            _sandboxEngine = sandboxEngine;
            _ledgerService = ledgerService;
            _callbackService = callbackService;
        }

        #region Payment Endpoints

        /// <summary>
        /// Process a JPM payment with full orchestration
        /// </summary>
        [HttpPost("payment")]
        [ProducesResponseType(typeof(JpmPaymentResponse), 200)]
        [ProducesResponseType(typeof(JpmPaymentResponse), 400)]
        public async Task<IActionResult> ProcessPayment(
            [FromBody] JpmPaymentRequest request,
            CancellationToken ct)
        {
            _logger.LogInformation("[JPM-API] Processing payment request for {Amount} {Currency}",
                request.Amount, request.Currency);

            var result = await _orchestrationService.ProcessPaymentAsync(request, ct);

            if (result.Success)
            {
                return Ok(result);
            }

            return BadRequest(result);
        }

        /// <summary>
        /// Get payment status by instruction ID or UETR
        /// </summary>
        [HttpGet("payment/status")]
        [ProducesResponseType(typeof(JpmStatusResponse), 200)]
        [ProducesResponseType(typeof(JpmStatusResponse), 404)]
        public async Task<IActionResult> GetPaymentStatus(
            [FromQuery] string? instructionId,
            [FromQuery] string? uetr,
            [FromQuery] bool includeTrace = true,
            [FromQuery] bool includeHistory = true,
            CancellationToken ct = default)
        {
            if (string.IsNullOrEmpty(instructionId) && string.IsNullOrEmpty(uetr))
            {
                return BadRequest(new JpmStatusResponse
                {
                    Success = false,
                    Error = "Either instructionId or uetr is required"
                });
            }

            var request = new JpmStatusRequest
            {
                InstructionId = instructionId ?? string.Empty,
                UETR = uetr ?? string.Empty,
                IncludeTrace = includeTrace,
                IncludeHistory = includeHistory
            };

            var result = await _orchestrationService.GetPaymentStatusAsync(request, ct);

            if (result.Success)
            {
                return Ok(result);
            }

            return NotFound(result);
        }

        /// <summary>
        /// Generate PACS.008 message for a payment
        /// </summary>
        [HttpPost("payment/pacs008")]
        [ProducesResponseType(typeof(Pacs008Response), 200)]
        public async Task<IActionResult> GeneratePacs008(
            [FromBody] JpmPaymentRequest request,
            [FromQuery] bool asXml = false,
            CancellationToken ct = default)
        {
            _logger.LogInformation("[JPM-API] Generating PACS.008 for {Amount} {Currency}",
                request.Amount, request.Currency);

            var pacs008 = await _orchestrationService.GeneratePacs008Async(request, ct);

            if (asXml)
            {
                var xml = await _orchestrationService.GeneratePacs008XmlAsync(pacs008, ct);
                return Content(xml, "application/xml");
            }

            return Ok(new Pacs008Response
            {
                Success = true,
                Message = pacs008
            });
        }

        /// <summary>
        /// Create JPM payment instruction
        /// </summary>
        [HttpPost("payment/instruction")]
        [ProducesResponseType(typeof(JpmPaymentInstruction), 200)]
        public async Task<IActionResult> CreatePaymentInstruction(
            [FromBody] JpmPaymentRequest request,
            CancellationToken ct)
        {
            var instruction = await _orchestrationService.CreatePaymentInstructionAsync(request, ct);
            return Ok(instruction);
        }

        #endregion

        #region Visibility Endpoints

        /// <summary>
        /// Get visibility data including OmniView and UV LICK
        /// </summary>
        [HttpGet("visibility/{transactionId}")]
        [ProducesResponseType(typeof(JpmVisibilityResponse), 200)]
        public async Task<IActionResult> GetVisibility(
            string transactionId,
            [FromQuery] string? vaultId,
            [FromQuery] bool includeOmniView = true,
            [FromQuery] bool includeUvLick = true,
            [FromQuery] bool includeLedgerTrace = true,
            [FromQuery] int traceLevels = 5,
            CancellationToken ct = default)
        {
            var request = new JpmVisibilityRequest
            {
                TransactionId = transactionId,
                VaultId = vaultId ?? string.Empty,
                IncludeOmniView = includeOmniView,
                IncludeUvLick = includeUvLick,
                IncludeLedgerTrace = includeLedgerTrace,
                TraceLevels = traceLevels
            };

            var result = await _orchestrationService.GetVisibilityDataAsync(request, ct);
            return Ok(result);
        }

        #endregion

        #region Sandbox Endpoints

        /// <summary>
        /// Create a new JPM sandbox environment
        /// </summary>
        [HttpPost("sandbox/create")]
        [ProducesResponseType(typeof(JpmSandboxResponse), 200)]
        public async Task<IActionResult> CreateSandbox(
            [FromBody] JpmSandboxRequest request,
            CancellationToken ct)
        {
            _logger.LogInformation("[JPM-API] Creating sandbox environment");

            var result = await _sandboxEngine.CreateSandboxAsync(request, ct);

            if (result.Success)
            {
                return Ok(result);
            }

            return BadRequest(result);
        }

        /// <summary>
        /// Reset a sandbox environment to initial state
        /// </summary>
        [HttpPost("sandbox/{sandboxId}/reset")]
        [ProducesResponseType(typeof(JpmSandboxResponse), 200)]
        public async Task<IActionResult> ResetSandbox(
            string sandboxId,
            CancellationToken ct)
        {
            var result = await _sandboxEngine.ResetSandboxAsync(sandboxId, ct);

            if (result.Success)
            {
                return Ok(result);
            }

            return NotFound(result);
        }

        /// <summary>
        /// Configure a sandbox environment
        /// </summary>
        [HttpPut("sandbox/{sandboxId}/configure")]
        [ProducesResponseType(typeof(JpmSandboxResponse), 200)]
        public async Task<IActionResult> ConfigureSandbox(
            string sandboxId,
            [FromBody] JpmSandboxConfig config,
            CancellationToken ct)
        {
            var result = await _sandboxEngine.ConfigureSandboxAsync(sandboxId, config, ct);

            if (result.Success)
            {
                return Ok(result);
            }

            return NotFound(result);
        }

        /// <summary>
        /// Get sandbox configuration
        /// </summary>
        [HttpGet("sandbox/{sandboxId}")]
        [ProducesResponseType(typeof(JpmSandboxConfig), 200)]
        public async Task<IActionResult> GetSandboxConfig(
            string sandboxId,
            CancellationToken ct)
        {
            var config = await _sandboxEngine.GetSandboxConfigAsync(sandboxId, ct);

            if (config.Environment == "NOT_FOUND")
            {
                return NotFound(new { error = "Sandbox not found" });
            }

            return Ok(config);
        }

        /// <summary>
        /// Simulate ledger posting in sandbox
        /// </summary>
        [HttpPost("sandbox/{sandboxId}/simulate/ledger")]
        [ProducesResponseType(typeof(SandboxLedgerSimulationResult), 200)]
        public async Task<IActionResult> SimulateLedgerPosting(
            string sandboxId,
            [FromQuery] decimal amount,
            [FromQuery] string currency = "USD",
            CancellationToken ct = default)
        {
            var result = await _sandboxEngine.SimulateLedgerPostingAsync(sandboxId, amount, currency, ct);

            if (result.Success)
            {
                return Ok(result);
            }

            return BadRequest(result);
        }

        /// <summary>
        /// Simulate Nostro/Vostro operations in sandbox
        /// </summary>
        [HttpPost("sandbox/{sandboxId}/simulate/nostro-vostro")]
        [ProducesResponseType(typeof(NostroVostroSimulationResult), 200)]
        public async Task<IActionResult> SimulateNostroVostro(
            string sandboxId,
            [FromQuery] string operation,
            [FromQuery] decimal amount,
            CancellationToken ct = default)
        {
            var result = await _sandboxEngine.SimulateNostroVostroAsync(sandboxId, operation, amount, ct);

            if (result.Success)
            {
                return Ok(result);
            }

            return BadRequest(result);
        }

        #endregion

        #region Diagnostic Endpoints

        /// <summary>
        /// Diagnose stuck ledger for a transaction
        /// </summary>
        [HttpPost("diagnostic/stuck-ledger")]
        [ProducesResponseType(typeof(JpmDiagnosticResponse), 200)]
        public async Task<IActionResult> DiagnoseStuckLedger(
            [FromBody] JpmDiagnosticRequest request,
            CancellationToken ct)
        {
            _logger.LogInformation("[JPM-API] Diagnosing stuck ledger for {TransactionId}",
                request.TransactionId);

            var result = await _sandboxEngine.DiagnoseStuckLedgerAsync(request, ct);
            return Ok(result);
        }

        /// <summary>
        /// Force release a stuck transaction
        /// </summary>
        [HttpPost("diagnostic/force-release")]
        [ProducesResponseType(typeof(ForcedReleaseResult), 200)]
        [ProducesResponseType(typeof(ForcedReleaseResult), 400)]
        public async Task<IActionResult> ForceReleaseLedger(
            [FromBody] ForcedReleaseRequest request,
            CancellationToken ct)
        {
            _logger.LogWarning("[JPM-API] Force release requested for {TransactionId} by {AuthorizedBy}",
                request.TransactionId, request.AuthorizedBy);

            var result = await _sandboxEngine.ForceReleaseLedgerAsync(request, ct);

            if (result.Success)
            {
                return Ok(result);
            }

            return BadRequest(result);
        }

        /// <summary>
        /// Get trace logs for a transaction
        /// </summary>
        [HttpGet("diagnostic/trace/{transactionId}")]
        [ProducesResponseType(typeof(TraceLogsResponse), 200)]
        public async Task<IActionResult> GetTraceLogs(
            string transactionId,
            CancellationToken ct)
        {
            var logs = await _sandboxEngine.GetTraceLogsAsync(transactionId, ct);

            return Ok(new TraceLogsResponse
            {
                TransactionId = transactionId,
                Logs = logs,
                Count = logs.Count
            });
        }

        #endregion

        #region Ledger Endpoints

        /// <summary>
        /// Get ledger entries for an account
        /// </summary>
        [HttpGet("ledger/{accountId}/entries")]
        [ProducesResponseType(typeof(LedgerEntriesResponse), 200)]
        public async Task<IActionResult> GetLedgerEntries(
            string accountId,
            [FromQuery] DateTime? fromDate,
            [FromQuery] DateTime? toDate,
            CancellationToken ct)
        {
            var entries = await _ledgerService.GetLedgerEntriesAsync(accountId, fromDate, toDate, ct);

            return Ok(new LedgerEntriesResponse
            {
                AccountId = accountId,
                Entries = entries,
                Count = entries.Count
            });
        }

        /// <summary>
        /// Get account balance
        /// </summary>
        [HttpGet("ledger/{accountId}/balance")]
        [ProducesResponseType(typeof(AccountBalanceResponse), 200)]
        public async Task<IActionResult> GetAccountBalance(
            string accountId,
            [FromQuery] string currency = "USD",
            CancellationToken ct = default)
        {
            var balance = await _ledgerService.GetAccountBalanceAsync(accountId, currency, ct);

            return Ok(new AccountBalanceResponse
            {
                AccountId = accountId,
                Currency = currency,
                Balance = balance,
                AsOf = DateTime.UtcNow
            });
        }

        /// <summary>
        /// Get Nostro/Vostro status
        /// </summary>
        [HttpGet("ledger/nostro-vostro/{nostroAccountId}")]
        [ProducesResponseType(typeof(NostroVostroMirror), 200)]
        public async Task<IActionResult> GetNostroVostroStatus(
            string nostroAccountId,
            CancellationToken ct)
        {
            var mirror = await _ledgerService.GetNostroVostroStatusAsync(nostroAccountId, ct);
            return Ok(mirror);
        }

        /// <summary>
        /// Reconcile Nostro/Vostro accounts
        /// </summary>
        [HttpPost("ledger/nostro-vostro/{mirrorId}/reconcile")]
        [ProducesResponseType(typeof(ReconciliationResponse), 200)]
        public async Task<IActionResult> ReconcileNostroVostro(
            string mirrorId,
            CancellationToken ct)
        {
            var success = await _ledgerService.ReconcileNostroVostroAsync(mirrorId, ct);

            return Ok(new ReconciliationResponse
            {
                MirrorId = mirrorId,
                Success = success,
                ReconciledAt = DateTime.UtcNow
            });
        }

        #endregion

        #region Callback Endpoints

        /// <summary>
        /// Register callback URL for a transaction
        /// </summary>
        [HttpPost("callback/register")]
        [ProducesResponseType(typeof(CallbackRegistrationResponse), 200)]
        public async Task<IActionResult> RegisterCallback(
            [FromQuery] string transactionId,
            [FromQuery] string callbackUrl,
            CancellationToken ct)
        {
            var success = await _callbackService.RegisterCallbackUrlAsync(transactionId, callbackUrl, ct);

            return Ok(new CallbackRegistrationResponse
            {
                TransactionId = transactionId,
                CallbackUrl = callbackUrl,
                Success = success,
                RegisteredAt = DateTime.UtcNow
            });
        }

        /// <summary>
        /// Get callback history for a transaction
        /// </summary>
        [HttpGet("callback/history/{transactionId}")]
        [ProducesResponseType(typeof(CallbackHistoryResponse), 200)]
        public async Task<IActionResult> GetCallbackHistory(
            string transactionId,
            CancellationToken ct)
        {
            var history = await _callbackService.GetCallbackHistoryAsync(transactionId, ct);

            return Ok(new CallbackHistoryResponse
            {
                TransactionId = transactionId,
                Callbacks = history,
                Count = history.Count
            });
        }

        /// <summary>
        /// Receive callback from external systems (webhook endpoint)
        /// </summary>
        [HttpPost("callback/receive")]
        [AllowAnonymous]
        public async Task<IActionResult> ReceiveCallback(
            [FromBody] SandboxCallback callback,
            CancellationToken ct)
        {
            _logger.LogInformation("[JPM-API] Received callback {CallbackId} for {TransactionId}",
                callback.CallbackId, callback.TransactionId);

            // Process the callback
            callback.DeliveryStatus = "RECEIVED";
            callback.DeliveredAt = DateTime.UtcNow;

            await Task.CompletedTask;

            return Ok(new { received = true, callbackId = callback.CallbackId });
        }

        #endregion

        #region Post-Payment Report Endpoint

        /// <summary>
        /// Generate post-payment report for a transaction
        /// </summary>
        [HttpGet("postpaymentreport")]
        [ProducesResponseType(typeof(PostPaymentReportResponse), 200)]
        public async Task<IActionResult> GetPostPaymentReport(
            [FromQuery] string uetr,
            [FromQuery] string pid,
            CancellationToken ct)
        {
            _logger.LogInformation("[JPM-API] Generating post-payment report for UETR: {UETR}, PID: {PID}",
                uetr, pid);

            // Get payment status
            var statusRequest = new JpmStatusRequest
            {
                UETR = uetr,
                InstructionId = pid,
                IncludeTrace = true,
                IncludeHistory = true
            };
            var statusResult = await _orchestrationService.GetPaymentStatusAsync(statusRequest, ct);

            // Get visibility data
            var visibilityRequest = new JpmVisibilityRequest
            {
                TransactionId = pid,
                IncludeOmniView = true,
                IncludeUvLick = true,
                IncludeLedgerTrace = true,
                TraceLevels = 5
            };
            var visibilityResult = await _orchestrationService.GetVisibilityDataAsync(visibilityRequest, ct);

            return Ok(new PostPaymentReportResponse
            {
                Success = true,
                UETR = uetr,
                PID = pid,
                PaymentStatus = statusResult.PaymentStatus,
                VisibilityData = visibilityResult,
                GeneratedAt = DateTime.UtcNow,
                ReportId = $"PPR-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString()[..8]}"
            });
        }

        #endregion
    }

    #region Response Models

    public class Pacs008Response
    {
        public bool Success { get; set; }
        public Pacs008Message? Message { get; set; }
    }

    public class TraceLogsResponse
    {
        public string TransactionId { get; set; } = string.Empty;
        public System.Collections.Generic.List<SandboxTraceLog> Logs { get; set; } = new();
        public int Count { get; set; }
    }

    public class LedgerEntriesResponse
    {
        public string AccountId { get; set; } = string.Empty;
        public System.Collections.Generic.List<SandboxLedgerEntry> Entries { get; set; } = new();
        public int Count { get; set; }
    }

    public class AccountBalanceResponse
    {
        public string AccountId { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public decimal Balance { get; set; }
        public DateTime AsOf { get; set; }
    }

    public class ReconciliationResponse
    {
        public string MirrorId { get; set; } = string.Empty;
        public bool Success { get; set; }
        public DateTime ReconciledAt { get; set; }
    }

    public class CallbackRegistrationResponse
    {
        public string TransactionId { get; set; } = string.Empty;
        public string CallbackUrl { get; set; } = string.Empty;
        public bool Success { get; set; }
        public DateTime RegisteredAt { get; set; }
    }

    public class CallbackHistoryResponse
    {
        public string TransactionId { get; set; } = string.Empty;
        public System.Collections.Generic.List<SandboxCallback> Callbacks { get; set; } = new();
        public int Count { get; set; }
    }

    public class PostPaymentReportResponse
    {
        public bool Success { get; set; }
        public string UETR { get; set; } = string.Empty;
        public string PID { get; set; } = string.Empty;
        public JpmPaymentStatus? PaymentStatus { get; set; }
        public JpmVisibilityResponse? VisibilityData { get; set; }
        public DateTime GeneratedAt { get; set; }
        public string ReportId { get; set; } = string.Empty;
    }

    #endregion
}
