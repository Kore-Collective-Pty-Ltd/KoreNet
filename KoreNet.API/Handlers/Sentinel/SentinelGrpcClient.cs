using System;
using System.Threading.Tasks;
using Grpc.Net.Client;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Sentinel.Module.Grpc;
using System.Security.Cryptography;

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
    
    // Direct proto method access
    Task<IngestObservationResponse> IngestObservationAsync(IngestObservationRequest request);
    Task<EvaluateExpectationsResponse> EvaluateExpectationsAsync(EvaluateExpectationsRequest request);
    Task<GenerateIncidentPackResponse> GenerateIncidentPackAsync(GenerateIncidentPackRequest request);
    Task<GetTransactionStatusResponse> GetTransactionStatusAsync(GetTransactionStatusRequest request);
    Task<GetTransactionTimelineResponse> GetTransactionTimelineAsync(GetTransactionTimelineRequest request);
}

/// <summary>
/// gRPC client for communicating with internal Sentinel.Service
/// Uses generated Sentinel.Module.Grpc types from sentinel.proto
/// </summary>
public class SentinelGrpcClient : ISentinelGrpcClient, IDisposable
{
    private readonly ILogger<SentinelGrpcClient> _logger;
    private readonly IConfiguration _configuration;
    private readonly string _sentinelServiceEndpoint;
    private readonly GrpcChannel _channel;
    private readonly SentinelService.SentinelServiceClient _client;
    private bool _disposed;

    public SentinelGrpcClient(ILogger<SentinelGrpcClient> logger, IConfiguration configuration)
    {
        _logger = logger;
        _configuration = configuration;
        // PRODUCTION ENFORCEMENT: Sentinel gRPC endpoint must be explicitly configured
        _sentinelServiceEndpoint = configuration["Sentinel:GrpcEndpoint"] 
            ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: Sentinel:GrpcEndpoint must be configured."); // Production: operation guard
        
        // Create gRPC channel with HTTP/2 configuration
        var httpHandler = new SocketsHttpHandler
        {
            EnableMultipleHttp2Connections = true,
            KeepAlivePingDelay = TimeSpan.FromSeconds(60),
            KeepAlivePingTimeout = TimeSpan.FromSeconds(30)
        };
        
        _channel = GrpcChannel.ForAddress(_sentinelServiceEndpoint, new GrpcChannelOptions
        {
            HttpHandler = httpHandler,
            MaxReceiveMessageSize = 16 * 1024 * 1024, // 16MB
            MaxSendMessageSize = 16 * 1024 * 1024     // 16MB
        });
        
        _client = new SentinelService.SentinelServiceClient(_channel);
        
        _logger.LogInformation("SentinelGrpcClient initialized with endpoint: {Endpoint}", _sentinelServiceEndpoint);
    }

    #region Direct Proto Method Implementations

    /// <summary>
    /// Ingest external observation (evidence) for a transaction
    /// </summary>
    public async Task<IngestObservationResponse> IngestObservationAsync(IngestObservationRequest request)
    {
        try
        {
            _logger.LogInformation("IngestObservation: TransactionId={TransactionId}, EvidenceType={EvidenceType}", 
                request.TransactionId, request.EvidenceType);
            
            var response = await _client.IngestObservationAsync(request);
            
            _logger.LogInformation("IngestObservation completed: Success={Success}, ObservationId={ObservationId}, TransitionOccurred={TransitionOccurred}", 
                response.Success, response.ObservationId, response.TransitionOccurred);
            
            return response;
        }
        catch (Grpc.Core.RpcException ex)
        {
            _logger.LogError(ex, "gRPC error in IngestObservation: {Status}", ex.Status);
            return new IngestObservationResponse
            {
                Success = false,
                ErrorMessage = $"gRPC error: {ex.Status.Detail}"
            };
        }
    }

    /// <summary>
    /// Evaluate a transaction for state transitions
    /// </summary>
    public async Task<EvaluateExpectationsResponse> EvaluateExpectationsAsync(EvaluateExpectationsRequest request)
    {
        try
        {
            _logger.LogInformation("EvaluateExpectations: TransactionId={TransactionId}, CorrelationId={CorrelationId}", 
                request.TransactionId, request.CorrelationId);
            
            var response = await _client.EvaluateExpectationsAsync(request);
            
            _logger.LogInformation("EvaluateExpectations completed: Success={Success}, TransitionOccurred={TransitionOccurred}, NewState={NewState}", 
                response.Success, response.TransitionOccurred, response.NewState);
            
            return response;
        }
        catch (Grpc.Core.RpcException ex)
        {
            _logger.LogError(ex, "gRPC error in EvaluateExpectations: {Status}", ex.Status);
            return new EvaluateExpectationsResponse
            {
                Success = false,
                ErrorMessage = $"gRPC error: {ex.Status.Detail}"
            };
        }
    }

