using Grpc.Core;
using Microsoft.Extensions.Logging;
using Sentinel.Persona.Module;

namespace Sentinel.Persona.Module.Services;

public class SentinelPersonaGrpcService : global::Sentinel.Persona.Module.SentinelPersonaService.SentinelPersonaServiceBase
{
    private readonly ISentinelPersonaService _personaService;
    private readonly ILogger<SentinelPersonaGrpcService> _logger;

    public SentinelPersonaGrpcService(ISentinelPersonaService personaService, ILogger<SentinelPersonaGrpcService> logger)
    {
        _personaService = personaService;
        _logger = logger;
    }

    public override async Task<HealthResponse> GetHealth(HealthRequest request, ServerCallContext context)
    {
        try
        {

            var health = await _personaService.GetHealthAsync();
        
            return new HealthResponse
            {
                IsHealthy = health.IsHealthy,
                Version = health.Version,
                Timestamp = health.Timestamp.ToString("o")
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GetHealth failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetHealth failed: {ex.Message}"));
        }
    }

    public override async Task<TrainPersonaResponse> TrainPersona(TrainPersonaRequest request, ServerCallContext context)
    {
        try
        {
            var result = await _personaService.TrainPersonaAsync(
                request.PersonaName,
                new TrainingRequest(request.ModuleName, request.RunAllModules),
                context.CancellationToken);
            return new TrainPersonaResponse
            {
                Success = result.Success,
                Message = result.Message,
                TrainingCompletion = result.Data.TryGetValue("trainingCompletion", out var pct) && pct is int i ? i : 100
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "TrainPersona failed for {PersonaName}", request.PersonaName);
            throw new RpcException(new Status(StatusCode.Internal, $"TrainPersona failed: {ex.Message}"));
        }
    }

    public override async Task<TrainAllPersonasResponse> TrainAllPersonas(TrainAllPersonasRequest request, ServerCallContext context)
    {
        try
        {
            var result = await _personaService.TrainAllPersonasAsync(context.CancellationToken);
            var total = result.Data.TryGetValue("totalPersonas", out var t) && t is int ti ? ti : 0;
            var successes = result.Data.TryGetValue("successCount", out var sc) && sc is int si ? si : 0;
            return new TrainAllPersonasResponse
            {
                Success = result.Success,
                Message = result.Message,
                TotalPersonas = total,
                SuccessCount = successes
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "TrainAllPersonas failed");
            throw new RpcException(new Status(StatusCode.Internal, $"TrainAllPersonas failed: {ex.Message}"));
        }
    }

    public override async Task<GetPersonaStatusResponse> GetPersonaStatus(GetPersonaStatusRequest request, ServerCallContext context)
    {
        try
        {
            var status = await _personaService.GetPersonaStatusAsync(request.PersonaName, context.CancellationToken);
            return new GetPersonaStatusResponse
            {
                Name = status.Name,
                Status = status.Status,
                TrainingCompletion = status.TrainingCompletion,
                LastTrainingDate = status.LastTrainingDate == DateTime.MinValue
                    ? string.Empty
                    : status.LastTrainingDate.ToString("o")
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GetPersonaStatus failed for {PersonaName}", request.PersonaName);
            throw new RpcException(new Status(StatusCode.Internal, $"GetPersonaStatus failed: {ex.Message}"));
        }
    }
}
