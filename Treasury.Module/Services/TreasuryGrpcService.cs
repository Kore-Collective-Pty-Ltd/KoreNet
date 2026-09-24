using Grpc.Core;
using Microsoft.Extensions.Logging;

namespace Treasury.Module.Services;

public class TreasuryGrpcService : Treasury.Module.TreasuryService.TreasuryServiceBase
{
    private readonly ITreasuryService _service;
    private readonly ILogger<TreasuryGrpcService>? _logger;

    public TreasuryGrpcService(ITreasuryService service)
    {
        _service = service;
    }

    public override async Task<TreasuryOperationResponse> AllocateFunds(AllocateFundsRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.AllocateFundsAsync(new FundAllocationRequest(
                request.TreasuryId, request.DestinationVaultId, (decimal)request.Amount, request.Currency, request.Purpose, request.AuthorizedSigners.ToArray()));
            return new TreasuryOperationResponse
            {
                Success = result.Success,
                OperationId = result.OperationId,
                Message = result.Message,
                ProcessedAmount = (double)result.ProcessedAmount,
                Currency = result.Currency,
                ProcessedAt = result.ProcessedAt.ToString("O")
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            // _logger_removed(ex, "AllocateFunds failed");
            throw new RpcException(new Status(StatusCode.Internal, $"AllocateFunds failed: {ex.Message}"));
        }
    }

    public override async Task<TreasuryOperationResponse> TransferToReserve(TransferToReserveRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.TransferToReserveAsync(new ReserveTransferRequest(
                request.SourceTreasuryId, request.ReserveType, (decimal)request.Amount, request.Currency, request.Justification, request.AuthorizedSigners.ToArray()));
            return new TreasuryOperationResponse
            {
                Success = result.Success,
                OperationId = result.OperationId,
                Message = result.Message,
                ProcessedAmount = (double)result.ProcessedAmount,
                Currency = result.Currency,
                ProcessedAt = result.ProcessedAt.ToString("O")
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            // _logger_removed(ex, "TransferToReserve failed");
            throw new RpcException(new Status(StatusCode.Internal, $"TransferToReserve failed: {ex.Message}"));
        }
    }

    public override async Task<TreasuryOperationResponse> ProcessDisbursement(ProcessDisbursementRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.ProcessDisbursementAsync(new DisbursementRequest(
                request.TreasuryId, request.BeneficiaryId, (decimal)request.Amount, request.Currency, request.DisbursementType, request.Metadata.ToDictionary(k => k.Key, v => v.Value)));
            return new TreasuryOperationResponse
            {
                Success = result.Success,
                OperationId = result.OperationId,
                Message = result.Message,
                ProcessedAmount = (double)result.ProcessedAmount,
                Currency = result.Currency,
                ProcessedAt = result.ProcessedAt.ToString("O")
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            // _logger_removed(ex, "ProcessDisbursement failed");
            throw new RpcException(new Status(StatusCode.Internal, $"ProcessDisbursement failed: {ex.Message}"));
        }
    }