    /// <summary>
    /// Generate an incident pack for a transaction
    /// </summary>
    public async Task<GenerateIncidentPackResponse> GenerateIncidentPackAsync(GenerateIncidentPackRequest request)
    {
        try
        {
            _logger.LogInformation("GenerateIncidentPack: TransactionId={TransactionId}, EscalationTier={EscalationTier}", 
                request.TransactionId, request.EscalationTier);
            
            var response = await _client.GenerateIncidentPackAsync(request);
            
            _logger.LogInformation("GenerateIncidentPack completed: Success={Success}, PackId={PackId}, HasPdf={HasPdf}", 
                response.Success, response.PackId, response.HasPdf);
            
            return response;
        }
        catch (Grpc.Core.RpcException ex)
        {
            _logger.LogError(ex, "gRPC error in GenerateIncidentPack: {Status}", ex.Status);
            return new GenerateIncidentPackResponse
            {
                Success = false,
                ErrorMessage = $"gRPC error: {ex.Status.Detail}"
            };
        }
    }

    /// <summary>
    /// Get transaction status
    /// </summary>
    public async Task<GetTransactionStatusResponse> GetTransactionStatusAsync(GetTransactionStatusRequest request)
    {
        try
        {
            _logger.LogInformation("GetTransactionStatus: TransactionId={TransactionId}", request.TransactionId);
            
            var response = await _client.GetTransactionStatusAsync(request);
            
            _logger.LogInformation("GetTransactionStatus completed: Success={Success}, CurrentState={CurrentState}", 
                response.Success, response.CurrentState);
            
            return response;
        }
        catch (Grpc.Core.RpcException ex)
        {
            _logger.LogError(ex, "gRPC error in GetTransactionStatus: {Status}", ex.Status);
            return new GetTransactionStatusResponse
            {
                Success = false,
                ErrorMessage = $"gRPC error: {ex.Status.Detail}"
            };
        }
    }

    /// <summary>
    /// Get transaction timeline
    /// </summary>
    public async Task<GetTransactionTimelineResponse> GetTransactionTimelineAsync(GetTransactionTimelineRequest request)
    {
        try
        {
            _logger.LogInformation("GetTransactionTimeline: TransactionId={TransactionId}", request.TransactionId);
            
            var response = await _client.GetTransactionTimelineAsync(request);
            
            _logger.LogInformation("GetTransactionTimeline completed: Success={Success}, StateVersion={StateVersion}, TransitionCount={TransitionCount}", 
                response.Success, response.StateVersion, response.StateTransitions.Count);
            
            return response;
        }
        catch (Grpc.Core.RpcException ex)
        {
            _logger.LogError(ex, "gRPC error in GetTransactionTimeline: {Status}", ex.Status);
            return new GetTransactionTimelineResponse
            {
                Success = false,
                ErrorMessage = $"gRPC error: {ex.Status.Detail}"
            };
        }
    }

    #endregion

    #region Legacy Interface Methods (mapped to proto methods)

    /// <summary>
    /// Evaluate a fund event - maps to EvaluateExpectations
    /// </summary>
    public async Task<EvaluateResponse> EvaluateAsync(FundEventRequest request, string correlationId)
    {
        try
        {
            _logger.LogInformation("EvaluateAsync: KoreId={KoreId}, EventId={EventId}, CorrelationId={CorrelationId}", 
                request.KoreId, request.EventId, correlationId);
            
            // Map FundEventRequest to EvaluateExpectationsRequest using KoreId as transaction identifier
            var grpcRequest = new EvaluateExpectationsRequest
            {
                TransactionId = request.KoreId,
                CorrelationId = correlationId
            };
            
            var grpcResponse = await _client.EvaluateExpectationsAsync(grpcRequest);
            
            // Map response back to legacy EvaluateResponse
            return new EvaluateResponse
            {
                Success = grpcResponse.Success,
                DecisionId = grpcResponse.TransitionId,
                Classification = grpcResponse.NewState.ToString(),
                Outcome = grpcResponse.TransitionOccurred ? "TRANSITION" : "NO_CHANGE",
                FundStatus = grpcResponse.NewState.ToString(),
                TriggeredRules = new List<string> { grpcResponse.Trigger },
                RequiredActions = new List<string>(),
                EvidenceHash = "",
                ErrorMessage = grpcResponse.ErrorMessage
            };
        }
        catch (Grpc.Core.RpcException ex)
        {
            _logger.LogError(ex, "gRPC error in EvaluateAsync: {Status}", ex.Status);
            return new EvaluateResponse
            {
                Success = false,
                ErrorMessage = $"gRPC error: {ex.Status.Detail}"
            };
        }
    }

