using Fabric.Data.Data.Models;
using KoreNet.API.Models;

namespace KoreNet.API.Services
{
    /// <summary>
    /// Executes the two-leg FNB internal treasury flow:
    ///   Leg 1 — KoreNet Vault  →  FNB Treasury Account   (vault-to-account, T+0)
    ///   Leg 2 — FNB Treasury Account  →  FNB Corporate Account  (account-to-account, T+0)
    ///
    /// Both transfers are same-bank FNB internal book transfers with idempotency keys.
    /// A Leg 2 failure triggers an automatic Leg 1 reversal to prevent fund leakage.
    /// Every state transition is persisted to TreasuryTransfers and written to the audit trail.
    /// </summary>
    public class FNBTreasuryFlowOrchestrator : IFNBTreasuryFlowOrchestrator
    {
        private readonly IFnbApiService _fnbApi;
        private readonly ITreasuryTransferService _transferService;
        private readonly IConfiguration _configuration;
        private readonly ILogger<FNBTreasuryFlowOrchestrator> _logger;

        public FNBTreasuryFlowOrchestrator(
            IFnbApiService fnbApi,
            ITreasuryTransferService transferService,
            IConfiguration configuration,
            ILogger<FNBTreasuryFlowOrchestrator> logger)
        {
            _fnbApi = fnbApi;
            _transferService = transferService;
            _configuration = configuration;
            _logger = logger;
        }

