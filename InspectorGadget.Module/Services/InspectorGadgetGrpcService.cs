using Grpc.Core;
using InspectorGadget.Module.Protos;
using InspectorGadget.Module.Models;
using ProtoService = InspectorGadget.Module.Protos.InspectorGadgetService;

namespace InspectorGadget.Module.Services;

public class InspectorGadgetGrpcService : ProtoService.InspectorGadgetServiceBase
{
    private readonly IInspectorGadgetService _service;
    private readonly ILogger<InspectorGadgetGrpcService> _logger;

    public InspectorGadgetGrpcService(
        IInspectorGadgetService service,
        ILogger<InspectorGadgetGrpcService> logger)
    {
        _service = service;
        _logger = logger;
    }

    public override async Task<IntelligenceResponse> ExecuteSS7Exploitation(SS7Request request, ServerCallContext context)
    {
        try
        {

            _logger.LogInformation("gRPC: ExecuteSS7Exploitation called");

            var operationRequest = new SS7OperationRequest
            {
                TargetNetwork = request.TargetNetwork,
                OperationType = request.OperationType,
                GTCodeLevel = request.GtCodeLevel,
                Parameters = request.Parameters.ToDictionary(kvp => kvp.Key, kvp => kvp.Value)
            };

            var result = await _service.ExecuteSS7ExploitationAsync(operationRequest);

            return new IntelligenceResponse
            {
                Success = result.Success,
                OperationId = result.OperationId,
                Status = result.Status,
                Message = result.Message,
                Timestamp = result.Timestamp.Ticks
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "ExecuteSS7Exploitation failed");
            throw new RpcException(new Status(StatusCode.Internal, $"ExecuteSS7Exploitation failed: {ex.Message}"));
        }
    }

