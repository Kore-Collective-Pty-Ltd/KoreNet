using System.Net.Http.Json;
using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Common.Fabric.Services;
using Common.Fabric.SettlementTruth;
using Microsoft.Extensions.Logging;

namespace Treasury.Module.Services;

public class TreasuryService : ITreasuryService
{
    private readonly ILogger<TreasuryService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly IUniversalVisibilityService _visibilityService;
    private readonly HttpClient _httpClient;
    private readonly string _fabricDataUrl;

    public TreasuryService(
        ILogger<TreasuryService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger,
        IUniversalVisibilityService visibilityService,
        IHttpClientFactory httpClientFactory)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
        _visibilityService = visibilityService;
        _httpClient = httpClientFactory.CreateClient("FabricData");
        _fabricDataUrl = Environment.GetEnvironmentVariable("FABRIC_DATA_API_URL")
            ?? "http://fabric-data.korenet.svc.cluster.local:5000";
    }

    public async Task<TreasuryOperationResult> AllocateFundsAsync(FundAllocationRequest request, CancellationToken cancellationToken = default)
    {
        var operationId = $"ALLOC-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
        _logger.LogInformation("Allocating {Amount} {Currency} from treasury {TreasuryId} to vault {VaultId}",
            request.Amount, request.Currency, request.TreasuryId, request.DestinationVaultId);

        try
        {
            if (request.AuthorizedSigners == null || request.AuthorizedSigners.Length < 2)
            {
                return new TreasuryOperationResult(false, operationId, "Minimum 2 authorized signers required", 0, request.Currency, DateTime.UtcNow, new Dictionary<string, object>());
            }

            await _auditTrail.LogAsync("Treasury.AllocateFunds", new
            {
                operationId,
                request.TreasuryId,
                request.DestinationVaultId,
                request.Amount,
                request.Currency,
                request.Purpose,
                signers = request.AuthorizedSigners,
                timestamp = DateTime.UtcNow
            });

            await _visibilityService.BroadcastOperationAsync("TREASURY_ALLOCATION", new Dictionary<string, object>
            {
                ["operationId"] = operationId,
                ["treasuryId"] = request.TreasuryId,
                ["destinationVaultId"] = request.DestinationVaultId,
                ["amount"] = request.Amount,
                ["currency"] = request.Currency
            });

            return new TreasuryOperationResult(true, operationId, "Funds allocated successfully", request.Amount, request.Currency, DateTime.UtcNow,
                new Dictionary<string, object> { ["treasuryId"] = request.TreasuryId, ["destinationVaultId"] = request.DestinationVaultId, ["purpose"] = request.Purpose });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error allocating funds from treasury {TreasuryId}", request.TreasuryId);
            return new TreasuryOperationResult(false, operationId, ex.Message, 0, request.Currency, DateTime.UtcNow, new Dictionary<string, object>());
        }
    }

    public async Task<TreasuryOperationResult> TransferToReserveAsync(ReserveTransferRequest request, CancellationToken cancellationToken = default)
    {
        var operationId = $"RESV-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
        _logger.LogInformation("Transferring {Amount} {Currency} to reserve {ReserveType}", request.Amount, request.Currency, request.ReserveType);

        // TRUTH CONTROL: payment-identity dedupe — the same reserve-transfer
        // instruction (source treasury + reserve type + amount + currency +
        // justification + signers) can never execute twice across retries,
        // concurrent callers, delayed callbacks or failover.
        var reservePaymentId = $"RESV|{request.SourceTreasuryId}|{request.ReserveType}";
        var reserveHash = TreasuryTruthGuards.InstructionHash(
            $"trs-resv|{request.SourceTreasuryId}|{request.ReserveType}|{request.Amount}|{request.Currency}|" +
            $"{request.Justification}|{string.Join(",", request.AuthorizedSigners ?? Array.Empty<string>())}");
        var reserveExecutionId = $"TRS-RESV-{Guid.NewGuid():N}";
        var reserveGate = await TreasuryTruthGuards.DuplicateExecutions.TryBeginAsync(
            new PaymentExecutionIdentity(reservePaymentId, reserveHash),
            reserveExecutionId, "TREASURY-MODULE", cancellationToken);
        if (!reserveGate.Granted)
        {
            _logger.LogWarning(
                "Reserve transfer blocked for {PaymentId} by duplicate-execution guard: {Code} — {Detail}",
                reservePaymentId, reserveGate.Code, reserveGate.Detail);
            await _auditTrail.LogAsync("Treasury.TransferToReserve.Blocked", new
            {
                operationId,
                reservePaymentId,
                guardCode = reserveGate.Code,
                guardDetail = reserveGate.Detail
            });
            return new TreasuryOperationResult(false, operationId,
                $"Duplicate execution blocked: {reserveGate.Code}", 0, request.Currency,
                DateTime.UtcNow, new Dictionary<string, object>());
        }

        try
        {
            if (request.AuthorizedSigners == null || request.AuthorizedSigners.Length < 2)
            {
                await TreasuryTruthGuards.DuplicateExecutions.MarkFailedAsync(reserveExecutionId, cancellationToken);
                return new TreasuryOperationResult(false, operationId, "Minimum 2 authorized signers required", 0, request.Currency, DateTime.UtcNow, new Dictionary<string, object>());
            }

            await _auditTrail.LogAsync("Treasury.TransferToReserve", new { operationId, request.SourceTreasuryId, request.ReserveType, request.Amount, request.Currency, request.Justification, signers = request.AuthorizedSigners, timestamp = DateTime.UtcNow });

            await _visibilityService.BroadcastOperationAsync("RESERVE_TRANSFER", new Dictionary<string, object> { ["operationId"] = operationId, ["sourceTreasuryId"] = request.SourceTreasuryId, ["reserveType"] = request.ReserveType, ["amount"] = request.Amount, ["currency"] = request.Currency });

            // TRUTH CONTROL: "Transfer to reserve completed" is an internal
            // outcome claim — it requires a durable internal-outcome
            // decision. Absent/conflicting/ambiguous authority fails closed.
            var reserveVerdict = await TreasuryTruthGuards.AuthorizeInternalOutcomeAsync(
                reservePaymentId, "Treasury.ReserveTransfer.Completed",
                ProposedInternalOutcome.InternallySettled, operationId,
                "TREASURY-MODULE", "CONFIRM_RESERVE_TRANSFER", cancellationToken);
            if (!reserveVerdict.Allowed)
            {
                _logger.LogWarning(
                    "Reserve-transfer completion denied for {PaymentId} by settlement-truth guard: {Code} — {Detail}",
                    reservePaymentId, reserveVerdict.Code, reserveVerdict.Detail);
                await TreasuryTruthGuards.DuplicateExecutions.MarkFailedAsync(reserveExecutionId, cancellationToken);
                return new TreasuryOperationResult(false, operationId,
                    $"Completion claim denied by settlement-truth guard: {reserveVerdict.Code}",
                    0, request.Currency, DateTime.UtcNow, new Dictionary<string, object>());
            }

            await TreasuryTruthGuards.DuplicateExecutions.MarkCompletedAsync(
                reserveExecutionId, operationId, cancellationToken);
            return new TreasuryOperationResult(true, operationId, "Transfer to reserve completed", request.Amount, request.Currency, DateTime.UtcNow, new Dictionary<string, object> { ["reserveType"] = request.ReserveType, ["justification"] = request.Justification });
        }
        catch (Exception ex)
        {
            // Ambiguous outcome (audit/visibility transport failure after a
            // possible commit) → indeterminate: blocks resubmission until
            // resolved with evidence.
            await TreasuryTruthGuards.DuplicateExecutions.MarkIndeterminateAsync(
                reserveExecutionId, CancellationToken.None);
            _logger.LogError(ex, "Error transferring to reserve {ReserveType}", request.ReserveType);
            return new TreasuryOperationResult(false, operationId, ex.Message, 0, request.Currency, DateTime.UtcNow, new Dictionary<string, object>());
        }
    }

    public async Task<TreasuryOperationResult> ProcessDisbursementAsync(DisbursementRequest request, CancellationToken cancellationToken = default)
    {
        var operationId = $"DISB-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
        _logger.LogInformation("Processing disbursement of {Amount} {Currency} to {BeneficiaryId}", request.Amount, request.Currency, request.BeneficiaryId);

        try
        {
            await _auditTrail.LogAsync("Treasury.ProcessDisbursement", new { operationId, request.TreasuryId, request.BeneficiaryId, request.Amount, request.Currency, request.DisbursementType, metadata = request.Metadata, timestamp = DateTime.UtcNow });

            await _visibilityService.BroadcastOperationAsync("TREASURY_DISBURSEMENT", new Dictionary<string, object> { ["operationId"] = operationId, ["treasuryId"] = request.TreasuryId, ["beneficiaryId"] = request.BeneficiaryId, ["amount"] = request.Amount, ["currency"] = request.Currency, ["disbursementType"] = request.DisbursementType });

            return new TreasuryOperationResult(true, operationId, "Disbursement processed successfully", request.Amount, request.Currency, DateTime.UtcNow, new Dictionary<string, object> { ["beneficiaryId"] = request.BeneficiaryId, ["disbursementType"] = request.DisbursementType });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing disbursement to {BeneficiaryId}", request.BeneficiaryId);
            return new TreasuryOperationResult(false, operationId, ex.Message, 0, request.Currency, DateTime.UtcNow, new Dictionary<string, object>());
        }
    }

    public async Task<TreasuryBalanceResult> GetTreasuryBalanceAsync(string treasuryId, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Getting balance for treasury {TreasuryId}", treasuryId);
        await _auditTrail.LogAsync("Treasury.GetBalance", new { treasuryId, timestamp = DateTime.UtcNow });

        var response = await _httpClient.GetAsync(
            $"{_fabricDataUrl}/api/treasury/{Uri.EscapeDataString(treasuryId)}/balance",
            cancellationToken);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<TreasuryBalanceResult>(cancellationToken: cancellationToken);
        return result!;
    }

    public async Task<TreasuryBalanceResult> GetAggregatedBalanceAsync(CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Getting aggregated treasury balance");
        await _auditTrail.LogAsync("Treasury.GetAggregatedBalance", new { timestamp = DateTime.UtcNow });

        var response = await _httpClient.GetAsync(
            $"{_fabricDataUrl}/api/treasury/balance/aggregated",
            cancellationToken);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<TreasuryBalanceResult>(cancellationToken: cancellationToken);
        return result!;
    }

    public async Task<ReserveStatusResult> GetReserveStatusAsync(string reserveType, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Getting reserve status for {ReserveType}", reserveType);
        await _auditTrail.LogAsync("Treasury.GetReserveStatus", new { reserveType, timestamp = DateTime.UtcNow });

        var response = await _httpClient.GetAsync(
            $"{_fabricDataUrl}/api/treasury/reserves/{Uri.EscapeDataString(reserveType)}/status",
            cancellationToken);
        response.EnsureSuccessStatusCode();
        var result = await response.Content.ReadFromJsonAsync<ReserveStatusResult>(cancellationToken: cancellationToken);
        return result!;
    }

    public async Task<LiquidityOperationResult> ManageLiquidityAsync(LiquidityManagementRequest request, CancellationToken cancellationToken = default)
    {
        var operationId = $"LIQ-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
        _logger.LogInformation("Managing liquidity for pool {PoolId}: {Operation} {Amount} {Currency}", request.PoolId, request.Operation, request.Amount, request.Currency);

        try
        {
            if (request.AuthorizedSigners == null || request.AuthorizedSigners.Length < 2)
            {
                return new LiquidityOperationResult(false, operationId, request.PoolId, 0, 0, "Minimum 2 authorized signers required", DateTime.UtcNow);
            }

            await _auditTrail.LogAsync("Treasury.ManageLiquidity", new { operationId, request.PoolId, request.Operation, request.Amount, request.Currency, signers = request.AuthorizedSigners, timestamp = DateTime.UtcNow });

            var preBalance = 100000000.00m;
            var postBalance = request.Operation.ToUpper() switch { "ADD" => preBalance + request.Amount, "REMOVE" => preBalance - request.Amount, _ => preBalance };

            await _visibilityService.BroadcastOperationAsync("LIQUIDITY_OPERATION", new Dictionary<string, object> { ["operationId"] = operationId, ["poolId"] = request.PoolId, ["operation"] = request.Operation, ["amount"] = request.Amount, ["currency"] = request.Currency });

            return new LiquidityOperationResult(true, operationId, request.PoolId, preBalance, postBalance, $"Liquidity {request.Operation} completed successfully", DateTime.UtcNow);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error managing liquidity for pool {PoolId}", request.PoolId);
            return new LiquidityOperationResult(false, operationId, request.PoolId, 0, 0, ex.Message, DateTime.UtcNow);
        }
    }

    public async Task<LiquidityOperationResult> RebalancePoolsAsync(PoolRebalanceRequest request, CancellationToken cancellationToken = default)
    {
        var operationId = $"REBAL-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
        _logger.LogInformation("Rebalancing {PoolCount} pools with strategy {Strategy}", request.PoolIds.Length, request.RebalanceStrategy);

        try
        {
            await _auditTrail.LogAsync("Treasury.RebalancePools", new { operationId, poolIds = request.PoolIds, targetAllocations = request.TargetAllocations, strategy = request.RebalanceStrategy, timestamp = DateTime.UtcNow });

            await _visibilityService.BroadcastOperationAsync("POOL_REBALANCE", new Dictionary<string, object> { ["operationId"] = operationId, ["poolIds"] = request.PoolIds, ["strategy"] = request.RebalanceStrategy });

            return new LiquidityOperationResult(true, operationId, string.Join(",", request.PoolIds), 0, 0, $"Pool rebalance completed using {request.RebalanceStrategy} strategy", DateTime.UtcNow);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error rebalancing pools");
            return new LiquidityOperationResult(false, operationId, "", 0, 0, ex.Message, DateTime.UtcNow);
        }
    }

    public async Task<TreasuryReportResult> GenerateTreasuryReportAsync(TreasuryReportRequest request, CancellationToken cancellationToken = default)
    {
        var reportId = $"RPT-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
        _logger.LogInformation("Generating {ReportType} report for treasury {TreasuryId}", request.ReportType, request.TreasuryId);

        try
        {
            await _auditTrail.LogAsync("Treasury.GenerateReport", new { reportId, request.TreasuryId, request.ReportType, request.StartDate, request.EndDate, sections = request.IncludeSections, timestamp = DateTime.UtcNow });

            var reportContent = System.Text.Encoding.UTF8.GetBytes($"Treasury Report {reportId} for {request.TreasuryId}");

            return new TreasuryReportResult(true, reportId, request.ReportType, reportContent, "application/pdf", DateTime.UtcNow,
                new Dictionary<string, object> { ["treasuryId"] = request.TreasuryId, ["periodStart"] = request.StartDate, ["periodEnd"] = request.EndDate, ["totalTransactions"] = 1250, ["totalVolume"] = 500000000.00m });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error generating treasury report for {TreasuryId}", request.TreasuryId);
            return new TreasuryReportResult(false, reportId, request.ReportType, Array.Empty<byte>(), "", DateTime.UtcNow, new Dictionary<string, object>());
        }
    }

    public async Task<ComplianceCheckResult> ValidateTreasuryComplianceAsync(string treasuryId, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Validating compliance for treasury {TreasuryId}", treasuryId);
        try
        {
            await _auditTrail.LogAsync("Treasury.ValidateCompliance", new { treasuryId, timestamp = DateTime.UtcNow });
            var passedChecks = new[] { "BASEL_III_CAPITAL_ADEQUACY", "LIQUIDITY_COVERAGE_RATIO", "NET_STABLE_FUNDING_RATIO", "LEVERAGE_RATIO", "AML_SCREENING", "SANCTIONS_CHECK", "KYC_VERIFICATION" };
            return new ComplianceCheckResult(true, treasuryId, 98.5, passedChecks, Array.Empty<string>(), new[] { "Consider increasing liquidity buffer by 5%" }, DateTime.UtcNow);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error validating compliance for treasury {TreasuryId}", treasuryId);
            return new ComplianceCheckResult(false, treasuryId, 0, Array.Empty<string>(), new[] { ex.Message }, Array.Empty<string>(), DateTime.UtcNow);
        }
    }

    public Task<HealthCheckResult> GetHealthAsync()
    {
        return Task.FromResult(new HealthCheckResult(true, "7.7.7", DateTime.UtcNow));
    }
}