        public async Task<FnbTreasuryFlowResult> ExecuteVaultToTreasuryToCorporateAsync(
            FnbTreasuryFlowRequest request,
            CancellationToken cancellationToken = default)
        {
            var flowId = request.IdempotencyKey ?? Guid.NewGuid().ToString("N");
            var initiatedBy = request.InitiatedBy ?? _configuration["FnbApi:ServicePrincipal"] ?? "KORENET_API";
            var treasuryAccountId = _configuration["FNB:TreasuryAccountId"]
                ?? throw new FnbAccountBindingException("FNB:TreasuryAccountId is not configured.");
            var corporateAccountId = _configuration["FNB:CorporateAccountId"]
                ?? throw new FnbAccountBindingException("FNB:CorporateAccountId is not configured.");

            _logger.LogInformation(
                "[FNB-FLOW:{FlowId}] Starting two-leg treasury flow. Amount={Amount} {Currency} DryRun={DryRun}",
                flowId, request.Amount, request.Currency, request.DryRun);

            if (request.DryRun)
            {
                _logger.LogInformation("[FNB-FLOW:{FlowId}] DryRun=true — validation passed, no funds moved.", flowId);
                return new FnbTreasuryFlowResult
                {
                    Success = true,
                    FlowId = flowId,
                    Status = "DRY_RUN_OK",
                    ExecutedAt = DateTime.UtcNow,
                    IsDryRun = true
                };
            }

            // Persist the flow record before touching any external system.
            var transfer = await _transferService.CreateTransferAsync(new TreasuryTransfer
            {
                FromVaultId = request.VaultId,
                ToRecipientCode = corporateAccountId,
                Amount = request.Amount,
                Currency = request.Currency,
                TransferType = "FNB_VAULT_TO_TREASURY_TO_CORPORATE",
                Provider = "FNB",
                Method = "INTERNAL_BOOK_TRANSFER",
                Metadata = $"{{\"flowId\":\"{flowId}\",\"initiatedBy\":\"{initiatedBy}\",\"reference\":\"{request.Reference}\"}}"
            });

            string? leg1TransferId = null;
            string? leg2TransferId = null;

            try
            {
                // ── Leg 1: Vault → Treasury Account ──────────────────────────────────
                _logger.LogInformation("[FNB-FLOW:{FlowId}] Executing Leg 1: Vault={VaultId} → Treasury={TreasuryAccount}",
                    flowId, request.VaultId, MaskAccount(treasuryAccountId));

                var leg1Result = await _fnbApi.TransferFromVaultToAccountAsync(new FnbVaultToAccountRequest
                {
                    VaultId = request.VaultId,
                    AccountId = treasuryAccountId,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    Reference = $"{request.Reference}-L1",
                    IdempotencyKey = $"{flowId}-L1",
                    InitiatedBy = initiatedBy
                });

                if (!leg1Result.Success)
                {
                    _logger.LogError("[FNB-FLOW:{FlowId}] Leg 1 failed: {Error}", flowId, leg1Result.Error);
                    await _transferService.UpdateTransferStatusAsync(
                        transfer.TransferId, "failed", errorMessage: $"Leg1: {leg1Result.Error}");

                    return new FnbTreasuryFlowResult
                    {
                        Success = false,
                        FlowId = flowId,
                        Status = "LEG1_FAILED",
                        Error = leg1Result.Error,
                        ExecutedAt = DateTime.UtcNow
                    };
                }

                leg1TransferId = leg1Result.TransferId;
                _logger.LogInformation("[FNB-FLOW:{FlowId}] Leg 1 succeeded. TransferId={Leg1Id}", flowId, leg1TransferId);

                // ── Leg 2: Treasury Account → Corporate Account ───────────────────────
                _logger.LogInformation("[FNB-FLOW:{FlowId}] Executing Leg 2: Treasury={TreasuryAccount} → Corporate={CorporateAccount}",
                    flowId, MaskAccount(treasuryAccountId), MaskAccount(corporateAccountId));

                var leg2Result = await _fnbApi.TransferBetweenAccountsAsync(new FnbAccountToAccountRequest
                {
                    SourceAccountId = treasuryAccountId,
                    DestinationAccountId = corporateAccountId,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    Reference = $"{request.Reference}-L2",
                    IdempotencyKey = $"{flowId}-L2",
                    InitiatedBy = initiatedBy
                });

                if (!leg2Result.Success)
                {
                    _logger.LogError("[FNB-FLOW:{FlowId}] Leg 2 failed: {Error}. Attempting Leg 1 reversal.", flowId, leg2Result.Error);

                    await AttemptLeg1ReversalAsync(flowId, leg1TransferId, request, treasuryAccountId, initiatedBy);

                    await _transferService.UpdateTransferStatusAsync(
                        transfer.TransferId, "failed",
                        providerReference: leg1TransferId,
                        errorMessage: $"Leg2: {leg2Result.Error}");

                    return new FnbTreasuryFlowResult
                    {
                        Success = false,
                        FlowId = flowId,
                        Leg1TransferId = leg1TransferId,
                        Status = "LEG2_FAILED_REVERSED",
                        Error = leg2Result.Error,
                        ExecutedAt = DateTime.UtcNow
                    };
                }

                leg2TransferId = leg2Result.TransferId;
                _logger.LogInformation("[FNB-FLOW:{FlowId}] Leg 2 succeeded. TransferId={Leg2Id}", flowId, leg2TransferId);

                // ── Finalise ──────────────────────────────────────────────────────────
                await _transferService.UpdateTransferStatusAsync(
                    transfer.TransferId, "success",
                    providerReference: $"{leg1TransferId}|{leg2TransferId}");

                _logger.LogInformation(
                    "[FNB-FLOW:{FlowId}] Two-leg flow completed successfully. Leg1={Leg1Id} Leg2={Leg2Id}",
                    flowId, leg1TransferId, leg2TransferId);

                return new FnbTreasuryFlowResult
                {
                    Success = true,
                    FlowId = flowId,
                    Leg1TransferId = leg1TransferId,
                    Leg2TransferId = leg2TransferId,
                    Status = "COMPLETED",
                    ExecutedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[FNB-FLOW:{FlowId}] Unhandled exception during treasury flow.", flowId);
                throw;
            }
        }

        public Task<FnbTreasuryFlowResult> ExecuteBoundVaultToTreasuryToCorporateAsync(
            FnbBoundTreasuryFlowRequest request,
            CancellationToken cancellationToken = default)
        {
            var treasuryAccountId = _configuration["FNB:TreasuryAccountId"]
                ?? throw new InvalidOperationException("FNB:TreasuryAccountId is not configured.");
            var corporateAccountId = _configuration["FNB:CorporateAccountId"]
                ?? throw new InvalidOperationException("FNB:CorporateAccountId is not configured.");
            if (!string.Equals(request.ExpectedTreasuryAccountId, treasuryAccountId, StringComparison.Ordinal) ||
                !string.Equals(request.ExpectedCorporateAccountId, corporateAccountId, StringComparison.Ordinal))
            {
                throw new FnbAccountBindingException("FNB treasury account binding mismatch.");
            }

            request.DryRun = false;
            return ExecuteVaultToTreasuryToCorporateAsync(request, cancellationToken);
        }

        /// <summary>
        /// Best-effort reversal of a completed Leg 1 when Leg 2 fails.
        /// Logs outcome but does not throw — the caller handles the failed state.
        /// </summary>
        private async Task AttemptLeg1ReversalAsync(
            string flowId,
            string leg1TransferId,
            FnbTreasuryFlowRequest original,
            string treasuryAccountId,
            string initiatedBy)
        {
            try
            {
                var reversalResult = await _fnbApi.TransferBetweenAccountsAsync(new FnbAccountToAccountRequest
                {
                    SourceAccountId = treasuryAccountId,
                    DestinationAccountId = original.VaultId,
                    Amount = original.Amount,
                    Currency = original.Currency,
                    Reference = $"REVERSAL-{leg1TransferId}",
                    IdempotencyKey = $"{flowId}-REV",
                    InitiatedBy = initiatedBy
                });

                if (reversalResult.Success)
                    _logger.LogWarning("[FNB-FLOW:{FlowId}] Leg 1 reversal succeeded. ReversalId={RevId}", flowId, reversalResult.TransferId);
                else
                    _logger.LogError("[FNB-FLOW:{FlowId}] Leg 1 reversal FAILED. Manual intervention required. Error={Error}", flowId, reversalResult.Error);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "[FNB-FLOW:{FlowId}] Exception during Leg 1 reversal. Manual intervention required.", flowId);
            }
        }

        private static string MaskAccount(string accountNumber) =>
            accountNumber.Length <= 4
                ? "****"
                : new string('*', accountNumber.Length - 4) + accountNumber[^4..];
    }
}