    public override async Task<GeolocationResponse> TrackCellularDevice(Protos.CellularTrackingRequest request, ServerCallContext context)
    {
        try
        {

            _logger.LogInformation("gRPC: TrackCellularDevice called");

            var trackingRequest = new Models.CellularTrackingRequest
            {
                PhoneNumber = request.PhoneNumber,
                IdentityNumber = request.IdentityNumber,
                TrackingMethod = request.TrackingMethod,
                RealTime = request.RealTime
            };

            var result = await _service.TrackCellularDeviceAsync(trackingRequest);

            var response = new GeolocationResponse
            {
                Success = result.Success,
                Latitude = result.Latitude,
                Longitude = result.Longitude,
                AccuracyMeters = result.AccuracyMeters,
                LocationDescription = result.LocationDescription,
                Timestamp = result.Timestamp.Ticks
            };

            response.BaseStations.AddRange(result.BaseStations);

            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "TrackCellularDevice failed");
            throw new RpcException(new Status(StatusCode.Internal, $"TrackCellularDevice failed: {ex.Message}"));
        }
    }

    public override async Task<ProfileResponse> GatherOSINT(Protos.OSINTRequest request, ServerCallContext context)
    {
        try
        {

            _logger.LogInformation("gRPC: GatherOSINT called");

            var osintRequest = new Models.OSINTRequest
            {
                TargetIdentifier = request.TargetIdentifier,
                Sources = request.Sources.ToArray(),
                AnalysisDepth = request.AnalysisDepth,
                IncludeSocialMedia = request.IncludeSocialMedia,
                IncludeFinancial = request.IncludeFinancial
            };

            var result = await _service.GatherOSINTAsync(osintRequest);

            var response = new ProfileResponse
            {
                Success = result.Success,
                ProfileId = result.ProfileId,
                RiskScore = result.RiskScore,
                BehavioralAnalysis = result.BehavioralAnalysis
            };

            response.ProfileData.Add(result.ProfileData);
            response.RiskIndicators.AddRange(result.RiskIndicators);

            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GatherOSINT failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GatherOSINT failed: {ex.Message}"));
        }
    }

    public override async Task<BlockchainResponse> TrackBlockchainTransaction(Protos.BlockchainTrackingRequest request, ServerCallContext context)
    {
        try
        {

            _logger.LogInformation("gRPC: TrackBlockchainTransaction called");

            var trackingRequest = new Models.BlockchainTrackingRequest
            {
                TransactionHash = request.TransactionHash,
                Blockchain = request.Blockchain,
                WalletAddress = request.WalletAddress,
                TrackMixing = request.TrackMixing,
                DepthLevels = request.DepthLevels
            };

            var result = await _service.TrackBlockchainTransactionAsync(trackingRequest);

            var response = new BlockchainResponse
            {
                Success = result.Success,
                TransactionId = result.TransactionId,
                TotalValueUsd = result.TotalValueUSD,
                MixingDetected = result.MixingDetected
            };

            response.TransactionGraph.AddRange(result.TransactionGraph.Select(tx => new Protos.TransactionNode
            {
                TxHash = tx.TxHash,
                FromAddress = tx.FromAddress,
                ToAddress = tx.ToAddress,
                Amount = tx.Amount,
                Timestamp = tx.Timestamp.Ticks,
                Blockchain = tx.Blockchain
            }));

            response.RelatedWallets.AddRange(result.RelatedWallets);
            response.RiskFlags.AddRange(result.RiskFlags);

            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "TrackBlockchainTransaction failed");
            throw new RpcException(new Status(StatusCode.Internal, $"TrackBlockchainTransaction failed: {ex.Message}"));
        }
    }

    public override async Task<TrainingResponse> ExecuteTrainingModule(TrainingRequest request, ServerCallContext context)
    {
        try
        {

            _logger.LogInformation("gRPC: ExecuteTrainingModule called");

            var result = await _service.ExecuteTrainingModuleAsync(request.ModuleName);

            return new TrainingResponse
            {
                Success = result.Success,
                ModuleName = result.ModuleName,
                Status = result.Status,
                Message = result.Message,
                CompletionTime = result.CompletionTime.Ticks
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "ExecuteTrainingModule failed");
            throw new RpcException(new Status(StatusCode.Internal, $"ExecuteTrainingModule failed: {ex.Message}"));
        }
    }

    public override async Task<PersonaStatusResponse> GetPersonaStatus(PersonaStatusRequest request, ServerCallContext context)
    {
        try
        {

            _logger.LogInformation("gRPC: GetPersonaStatus called");

            var result = await _service.GetPersonaStatusAsync();

            var response = new PersonaStatusResponse
            {
                PersonaName = result.PersonaName,
                Status = result.Status,
                TrainingCompletion = result.TrainingCompletion,
                ActiveOperations = result.ActiveOperations
            };

            response.Specialties.AddRange(result.Specialties);

            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetPersonaStatus failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetPersonaStatus failed: {ex.Message}"));
        }
    }

    public override async Task<InterceptionResponse> InterceptCommunications(Protos.InterceptionRequest request, ServerCallContext context)
    {
        try
        {

            _logger.LogInformation("gRPC: InterceptCommunications called");

            var interceptionRequest = new Models.InterceptionRequest
            {
                TargetIdentifier = request.TargetIdentifier,
                Platforms = request.Platforms.ToArray(),
                RealTime = request.RealTime,
                DurationMinutes = request.DurationMinutes
            };

            var result = await _service.InterceptCommunicationsAsync(interceptionRequest);

            var response = new InterceptionResponse
            {
                Success = result.Success,
                OperationId = result.OperationId,
                Status = result.Status
            };

            response.Records.AddRange(result.Records.Select(r => new Protos.CommunicationRecord
            {
                RecordId = r.RecordId,
                Platform = r.Platform,
                ContentType = r.ContentType,
                Timestamp = r.Timestamp.ToString("O"),
                Metadata = r.Metadata
            }));

            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "InterceptCommunications failed");
            throw new RpcException(new Status(StatusCode.Internal, $"InterceptCommunications failed: {ex.Message}"));
        }
    }

    public override async Task<FinancialIntelResponse> AnalyzeFinancialIntelligence(Protos.FinancialIntelRequest request, ServerCallContext context)
    {
        try
        {

            _logger.LogInformation("gRPC: AnalyzeFinancialIntelligence called");

            var intelRequest = new Models.FinancialIntelRequest
            {
                TargetIdentifier = request.TargetIdentifier,
                Blockchains = request.Blockchains.ToArray(),
                IncludeBanking = request.IncludeBanking,
                AnalysisDepth = request.AnalysisDepth
            };

            var result = await _service.AnalyzeFinancialIntelligenceAsync(intelRequest);

            var response = new FinancialIntelResponse
            {
                Success = result.Success,
                TotalVolumeUsd = result.TotalVolumeUSD,
                MoneyLaunderingScore = result.MoneyLaunderingScore
            };

            response.Transactions.AddRange(result.Transactions.Select(t => new Protos.FinancialTransaction
            {
                TransactionId = t.TransactionId,
                Source = t.Source,
                Destination = t.Destination,
                Amount = t.Amount,
                Currency = t.Currency,
                Timestamp = t.Timestamp.Ticks
            }));

            response.RiskIndicators.AddRange(result.RiskIndicators);

            return response;
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "AnalyzeFinancialIntelligence failed");
            throw new RpcException(new Status(StatusCode.Internal, $"AnalyzeFinancialIntelligence failed: {ex.Message}"));
        }
    }
}