    /// <summary>
    /// Get decision by ID - maps to GetTransactionStatus
    /// </summary>
    public async Task<DecisionResponse?> GetDecisionAsync(string decisionId)
    {
        try
        {
            _logger.LogInformation("GetDecisionAsync: DecisionId={DecisionId}", decisionId);
            
            var grpcRequest = new GetTransactionStatusRequest
            {
                TransactionId = decisionId
            };
            
            var grpcResponse = await _client.GetTransactionStatusAsync(grpcRequest);
            
            if (!grpcResponse.Success)
            {
                _logger.LogWarning("GetDecisionAsync failed: {Error}", grpcResponse.ErrorMessage);
                return null;
            }
            
            // Parse timestamps from string to DateTime
            DateTime.TryParse(grpcResponse.CreatedAt, out var createdAt);
            DateTime.TryParse(grpcResponse.UpdatedAt, out var updatedAt);
            
            return new DecisionResponse
            {
                DecisionId = grpcResponse.TransactionId,
                EventId = grpcResponse.KoreId,
                Classification = grpcResponse.CurrentState.ToString(),
                Outcome = grpcResponse.IsFrozen ? "FROZEN" : "ACTIVE",
                FundStatus = grpcResponse.CurrentState.ToString(),
                ClearanceId = null,
                TriggeredRules = new List<string>(),
                EvidenceIds = new List<string>(),
                CreatedAt = createdAt,
                UpdatedAt = updatedAt
            };
        }
        catch (Grpc.Core.RpcException ex)
        {
            _logger.LogError(ex, "gRPC error in GetDecisionAsync: {Status}", ex.Status);
            return null;
        }
    }

    /// <summary>
    /// Package evidence - maps to GenerateIncidentPack
    /// </summary>
    public async Task<EvidencePackageResponse> PackageEvidenceAsync(string decisionId, bool includePdfLayout, bool includeZip)
    {
        try
        {
            _logger.LogInformation("PackageEvidenceAsync: DecisionId={DecisionId}, IncludePdf={IncludePdf}", 
                decisionId, includePdfLayout);
            
            var grpcRequest = new GenerateIncidentPackRequest
            {
                TransactionId = decisionId,
                EscalationTier = 1, // Default tier
                CorrelationId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString()
            };
            
            var grpcResponse = await _client.GenerateIncidentPackAsync(grpcRequest);
            
            return new EvidencePackageResponse
            {
                PackageId = grpcResponse.PackId,
                PackageHash = grpcResponse.PackHash,
                MerkleRoot = grpcResponse.PackHash, // Use pack hash as merkle root
                EvidenceCount = 1
            };
        }
        catch (Grpc.Core.RpcException ex)
        {
            _logger.LogError(ex, "gRPC error in PackageEvidenceAsync: {Status}", ex.Status);
            throw new InvalidOperationException($"gRPC error: {ex.Status.Detail}", ex);
        }
    }