    public override async Task<TreasuryBalanceResponse> GetTreasuryBalance(GetTreasuryBalanceRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.GetTreasuryBalanceAsync(request.TreasuryId);
            var response = new TreasuryBalanceResponse
            {
                Success = result.Success,
                TreasuryId = result.TreasuryId,
                TotalBalance = (double)result.TotalBalance,
                AvailableBalance = (double)result.AvailableBalance,
                ReservedBalance = (double)result.ReservedBalance,
                Currency = result.Currency,
                AsOf = result.AsOf.ToString("O")
            };
            foreach (var kvp in result.BalancesByType) response.BalancesByType[kvp.Key] = (double)kvp.Value;
            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            // _logger_removed(ex, "GetTreasuryBalance failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetTreasuryBalance failed: {ex.Message}"));
        }
    }

    public override async Task<TreasuryBalanceResponse> GetAggregatedBalance(GetAggregatedBalanceRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.GetAggregatedBalanceAsync();
            var response = new TreasuryBalanceResponse
            {
                Success = result.Success,
                TreasuryId = result.TreasuryId,
                TotalBalance = (double)result.TotalBalance,
                AvailableBalance = (double)result.AvailableBalance,
                ReservedBalance = (double)result.ReservedBalance,
                Currency = result.Currency,
                AsOf = result.AsOf.ToString("O")
            };
            foreach (var kvp in result.BalancesByType) response.BalancesByType[kvp.Key] = (double)kvp.Value;
            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            // _logger_removed(ex, "GetAggregatedBalance failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetAggregatedBalance failed: {ex.Message}"));
        }
    }

    public override async Task<ReserveStatusResponse> GetReserveStatus(GetReserveStatusRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.GetReserveStatusAsync(request.ReserveType);
            return new ReserveStatusResponse
            {
                Success = result.Success,
                ReserveType = result.ReserveType,
                CurrentBalance = (double)result.CurrentBalance,
                MinimumRequired = (double)result.MinimumRequired,
                MaximumAllowed = (double)result.MaximumAllowed,
                UtilizationPercentage = result.UtilizationPercentage,
                Status = result.Status,
                LastUpdated = result.LastUpdated.ToString("O")
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            // _logger_removed(ex, "GetReserveStatus failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetReserveStatus failed: {ex.Message}"));
        }
    }

    public override async Task<LiquidityOperationResponse> ManageLiquidity(ManageLiquidityRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.ManageLiquidityAsync(new LiquidityManagementRequest(
                request.PoolId, request.Operation, (decimal)request.Amount, request.Currency, request.AuthorizedSigners.ToArray()));
            return new LiquidityOperationResponse
            {
                Success = result.Success,
                OperationId = result.OperationId,
                PoolId = result.PoolId,
                PreOperationBalance = (double)result.PreOperationBalance,
                PostOperationBalance = (double)result.PostOperationBalance,
                Message = result.Message,
                ProcessedAt = result.ProcessedAt.ToString("O")
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            // _logger_removed(ex, "ManageLiquidity failed");
            throw new RpcException(new Status(StatusCode.Internal, $"ManageLiquidity failed: {ex.Message}"));
        }
    }

    public override async Task<LiquidityOperationResponse> RebalancePools(RebalancePoolsRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.RebalancePoolsAsync(new PoolRebalanceRequest(
                request.PoolIds.ToArray(), request.TargetAllocations.ToDictionary(k => k.Key, v => (decimal)v.Value), request.RebalanceStrategy));
            return new LiquidityOperationResponse
            {
                Success = result.Success,
                OperationId = result.OperationId,
                PoolId = result.PoolId,
                PreOperationBalance = (double)result.PreOperationBalance,
                PostOperationBalance = (double)result.PostOperationBalance,
                Message = result.Message,
                ProcessedAt = result.ProcessedAt.ToString("O")
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            // _logger_removed(ex, "RebalancePools failed");
            throw new RpcException(new Status(StatusCode.Internal, $"RebalancePools failed: {ex.Message}"));
        }
    }

    public override async Task<TreasuryReportResponse> GenerateTreasuryReport(GenerateTreasuryReportRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.GenerateTreasuryReportAsync(new TreasuryReportRequest(
                request.TreasuryId, DateTime.Parse(request.StartDate), DateTime.Parse(request.EndDate), request.ReportType, request.IncludeSections.ToArray()));
            var response = new TreasuryReportResponse
            {
                Success = result.Success,
                ReportId = result.ReportId,
                ReportType = result.ReportType,
                ReportData = Google.Protobuf.ByteString.CopyFrom(result.ReportData),
                ContentType = result.ContentType,
                GeneratedAt = result.GeneratedAt.ToString("O")
            };
            foreach (var kvp in result.Summary) response.Summary[kvp.Key] = kvp.Value?.ToString() ?? "";
            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            // _logger_removed(ex, "GenerateTreasuryReport failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GenerateTreasuryReport failed: {ex.Message}"));
        }
    }

    public override async Task<ComplianceCheckResponse> ValidateTreasuryCompliance(ValidateTreasuryComplianceRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.ValidateTreasuryComplianceAsync(request.TreasuryId);
            var response = new ComplianceCheckResponse
            {
                IsCompliant = result.IsCompliant,
                TreasuryId = result.TreasuryId,
                ComplianceScore = result.ComplianceScore,
                CheckedAt = result.CheckedAt.ToString("O")
            };
            response.PassedChecks.AddRange(result.PassedChecks);
            response.FailedChecks.AddRange(result.FailedChecks);
            response.Recommendations.AddRange(result.Recommendations);
            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            // _logger_removed(ex, "ValidateTreasuryCompliance failed");
            throw new RpcException(new Status(StatusCode.Internal, $"ValidateTreasuryCompliance failed: {ex.Message}"));
        }
    }

    public override async Task<HealthResponse> GetHealth(HealthRequest request, ServerCallContext context)
    {
        try
        {

            var health = await _service.GetHealthAsync();
            return new HealthResponse
            {
                IsHealthy = health.IsHealthy,
                Version = health.Version,
                Timestamp = health.Timestamp.ToString("O")
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            // _logger_removed(ex, "GetHealth failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetHealth failed: {ex.Message}"));
        }
    }
}
