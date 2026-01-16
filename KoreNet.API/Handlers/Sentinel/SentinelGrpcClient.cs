using System;
using System.Threading.Tasks;
using Grpc.Net.Client;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Handlers.Sentinel;

/// <summary>
/// Interface for Sentinel gRPC client
/// </summary>
public interface ISentinelGrpcClient
{
    Task<EvaluateResponse> EvaluateAsync(FundEventRequest request, string correlationId);
    Task<DecisionResponse?> GetDecisionAsync(string decisionId);
    Task<EvidencePackageResponse> PackageEvidenceAsync(string decisionId, bool includePdfLayout, bool includeZip);
    Task<ClearanceResponse> DispatchClearanceAsync(DispatchClearanceRequest request);
    Task<MerkleRootResponse?> GetMerkleRootAsync(DateTime periodStart, DateTime periodEnd);
}

/// <summary>
/// gRPC client for communicating with internal Sentinel.Service
/// </summary>
public class SentinelGrpcClient : ISentinelGrpcClient
{
    private readonly ILogger<SentinelGrpcClient> _logger;
    private readonly IConfiguration _configuration;
    private readonly string _sentinelServiceEndpoint;

    public SentinelGrpcClient(ILogger<SentinelGrpcClient> logger, IConfiguration configuration)
    {
        _logger = logger;
        _configuration = configuration;
        _sentinelServiceEndpoint = configuration["Sentinel:GrpcEndpoint"] 
            ?? "http://sentinel-service.sentinel.svc.cluster.local:8443";
    }

