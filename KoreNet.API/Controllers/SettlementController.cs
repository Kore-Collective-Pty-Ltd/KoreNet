using Microsoft.AspNetCore.Authorization;
using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Models;
using KoreNet.API.Services;
using ComprehensiveSettlementRequestModel = KoreNet.API.Models.ComprehensiveSettlementRequest;
using ComprehensiveSettlementResultModel = KoreNet.API.Models.ComprehensiveSettlementResult;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Fabric.Data.Repositories;
using Fabric.Data.Entities;
using global::Common.Fabric.Services;
using KoreNet.API.Handlers;
using System.Text.Json;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Authorize]
    public partial class SettlementController : ControllerBase
    {
        private readonly SettlementCompletionService _svc;
        private readonly ISettlementTransactionRepository _settlementRepo;
        private readonly IReconciliationService _reconciliationService;
        private readonly IVaultHandler _vaultHandler;
        private readonly ITreasuryBookingPostQueryService _treasuryBookingPostQueryService;
        private readonly IAtomicSettlementService _atomicSettlementService;
        private readonly ISettlementOrchestrator _settlementOrchestrator;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        // Optional so existing test/manual constructions still compile; a null
        // lookup fails CLOSED (no bank confirmation can ever be claimed).
        private readonly IBankConfirmationLookup? _bankConfirmations;
        private readonly ILogger<SettlementController> _logger;

        public SettlementController(
            SettlementCompletionService svc,
            ISettlementTransactionRepository settlementRepo,
            IReconciliationService reconciliationService,
            IVaultHandler vaultHandler,
            ITreasuryBookingPostQueryService treasuryBookingPostQueryService,
            IAtomicSettlementService atomicSettlementService,
            ISettlementOrchestrator settlementOrchestrator,
            ILogger<SettlementController> logger,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService,
            IBankConfirmationLookup? bankConfirmations = null)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _bankConfirmations = bankConfirmations;
            _svc = svc;
            _settlementRepo = settlementRepo;
            _reconciliationService = reconciliationService;
            _vaultHandler = vaultHandler;
            _treasuryBookingPostQueryService = treasuryBookingPostQueryService;
            _atomicSettlementService = atomicSettlementService;
            _settlementOrchestrator = settlementOrchestrator;
            _logger = logger;
        }
        /// <summary>
        /// Complete.
        /// </summary>
        /// <param name="req">The req parameter.</param>
        /// <param name="ct">The ct parameter.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("api/settlement/complete")]
        public async Task<IActionResult> Complete([FromBody] SettlementCompleteRequest req, CancellationToken ct)
        {
            var result = await _svc.CompleteAsync(req, ct);
            return Ok(result);
        }
        /// <summary>
        /// Get Pending For Post.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("/v1/settlement/pending_for_post")]
        public async Task<IActionResult> GetPendingForPost([FromQuery] int limit = 100)
        {
            try
            {
                var pendingTransactions = await _settlementRepo.GetPendingForPostAsync(limit);
                
                var response = pendingTransactions.Select(t => new
                {
                    id = t.Id,
                    paymentId = t.PaymentId,
                    status = t.Status,
                    glPosted = t.GlPosted,
                    amount = t.Amount,
                    currency = t.Currency,
                    customerId = t.CustomerId,
                    customerName = t.CustomerName,
                    bankName = t.BankName,
                    bankSwift = t.BankSwift,
                    vaultId = t.VaultId,
                    settlementReference = t.SettlementReference,
                    uetr = t.Uetr,
                    accountNumber = t.AccountNumber,
                    branchCode = t.BranchCode,
                    glAccount = t.GlAccount,
                    description = t.Description,
                    metadata = t.Metadata != null ? JsonSerializer.Deserialize<object>(t.Metadata) : null,
                    createdAt = t.CreatedAt,
                    settledAt = t.SettledAt,
                    retryCount = t.RetryCount
                }).ToList();

                _logger.LogInformation("Retrieved {Count} pending settlements for GL posting", response.Count);
                return Ok(response);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error retrieving pending settlements");
                return StatusCode(500, new { error = "Failed to retrieve pending settlements" });
            }
        }
        /// <summary>
        /// Post To Customer And GL.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        // Route moved to TransferExecutionController (~/api/settlement/postToCustomerAndGL).
        // SettlementController fails DI activation in production (empty HTTP 500 on all actions).
        [NonAction]
        public async Task<IActionResult> PostToCustomerAndGL([FromBody] PostToGLRequest request)
        {
            try
            {
                var settlement = await _settlementRepo.GetAsync(request.SettlementId);
                if (settlement == null)
                {
                    return NotFound(new { error = "Settlement transaction not found" });
                }

                if (settlement.GlPosted)
                {
                    return BadRequest(new { error = "Settlement already posted to GL" });
                }

                var glEntry = new
                {
                    AccountNumber = settlement.GlAccount ?? "1100",
                    DebitAmount = settlement.Amount,
                    CreditAmount = 0m,
                    Currency = settlement.Currency,
                    Description = settlement.Description ?? $"Settlement for {settlement.PaymentId}",
                    Reference = settlement.SettlementReference ?? settlement.PaymentId,
                    TransactionDate = DateTime.UtcNow,
                    CustomerId = settlement.CustomerId,
                    CustomerName = settlement.CustomerName,
                    BankName = settlement.BankName,
                    VaultId = settlement.VaultId,
                    Metadata = new
                    {
                        SettlementId = settlement.Id,
                        PaymentId = settlement.PaymentId,
                        UETR = settlement.Uetr,
                        Source = "LedgerWatcher"
                    }
                };

                _logger.LogInformation("Posting settlement {SettlementId} to GL account {GLAccount} for amount {Amount} {Currency}",
                    settlement.Id, glEntry.AccountNumber, settlement.Amount, settlement.Currency);

                var success = await _settlementRepo.MarkAsPostedAsync(settlement.Id, DateTime.UtcNow);
                
                if (success)
                {
                    _logger.LogInformation("Successfully posted settlement {SettlementId} to customer and GL", settlement.Id);
                    return Ok(new
                    {
                        message = "Posted to customer balance and GL",
                        settlementId = settlement.Id,
                        paymentId = settlement.PaymentId,
                        glEntry = glEntry,
                        postedAt = DateTime.UtcNow
                    });
                }
                else
                {
                    return StatusCode(500, new { error = "Failed to mark settlement as posted" });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error posting to customer and GL");
                if (request != null && request.SettlementId != Guid.Empty)
                {
                    await _settlementRepo.RecordErrorAsync(request.SettlementId, ex.Message);
                }
                return StatusCode(500, new { error = "GL posting failed", details = ex.Message });
            }
        }
        /// <summary>
        /// Reconcile Ledger.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("/api/ledger/reconcile")]
        public async Task<IActionResult> ReconcileLedger([FromBody] ReconcileRequest request)
        {
            try
            {
                var settlement = await _settlementRepo.GetAsync(request.SettlementId);
                if (settlement == null)
                {
                    return NotFound(new { error = "Settlement transaction not found" });
                }

                _logger.LogInformation("Reconciling ledger for settlement {SettlementId}", settlement.Id);

                var reconciliationResult = await _reconciliationService.ReconcileAsync(
                    settlement.PaymentId,
                    settlement.Amount,
                    settlement.Currency);

                if (reconciliationResult)
                {
                    await _settlementRepo.MarkAsReconciledAsync(settlement.Id, DateTime.UtcNow);

                    _logger.LogInformation("Successfully reconciled settlement {SettlementId}", settlement.Id);
                    // Internal reconciliation is an INTERNAL milestone only. It is not
                    // rail settlement, destination posting, or beneficiary credit and
                    // must never be reported as such.
                    return Ok(new
                    {
                        message = "Ledger reconciled",
                        settlementId = settlement.Id,
                        paymentId = settlement.PaymentId,
                        reconciledAt = DateTime.UtcNow,
                        status = "reconciled",
                        evidenceClass = "INTERNAL_RECONCILIATION",
                        authoritative = false,
                        note = "Internal ledger reconciliation milestone; not bank/network settlement evidence."
                    });
                }
                else
                {
                    return StatusCode(500, new { error = "Reconciliation failed" });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error reconciling ledger");
                await _settlementRepo.RecordErrorAsync(request.SettlementId, ex.Message);
                return StatusCode(500, new { error = "Ledger reconciliation failed", details = ex.Message });
            }
        }
        /// <summary>
        /// Rebind Vault.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("/api/vault/rebind")]
        public async Task<IActionResult> RebindVault([FromBody] VaultRebindRequest request, CancellationToken ct)
        {
            try
            {
                var settlement = await _settlementRepo.GetAsync(request.SettlementId);
                if (settlement == null)
                {
                    return NotFound(new { error = "Settlement transaction not found" });
                }

                if (string.IsNullOrEmpty(settlement.VaultId))
                {
                    return BadRequest(new { error = "No vault ID associated with settlement" });
                }

                // Vault rebind is an internal vault-delivery milestone. It may only run
                // against a settlement that has bank-originated evidence behind it —
                // rebinding on internal flags alone would fabricate a post-settlement
                // state that never occurred at a bank. The confirmation must match the
                // settlement's UETR AND instructed amount AND currency.
                var confirmedByBank = _bankConfirmations is not null
                    && await _bankConfirmations.HasConfirmationAsync(settlement.Uetr, settlement.Amount, settlement.Currency, ct);
                if (!confirmedByBank)
                {
                    return StatusCode(409, new
                    {
                        error = "BANK_CONFIRMATION_REQUIRED",
                        settlementId = settlement.Id,
                        uetr = settlement.Uetr,
                        message = "Vault rebind requires a bank-originated confirmation for this settlement's UETR"
                    });
                }

                _logger.LogInformation("Rebinding vault {VaultId} for settlement {SettlementId}",
                    settlement.VaultId, settlement.Id);

                await _vaultHandler.RebindAfterSettlementAsync(
                    settlement.VaultId,
                    settlement.PaymentId,
                    settlement.Amount,
                    settlement.Currency);

                _logger.LogInformation("Successfully rebound vault {VaultId} for settlement {SettlementId}", 
                    settlement.VaultId, settlement.Id);

                return Ok(new
                {
                    message = "Vault rebound after settlement",
                    settlementId = settlement.Id,
                    vaultId = settlement.VaultId,
                    paymentId = settlement.PaymentId,
                    reboundAt = DateTime.UtcNow,
                    evidenceClass = "INTERNAL_VAULT_DELIVERY",
                    beneficiaryCredit = false,
                    note = "Internal vault delivery only; not beneficiary credit unless the instruction explicitly named this vault."
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error rebinding vault");
                await _settlementRepo.RecordErrorAsync(request.SettlementId, ex.Message);
                return StatusCode(500, new { error = "Vault rebind failed", details = ex.Message });
            }
        }
        /// <summary>
        /// Initiate a new settlement for a bank payment.
        /// This endpoint accepts minimal payload for LICK authentication compatibility.
        /// </summary>
        [HttpPost("api/settlement/initiate")]
        public async Task<IActionResult> InitiateSettlement([FromBody] SettlementInitiateRequest request)
        {
            try
            {
                _logger.LogInformation("Initiating settlement for KoreID: {KoreId}, Amount: {Amount} {Currency}",
                    request.KoreId, request.Amount, request.Currency);

                // Check for existing settlement
                var existingSettlement = await _settlementRepo.GetByPaymentIdAsync(request.SettlementId ?? request.KoreId);
                if (existingSettlement != null)
                {
                    _logger.LogInformation("Settlement already exists for {KoreId}, returning existing record", request.KoreId);
                    return Ok(new
                    {
                        settlementId = existingSettlement.Id,
                        koreId = request.KoreId,
                        status = existingSettlement.Status,
                        message = "Settlement already exists",
                        createdAt = existingSettlement.CreatedAt
                    });
                }

                var orchestratorResult = await _settlementOrchestrator.ExecuteAsync(
                    new ComprehensiveSettlementRequestModel
                    {
                        SettlementId = request.SettlementId ?? request.KoreId,
                        TotalAmount = request.Amount,
                        Currency = request.Currency,
                        SettlementType = "ATOMIC",
                        RequireAtomicSettlement = true,
                        TransactionReferences = new List<string> { request.KoreId },
                        RunReconciliation = true,
                        GenerateReports = true,
                        IncludeProofOfReserves = true,
                        IncludeCertificates = true
                    });

                if (!orchestratorResult.Success)
                {
                    _logger.LogWarning("Settlement orchestration failed for {SettlementId}: {Errors}", request.SettlementId ?? request.KoreId, string.Join("; ", orchestratorResult.Errors));
                    return StatusCode(502, new
                    {
                        error = "Settlement orchestration failed",
                        status = orchestratorResult.Status,
                        details = string.Join("; ", orchestratorResult.Errors)
                    });
                }

                // Create new settlement record
                var settlement = new SettlementTransactionEntity
                {
                    PaymentId = request.SettlementId ?? request.KoreId,
                    Status = "PENDING_SETTLEMENT",
                    GlPosted = false,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    AccountNumber = request.SourceAccount,
                    SettlementReference = request.DestinationAccount,
                    Description = $"Settlement initiated for {request.KoreId}",
                    Metadata = JsonSerializer.Serialize(new
                    {
                        koreId = request.KoreId,
                        orchestratorSettlementId = orchestratorResult.SettlementId,
                        sourceAccount = request.SourceAccount,
                        destinationAccount = request.DestinationAccount,
                        ledgersSettled = orchestratorResult.LedgerResults.Count,
                        initiatedAt = DateTime.UtcNow
                    })
                };

                var created = await _settlementRepo.CreateAsync(settlement);

                _logger.LogInformation("Settlement initiated: {SettlementId} for KoreID: {KoreId}",
                    created.Id, request.KoreId);

                return Ok(new
                {
                    settlementId = created.Id,
                    koreId = request.KoreId,
                    orchestratorSettlementId = orchestratorResult.SettlementId,
                    status = "PENDING_SETTLEMENT",
                    message = "Settlement initiated successfully",
                    createdAt = created.CreatedAt
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error initiating settlement for KoreID: {KoreId}", request.KoreId);
                return StatusCode(500, new { error = "Settlement initiation failed", details = ex.Message });
            }
        }

        // Universal settlement endpoint moved to PaymentOpsController for DI resilience
        /// <summary>
        /// V1 settlement creation endpoint.
        /// Alias for /api/settlement/initiate for backward compatibility.
        /// </summary>
        [HttpPost("api/v1/settlement/create")]
        public async Task<IActionResult> CreateSettlementV1([FromBody] SettlementInitiateRequest request)
        {
            try
            {
                _logger.LogInformation("V1 settlement creation for KoreID: {KoreId}", request.KoreId);

                // Delegate to the standard initiate endpoint
                return await InitiateSettlement(request);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error in V1 settlement creation");
                return StatusCode(500, new { error = "V1 settlement creation failed", details = ex.Message });
            }
        }
        /// <summary>
        /// Create Settlement.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("api/settlement/create")]
        public async Task<IActionResult> CreateSettlement([FromBody] CreateSettlementRequest request)
        {
            try
            {
                var existingSettlement = await _settlementRepo.GetByPaymentIdAsync(request.PaymentId);
                if (existingSettlement != null)
                {
                    return BadRequest(new { error = "Settlement already exists for this payment" });
                }

                var settlement = new SettlementTransactionEntity
                {
                    PaymentId = request.PaymentId,
                    Status = "SETTLEMENT_PENDING_GL_POST",
                    GlPosted = false,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    CustomerId = request.CustomerId,
                    CustomerName = request.CustomerName,
                    BankName = request.BankName,
                    BankSwift = request.BankSwift,
                    VaultId = request.VaultId,
                    SettlementReference = request.SettlementReference,
                    Uetr = request.Uetr,
                    AccountNumber = request.AccountNumber,
                    BranchCode = request.BranchCode,
                    GlAccount = request.GlAccount,
                    Description = request.Description,
                    Metadata = request.Metadata != null ? JsonSerializer.Serialize(request.Metadata) : null,
                    SettledAt = null
                };

                var created = await _settlementRepo.CreateAsync(settlement);
                
                _logger.LogInformation("Created settlement transaction {SettlementId} for payment {PaymentId}",
                    created.Id, created.PaymentId);

                return Ok(new
                {
                    message = "Settlement created",
                    settlementId = created.Id,
                    paymentId = created.PaymentId,
                    status = created.Status,
                    glPosted = created.GlPosted
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error creating settlement");
                return StatusCode(500, new { error = "Settlement creation failed", details = ex.Message });
            }
        }
        /// <summary>
        /// Triggers a treasury booking post query in Dynamics to encourage posting
        /// to the customer/beneficiary ledger for a specific transaction.
        /// </summary>
        [HttpPost("api/treasury/booking/post-query")]
        public async Task<IActionResult> TriggerTreasuryBookingPostQuery(
            [FromBody] TreasuryBookingPostQueryRequest request,
            CancellationToken ct)
        {
            try
            {
                if (request == null
                    || string.IsNullOrWhiteSpace(request.Uetr)
                    || request.Amount <= 0
                    || string.IsNullOrWhiteSpace(request.Currency))
                {
                    return BadRequest(new
                    {
                        error = "INVALID_REQUEST",
                        message = "Uetr, a positive Amount and Currency are required"
                    });
                }

                _logger.LogInformation(
                    "Triggering treasury booking post query for KoreId: {KoreId}, Amount: {Amount} {Currency}",
                    request.KoreId, request.Amount, request.Currency);

                // This alias produces beneficiary-ledger posting evidence (the
                // Dynamics entry asserts BENEFICIARY_LEDGER_CREDITED / SPENDABLE).
                // It must not bypass the bank-confirmation gate the main
                // settlement paths enforce: a captured inward bank confirmation
                // matching UETR + amount + currency is required, fail-closed.
                var confirmedByBank = _bankConfirmations is not null
                    && await _bankConfirmations.HasConfirmationAsync(request.Uetr, request.Amount, request.Currency, ct);
                if (!confirmedByBank)
                {
                    _logger.LogWarning(
                        "Treasury booking post query refused for KoreId {KoreId} uetr={Uetr}: no matching bank-originated confirmation",
                        request.KoreId, request.Uetr);
                    return StatusCode(409, new
                    {
                        error = "BANK_CONFIRMATION_REQUIRED",
                        koreId = request.KoreId,
                        uetr = request.Uetr,
                        message = "Treasury booking post query requires a bank-originated confirmation matching this UETR, amount and currency"
                    });
                }

                var postRequest = new global::Common.Fabric.Services.TreasuryBookingPostRequest
                {
                    KoreId = request.KoreId,
                    Uetr = request.Uetr,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    BeneficiaryName = request.BeneficiaryName,
                    BeneficiaryAccount = request.BeneficiaryAccount
                };

                var result = await _treasuryBookingPostQueryService.TriggerPostQueryAsync(postRequest, ct);

                if (result.Success)
                {
                    _logger.LogInformation(
                        "Treasury booking post query completed successfully for KoreId: {KoreId}",
                        request.KoreId);

                    return Ok(new
                    {
                        message = "Treasury booking post query triggered successfully",
                        postId = result.PostId,
                        koreId = result.KoreId,
                        status = result.Status,
                        evidenceClass = "BANK_CONFIRMATION",
                        dynamicsEntry = result.DynamicsEntry,
                        ledgerPostings = result.LedgerPostingResults,
                        duration = result.Duration.TotalMilliseconds
                    });
                }
                else
                {
                    _logger.LogWarning(
                        "Treasury booking post query partially completed for KoreId: {KoreId}. Status: {Status}",
                        request.KoreId, result.Status);

                    return Ok(new
                    {
                        message = "Treasury booking post query completed with partial success",
                        postId = result.PostId,
                        koreId = result.KoreId,
                        status = result.Status,
                        error = result.ErrorMessage,
                        evidenceClass = "BANK_CONFIRMATION",
                        dynamicsEntry = result.DynamicsEntry,
                        ledgerPostings = result.LedgerPostingResults,
                        duration = result.Duration.TotalMilliseconds
                    });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error triggering treasury booking post query for KoreId: {KoreId}", request.KoreId);
                return StatusCode(500, new { error = "Treasury booking post query failed", details = ex.Message });
            }
        }
        /// <summary>
        /// Triggers treasury booking post queries for all transactions released to beneficiary ledger.
        /// This endpoint processes multiple transactions in batch to encourage posting to customer/beneficiary ledger.
        /// </summary>
        [HttpPost("api/treasury/booking/post-query/batch")]
        public async Task<IActionResult> TriggerBatchTreasuryBookingPostQuery(
            [FromBody] TreasuryBookingBatchPostQueryRequest request,
            CancellationToken ct)
        {
            try
            {
                if (request?.Transactions == null || request.Transactions.Count == 0)
                {
                    return BadRequest(new { error = "INVALID_REQUEST", message = "At least one transaction is required" });
                }

                _logger.LogInformation(
                    "Triggering batch treasury booking post query for {Count} transactions",
                    request.Transactions.Count);

                // Each batch item mints beneficiary-ledger posting evidence, so
                // every transaction must individually satisfy the bank-confirmation
                // gate (UETR + amount + currency). Items without a matching
                // captured confirmation are refused and reported, never posted.
                var confirmedTransactions = new List<TreasuryBookingPostQueryRequest>();
                var refusedTransactions = new List<object>();
                foreach (var transaction in request.Transactions)
                {
                    var itemConfirmed = transaction != null
                        && !string.IsNullOrWhiteSpace(transaction.Uetr)
                        && transaction.Amount > 0
                        && !string.IsNullOrWhiteSpace(transaction.Currency)
                        && _bankConfirmations is not null
                        && await _bankConfirmations.HasConfirmationAsync(transaction.Uetr, transaction.Amount, transaction.Currency, ct);

                    if (itemConfirmed)
                    {
                        confirmedTransactions.Add(transaction);
                    }
                    else
                    {
                        refusedTransactions.Add(new
                        {
                            koreId = transaction?.KoreId,
                            uetr = transaction?.Uetr,
                            amount = transaction?.Amount,
                            currency = transaction?.Currency,
                            error = "BANK_CONFIRMATION_REQUIRED",
                            message = "No bank-originated confirmation matching this UETR, amount and currency"
                        });
                    }
                }

                if (confirmedTransactions.Count == 0)
                {
                    _logger.LogWarning(
                        "Batch treasury booking post query refused: none of {Count} transactions have matching bank confirmation",
                        request.Transactions.Count);
                    return StatusCode(409, new
                    {
                        error = "BANK_CONFIRMATION_REQUIRED",
                        message = "No transaction in the batch has a bank-originated confirmation matching UETR, amount and currency",
                        refused = refusedTransactions
                    });
                }

                var batchRequest = new TreasuryBookingBatchPostRequest
                {
                    Transactions = confirmedTransactions.Select(t => new BeneficiaryLedgerTransaction
                    {
                        KoreId = t.KoreId,
                        Uetr = t.Uetr,
                        Amount = t.Amount,
                        Currency = t.Currency,
                        BeneficiaryName = t.BeneficiaryName,
                        BeneficiaryAccount = t.BeneficiaryAccount
                    }).ToList()
                };

                var result = await _treasuryBookingPostQueryService.TriggerBatchPostQueryAsync(batchRequest, ct);

                _logger.LogInformation(
                    "Batch treasury booking post query completed. Total: {Total}, Success: {Success}, Failed: {Failed}",
                    result.TotalProcessed, result.SuccessCount, result.FailedCount);

                return Ok(new
                {
                    message = result.Success
                        ? "Batch treasury booking post query completed successfully"
                        : "Batch treasury booking post query completed with some failures",
                    batchId = result.BatchId,
                    status = result.Status,
                    totalProcessed = result.TotalProcessed,
                    successCount = result.SuccessCount,
                    failedCount = result.FailedCount,
                    refusedCount = refusedTransactions.Count,
                    refused = refusedTransactions,
                    evidenceClass = "BANK_CONFIRMATION",
                    results = result.Results.Select(r => new
                    {
                        postId = r.PostId,
                        koreId = r.KoreId,
                        success = r.Success,
                        status = r.Status,
                        error = r.ErrorMessage
                    }),
                    duration = result.Duration.TotalMilliseconds
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error triggering batch treasury booking post query");
                return StatusCode(500, new { error = "Batch treasury booking post query failed", details = ex.Message });
            }
        }
        /// <summary>
        /// Gets all transactions that have been released to beneficiary ledger but not yet posted.
        /// These transactions are candidates for treasury booking post queries.
        /// </summary>
        [HttpGet("api/treasury/booking/released-to-beneficiary")]
        public async Task<IActionResult> GetReleasedToBeneficiaryLedger(
            [FromQuery] int limit = 100,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "Retrieving transactions released to beneficiary ledger (limit: {Limit})",
                    limit);

                var transactions = await _treasuryBookingPostQueryService.GetReleasedToBeneficiaryLedgerAsync(limit, ct);

                return Ok(new
                {
                    message = "Retrieved transactions released to beneficiary ledger",
                    count = transactions.Count,
                    transactions = transactions.Select(t => new
                    {
                        koreId = t.KoreId,
                        uetr = t.Uetr,
                        amount = t.Amount,
                        currency = t.Currency,
                        beneficiaryName = t.BeneficiaryName,
                        beneficiaryAccount = t.BeneficiaryAccount,
                        status = t.Status,
                        releasedAt = t.ReleasedAt
                    })
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error retrieving transactions released to beneficiary ledger");
                return StatusCode(500, new { error = "Failed to retrieve transactions", details = ex.Message });
            }
        }
        /// <summary>
        /// Readiness.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("readiness")]
        [AllowAnonymous]
        public IActionResult Readiness()
        {
        return KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);
        }
        /// <summary>
        /// Metrics.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("api/settlement/metrics")]
        [AllowAnonymous]
        public IActionResult Metrics()
        {
        return Ok(new
        {
        service = "Settlement",
        uptime = (DateTime.UtcNow - System.Diagnostics.Process.GetCurrentProcess().StartTime.ToUniversalTime()).TotalSeconds,
        requestCount = 0,
        errorCount = 0,
        timestamp = DateTime.UtcNow.ToString("O")
        });
        }
        /// <summary>
        /// Get Cross Integration Status.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("cross-integration/status")]
        [AllowAnonymous]
        [HttpPost("payment/cross-integration/status")]
    public async Task<IActionResult> GetCrossIntegrationStatus(CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "payment/cross-integration/status", null, ct);
        /// <summary>
        /// Lick Authenticate.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("lick/authenticate")]
        public async Task<IActionResult> LickAuthenticate([FromBody] object request, CancellationToken ct = default)
        {
            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "Settlement-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("Settlement", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "Settlement",
                timestamp = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Uv Visibility.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("uv/visibility")]
        public async Task<IActionResult> UvVisibility([FromBody] object request, CancellationToken ct = default)
        {
            var dashboard = await _visibilityService.GetSystemDashboardAsync(ct);
            return Ok(new
            {
                visible = true,
                modes = global::Common.Fabric.Services.UniversalVisibilityService.SupportedModes.Count,
                // Dashboard metrics are real, but spendability is never derivable
                // from an internal visibility dashboard — it requires bank-originated
                // evidence per payment, so it is reported UNVERIFIED here.
                apoState = "UNVERIFIED",
                pipeline = "UNVERIFIED",
                evidenceClass = "INTERNAL_DASHBOARD",
                authoritative = false,
                systemHealth = dashboard.SystemHealth.OverallHealth,
                activeAlerts = dashboard.ActiveAlerts.Count,
                escrowsActive = dashboard.EscrowMetrics.TotalActiveEscrows,
                service = "Settlement",
                timestamp = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Gfo Execute.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("gfo/execute")]
    public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "gfo/execute", request, ct);
        /// <summary>
        /// Cross Integration Sync.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("cross-integration/sync")]
    public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "cross-integration/sync", request, ct);
        /// <summary>
        /// Orchestrator Execute.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("orchestrator/execute")]
    public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);
}

    public class PostToGLRequest
    {
        [System.Text.Json.Serialization.JsonPropertyName("settlementId")]
        public Guid SettlementId { get; set; }
    }

    public class ReconcileRequest
    {
        public Guid SettlementId { get; set; }
    }

    public class VaultRebindRequest
    {
        public Guid SettlementId { get; set; }
    }

    public class CreateSettlementRequest
    {
        public string PaymentId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string? CustomerId { get; set; }
        public string? CustomerName { get; set; }
        public string? BankName { get; set; }
        public string? BankSwift { get; set; }
        public string? VaultId { get; set; }
        public string? SettlementReference { get; set; }
        public string? Uetr { get; set; }
        public string? AccountNumber { get; set; }
        public string? BranchCode { get; set; }
        public string? GlAccount { get; set; }
        public string? Description { get; set; }
        public object? Metadata { get; set; }
    }

    /// <summary>
    /// Minimal settlement initiation request for LICK authentication compatibility.
    /// Uses only essential fields to avoid JSON canonicalization issues.
    /// </summary>
    public class SettlementInitiateRequest
    {
        public string? SettlementId { get; set; }
        public string KoreId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string? SourceAccount { get; set; }
        public string? DestinationAccount { get; set; }
    }

    /// <summary>
    /// Request model for triggering a treasury booking post query in Dynamics
    /// to encourage posting to customer/beneficiary ledger.
    /// </summary>
    public class TreasuryBookingPostQueryRequest
    {
        public string KoreId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
    }

    /// <summary>
    /// Request model for batch treasury booking post queries.
    /// </summary>
    public class TreasuryBookingBatchPostQueryRequest
    {
        public List<TreasuryBookingPostQueryRequest> Transactions { get; set; } = new();
    }
}
