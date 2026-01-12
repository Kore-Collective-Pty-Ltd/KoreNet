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
            // In production, this would use the generated gRPC client
            // For now, we simulate the response
            
            await Task.Delay(100); // Simulate network call

            return new EvaluateResponse
            {
                Success = true,
                DecisionId = Guid.NewGuid().ToString(),
                Classification = "UNSPECIFIED",
                Outcome = "CLEARED",
                FundStatus = request.InternalLedgerRecognition ? "RECEIVED" : "NOT_RECEIVED",
                TriggeredRules = new List<string>(),
                RequiredActions = new List<string>(),
                EvidenceHash = ComputeHash(request.EventId)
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
            // In production, this would use the generated gRPC client
            
            await Task.Delay(50); // Simulate network call

            return new DecisionResponse
            {
                DecisionId = decisionId,
                EventId = Guid.NewGuid().ToString(),
                Classification = "UNSPECIFIED",
                Outcome = "CLEARED",
                FundStatus = "RECEIVED",
                TriggeredRules = new List<string>(),
                EvidenceIds = new List<string>(),
                CreatedAt = DateTime.UtcNow.AddMinutes(-5),
                UpdatedAt = DateTime.UtcNow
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
            // In production, this would use the generated gRPC client
            
            await Task.Delay(100); // Simulate network call

            return new EvidencePackageResponse
            {
                PackageId = Guid.NewGuid().ToString(),
                PackageHash = ComputeHash(decisionId),
                MerkleRoot = ComputeHash($"{decisionId}-merkle"),
                EvidenceCount = 1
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
            // In production, this would use the generated gRPC client
            
            await Task.Delay(200); // Simulate network call

            return new ClearanceResponse
            {
                Success = true,
                ClearanceId = Guid.NewGuid().ToString(),
                Outcome = "CLEARED",
                ActionResults = request.Actions.Select(a => new ActionResultDto
                {
                    Action = a,
                    Success = true,
                    AdapterAck = $"ACK-{Guid.NewGuid().ToString("N").Substring(0, 8)}"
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
            // In production, this would use the generated gRPC client
            
            await Task.Delay(50); // Simulate network call

            return new MerkleRootResponse
            {
                MerkleRoot = ComputeHash($"{periodStart:yyyyMMddHH}-{periodEnd:yyyyMMddHH}"),
                EvidenceCount = 10,
                PeriodStart = periodStart,
                PeriodEnd = periodEnd
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error calling Sentinel gRPC GetMerkleRoot");
            return null;
        }
    }

    private static string ComputeHash(string input)
    {
        using var sha256 = System.Security.Cryptography.SHA256.Create();
        var bytes = System.Text.Encoding.UTF8.GetBytes(input + DateTime.UtcNow.Ticks);
        var hash = sha256.ComputeHash(bytes);
        return Convert.ToHexString(hash).ToLowerInvariant();
    }
}