    /// <summary>
    /// Dispatch clearance - maps to IngestObservation with clearance evidence
    /// </summary>
    public async Task<ClearanceResponse> DispatchClearanceAsync(DispatchClearanceRequest request)
    {
        try
        {
            _logger.LogInformation("DispatchClearanceAsync: DecisionId={DecisionId}, BankName={BankName}", 
                request.DecisionId, request.BankName);
            
            // Map clearance dispatch to observation ingestion
            var grpcRequest = new IngestObservationRequest
            {
                TransactionId = request.DecisionId,
                EvidenceType = EvidenceTypeProto.ManualCreditConfirm,
                Source = EvidenceSourceProto.ManualUpload,
                ObservedAt = DateTime.UtcNow.ToString("O"),
                CorrelationId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString(),
                ExternalReference = request.UserApprovalId
            };
            
            // Add clearance metadata
            grpcRequest.Metadata.Add("bank_name", request.BankName);
            grpcRequest.Metadata.Add("account_number", request.AccountNumber);
            grpcRequest.Metadata.Add("lick_signature", request.LickSignature);
            foreach (var action in request.Actions)
            {
                grpcRequest.Metadata.Add($"action_{request.Actions.IndexOf(action)}", action);
            }
            
            var grpcResponse = await _client.IngestObservationAsync(grpcRequest);
            
            return new ClearanceResponse
            {
                Success = grpcResponse.Success,
                ClearanceId = grpcResponse.ObservationId,
                Outcome = grpcResponse.TransitionOccurred ? "CLEARED" : "PENDING",
                ActionResults = request.Actions.Select(a => new ActionResultDto
                {
                    Action = a,
                    Success = grpcResponse.Success,
                    AdapterAck = grpcResponse.ObservationId
                }).ToList(),
                ErrorMessage = grpcResponse.ErrorMessage
            };
        }
        catch (Grpc.Core.RpcException ex)
        {
            _logger.LogError(ex, "gRPC error in DispatchClearanceAsync: {Status}", ex.Status);
            return new ClearanceResponse
            {
                Success = false,
                ErrorMessage = $"gRPC error: {ex.Status.Detail}"
            };
        }
    }

    public async Task<MerkleRootResponse?> GetMerkleRootAsync(DateTime periodStart, DateTime periodEnd)
    {
        try
        {
            _logger.LogInformation("GetMerkleRootAsync: PeriodStart={PeriodStart}, PeriodEnd={PeriodEnd}", 
                periodStart, periodEnd);

            var timelineRequest = new GetTransactionTimelineRequest
            {
                TransactionId = $"PERIOD-{periodStart:yyyyMMdd}-{periodEnd:yyyyMMdd}"
            };

            var timelineResponse = await _client.GetTransactionTimelineAsync(timelineRequest);

            var evidenceHashes = new List<byte[]>();
            foreach (var transition in timelineResponse.StateTransitions)
            {
                if (!string.IsNullOrEmpty(transition.EvidenceId))
                {
                    var hashBytes = System.Text.Encoding.UTF8.GetBytes(transition.EvidenceId);
                    evidenceHashes.Add(SHA256.HashData(hashBytes));
                }
            }

            if (evidenceHashes.Count == 0)
            {
                _logger.LogWarning("No evidence hashes found for period {PeriodStart} to {PeriodEnd}", periodStart, periodEnd);
                return new MerkleRootResponse
                {
                    PeriodStart = periodStart,
                    PeriodEnd = periodEnd,
                    MerkleRoot = "",
                    EvidenceCount = 0
                };
            }

            var merkleRoot = ComputeMerkleRoot(evidenceHashes);

            return new MerkleRootResponse
            {
                PeriodStart = periodStart,
                PeriodEnd = periodEnd,
                MerkleRoot = BitConverter.ToString(merkleRoot).Replace("-", "").ToLowerInvariant(),
                EvidenceCount = evidenceHashes.Count
            };
        }
        catch (Grpc.Core.RpcException ex)
        {
            _logger.LogError(ex, "gRPC error in GetMerkleRootAsync: {Status}", ex.Status);
            return null;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error in GetMerkleRootAsync");
            return null;
        }
    }

    private static byte[] ComputeMerkleRoot(List<byte[]> hashes)
    {
        if (hashes.Count == 0)
            throw new ArgumentException("Cannot compute Merkle root of an empty hash list.", nameof(hashes));
        if (hashes.Count == 1) return hashes[0];
        var nextLevel = new List<byte[]>();
        for (var i = 0; i < hashes.Count; i += 2)
        {
            var left = hashes[i];
            var right = (i + 1 < hashes.Count) ? hashes[i + 1] : hashes[i];
            var combined = new byte[left.Length + right.Length];
            Buffer.BlockCopy(left, 0, combined, 0, left.Length);
            Buffer.BlockCopy(right, 0, combined, left.Length, right.Length);
            nextLevel.Add(SHA256.HashData(combined));
        }
        return ComputeMerkleRoot(nextLevel);
    }

    #endregion

    public void Dispose()
    {
        if (!_disposed)
        {
            _channel?.Dispose();
            _disposed = true;
        }
    }
}