    public async Task<EvaluateResponse> EvaluateAsync(FundEventRequest request, string correlationId)
    {
        _logger.LogInformation("Calling Sentinel gRPC Evaluate for event {EventId}", request.EventId);

        try
        {
            using var channel = GrpcChannel.ForAddress(_sentinelServiceEndpoint);
            var client = new Sentinel.SentinelService.SentinelServiceClient(channel);
            
            var grpcRequest = new Sentinel.EvaluateRequest
            {
                EventId = request.EventId,
                BankName = request.BankName ?? string.Empty,
                Amount = request.Amount,
                Currency = request.Currency ?? string.Empty,
                InternalLedgerRecognition = request.InternalLedgerRecognition,
                ExternalBankAck = request.ExternalBankAck,
                CorrelationId = correlationId
            };

            var grpcResponse = await client.EvaluateAsync(grpcRequest);

            return new EvaluateResponse
            {
                Success = grpcResponse.Success,
                DecisionId = grpcResponse.DecisionId,
                Classification = grpcResponse.Classification,
                Outcome = grpcResponse.Outcome,
                FundStatus = grpcResponse.FundStatus,
                TriggeredRules = grpcResponse.TriggeredRules.ToList(),
                RequiredActions = grpcResponse.RequiredActions.ToList(),
                EvidenceHash = grpcResponse.EvidenceHash,
                ErrorMessage = grpcResponse.ErrorMessage
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error calling Sentinel gRPC Evaluate");
            return new EvaluateResponse
            {
                Success = false,
                ErrorMessage = ex.Message
            };
        }
    }

    public async Task<DecisionResponse?> GetDecisionAsync(string decisionId)
    {
        _logger.LogInformation("Calling Sentinel gRPC GetDecision for {DecisionId}", decisionId);

        try
        {
            using var channel = GrpcChannel.ForAddress(_sentinelServiceEndpoint);
            var client = new Sentinel.SentinelService.SentinelServiceClient(channel);
            
            var grpcRequest = new Sentinel.GetDecisionRequest { DecisionId = decisionId };
            var grpcResponse = await client.GetDecisionAsync(grpcRequest);

            return new DecisionResponse
            {
                DecisionId = grpcResponse.DecisionId,
                EventId = grpcResponse.EventId,
                Classification = grpcResponse.Classification,
                Outcome = grpcResponse.Outcome,
                FundStatus = grpcResponse.FundStatus,
                TriggeredRules = grpcResponse.TriggeredRules.ToList(),
                EvidenceIds = grpcResponse.EvidenceIds.ToList(),
                CreatedAt = grpcResponse.CreatedAt.ToDateTime(),
                UpdatedAt = grpcResponse.UpdatedAt.ToDateTime()
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error calling Sentinel gRPC GetDecision");
            return null;
        }
    }

    public async Task<EvidencePackageResponse> PackageEvidenceAsync(string decisionId, bool includePdfLayout, bool includeZip)
    {
        _logger.LogInformation("Calling Sentinel gRPC PackageEvidence for {DecisionId}", decisionId);

        try
        {
            using var channel = GrpcChannel.ForAddress(_sentinelServiceEndpoint);
            var client = new Sentinel.SentinelService.SentinelServiceClient(channel);
            
            var grpcRequest = new Sentinel.PackageEvidenceRequest
            {
                DecisionId = decisionId,
                IncludePdfLayout = includePdfLayout,
                IncludeZip = includeZip
            };
            var grpcResponse = await client.PackageEvidenceAsync(grpcRequest);

            return new EvidencePackageResponse
            {
                PackageId = grpcResponse.PackageId,
                PackageHash = grpcResponse.PackageHash,
                MerkleRoot = grpcResponse.MerkleRoot,
                EvidenceCount = grpcResponse.EvidenceCount
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error calling Sentinel gRPC PackageEvidence");
            throw;
        }
    }

    public async Task<ClearanceResponse> DispatchClearanceAsync(DispatchClearanceRequest request)
    {
        _logger.LogInformation("Calling Sentinel gRPC DispatchClearance for {DecisionId}", request.DecisionId);

        try
        {
            using var channel = GrpcChannel.ForAddress(_sentinelServiceEndpoint);
            var client = new Sentinel.SentinelService.SentinelServiceClient(channel);
            
            var grpcRequest = new Sentinel.DispatchClearanceRequest
            {
                DecisionId = request.DecisionId,
                BankName = request.BankName ?? string.Empty
            };
            grpcRequest.Actions.AddRange(request.Actions);
            
            var grpcResponse = await client.DispatchClearanceAsync(grpcRequest);

            return new ClearanceResponse
            {
                Success = grpcResponse.Success,
                ClearanceId = grpcResponse.ClearanceId,
                Outcome = grpcResponse.Outcome,
                ErrorMessage = grpcResponse.ErrorMessage,
                ActionResults = grpcResponse.ActionResults.Select(a => new ActionResultDto
                {
                    Action = a.Action,
                    Success = a.Success,
                    AdapterAck = a.AdapterAck,
                    ErrorMessage = a.ErrorMessage
                }).ToList()
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error calling Sentinel gRPC DispatchClearance");
            return new ClearanceResponse
            {
                Success = false,
                ErrorMessage = ex.Message
            };
        }
    }

    public async Task<MerkleRootResponse?> GetMerkleRootAsync(DateTime periodStart, DateTime periodEnd)
    {
        _logger.LogInformation("Calling Sentinel gRPC GetMerkleRoot for period {PeriodStart} to {PeriodEnd}", periodStart, periodEnd);

        try
        {
            using var channel = GrpcChannel.ForAddress(_sentinelServiceEndpoint);
            var client = new Sentinel.SentinelService.SentinelServiceClient(channel);
            
            var grpcRequest = new Sentinel.GetMerkleRootRequest
            {
                PeriodStart = Google.Protobuf.WellKnownTypes.Timestamp.FromDateTime(periodStart.ToUniversalTime()),
                PeriodEnd = Google.Protobuf.WellKnownTypes.Timestamp.FromDateTime(periodEnd.ToUniversalTime())
            };
            var grpcResponse = await client.GetMerkleRootAsync(grpcRequest);

            return new MerkleRootResponse
            {
                MerkleRoot = grpcResponse.MerkleRoot,
                EvidenceCount = grpcResponse.EvidenceCount,
                PeriodStart = grpcResponse.PeriodStart.ToDateTime(),
                PeriodEnd = grpcResponse.PeriodEnd.ToDateTime()
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error calling Sentinel gRPC GetMerkleRoot");
            return null;
        }
    }
}
