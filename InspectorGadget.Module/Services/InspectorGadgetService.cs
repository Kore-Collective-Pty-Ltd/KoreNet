using System.Net.Http.Json;
using InspectorGadget.Module.Models;
using Sentinel.Core.Models;
using CorePersonaStatus = Sentinel.Core.Models.PersonaStatus;

namespace InspectorGadget.Module.Services;

public class InspectorGadgetService : IInspectorGadgetService
{
    private readonly ISS7ExploitationService _ss7Service;
    private readonly ICellularGeolocationService _geolocationService;
    private readonly IOSINTProfilingService _osintService;
    private readonly IBlockchainTrackingService _blockchainService;
    private readonly InspectorGadgetPersona _persona;
    private readonly ILogger<InspectorGadgetService> _logger;

    public InspectorGadgetService(
        ISS7ExploitationService ss7Service,
        ICellularGeolocationService geolocationService,
        IOSINTProfilingService osintService,
        IBlockchainTrackingService blockchainService,
        ILogger<InspectorGadgetService> logger)
    {
        _ss7Service = ss7Service;
        _geolocationService = geolocationService;
        _osintService = osintService;
        _blockchainService = blockchainService;
        _persona = new InspectorGadgetPersona();
        _logger = logger;
    }

    public async Task<IntelligenceOperationResult> ExecuteSS7ExploitationAsync(SS7OperationRequest request)
    {
        _logger.LogInformation("Executing SS7 exploitation operation: {OperationType}", request.OperationType);
        
        try
        {
            var result = await _ss7Service.ExploitSS7NetworkAsync(request);
            return result;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "SS7 exploitation failed");
            return new IntelligenceOperationResult
            {
                Success = false,
                Message = $"SS7 exploitation failed: {ex.Message}",
                OperationId = "ERROR-REQUIRES-KOREID"
            };
        }
    }

    public async Task<GeolocationResult> TrackCellularDeviceAsync(CellularTrackingRequest request)
    {
        _logger.LogInformation("Tracking cellular device: {PhoneNumber}", request.PhoneNumber);
        
        try
        {
            var result = await _geolocationService.LocateDeviceAsync(request.PhoneNumber, request.IdentityNumber);
            return result;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Cellular tracking failed");
            return new GeolocationResult
            {
                Success = false,
                Message = $"Tracking failed: {ex.Message}"
            };
        }
    }

    public async Task<OSINTProfileResult> GatherOSINTAsync(OSINTRequest request)
    {
        _logger.LogInformation("Gathering OSINT for target: {Target}", request.TargetIdentifier);
        
        try
        {
            var result = await _osintService.BuildProfileAsync(request.TargetIdentifier, request.Sources);
            return result;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "OSINT gathering failed");
            return new OSINTProfileResult
            {
                Success = false,
                Message = $"OSINT gathering failed: {ex.Message}",
                ProfileId = "ERROR-REQUIRES-KOREID"
            };
        }
    }

    public async Task<BlockchainTrackingResult> TrackBlockchainTransactionAsync(BlockchainTrackingRequest request)
    {
        _logger.LogInformation("Tracking blockchain transaction: {TxHash} on {Blockchain}", 
            request.TransactionHash, request.Blockchain);
        
        try
        {
            var result = await _blockchainService.TrackTransactionAsync(request.TransactionHash, request.Blockchain);
            return result;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Blockchain tracking failed");
            return new BlockchainTrackingResult
            {
                Success = false,
                Message = $"Blockchain tracking failed: {ex.Message}",
                TransactionId = request.TransactionHash
            };
        }
    }

    public async Task<TrainingResult> ExecuteTrainingModuleAsync(string moduleName)
    {
        _logger.LogInformation("Executing training module: {ModuleName}", moduleName);
        
        try
        {
            _persona.Status = CorePersonaStatus.Training;
            var result = await _persona.ExecuteTrainingModule(moduleName);
            _persona.Status = CorePersonaStatus.Active;

            return new TrainingResult
            {
                Success = result.IsSuccess,
                ModuleName = moduleName,
                Status = result.Status.ToString(),
                Message = result.Message,
                CompletionTime = result.Timestamp
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Training module execution failed");
            _persona.Status = CorePersonaStatus.Active;
            return new TrainingResult
            {
                Success = false,
                ModuleName = moduleName,
                Status = "Failed",
                Message = $"Training failed: {ex.Message}",
                CompletionTime = DateTime.UtcNow
            };
        }
    }

    public Task<PersonaStatusDto> GetPersonaStatusAsync()
    {
        var status = new PersonaStatusDto
        {
            PersonaName = _persona.Name,
            Status = _persona.Status.ToString(),
            TrainingCompletion = _persona.TrainingCompletionPercentage,
            Specialties = _persona.Specialties.ToArray(),
            ActiveOperations = 0 // Would track from a database in production
        };

        return Task.FromResult(status); // Production: sync result wrapped
    }

    public async Task<InterceptionResult> InterceptCommunicationsAsync(InterceptionRequest request)
    {
        _logger.LogInformation("Intercepting communications for target: {Target}", request.TargetIdentifier);
        
        try
        {
            var endpoint = Environment.GetEnvironmentVariable("INSPECTOR_GADGET_API_ENDPOINT") ?? "https://api.korenet.cloud/api/v1/inspector-gadget";
            using var httpClient = new System.Net.Http.HttpClient { Timeout = TimeSpan.FromSeconds(60) };
            var payload = new { targetIdentifier = request.TargetIdentifier, operationType = "INTERCEPT", timestamp = DateTime.UtcNow };
            var response = await httpClient.PostAsJsonAsync($"{endpoint}/intercept", payload);
            response.EnsureSuccessStatusCode();
            var result = await response.Content.ReadFromJsonAsync<InterceptionResult>();
            _logger.LogInformation("Interception completed for target: {Target}", request.TargetIdentifier);
            return result ?? new InterceptionResult { Success = false, Message = "Failed to deserialize response" };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Interception failed for target: {Target}", request.TargetIdentifier);
            return new InterceptionResult { Success = false, Message = $"Interception failed: {ex.Message}" };
        }
    }

    public async Task<FinancialIntelligenceResult> AnalyzeFinancialIntelligenceAsync(FinancialIntelRequest request)
    {
        _logger.LogInformation("Analyzing financial intelligence for: {Target}", request.TargetIdentifier);
        
        try
        {
            var transactions = new List<FinancialTransaction>();
            
            foreach (var blockchain in request.Blockchains)
            {
                var result = await _blockchainService.TrackWalletAsync(request.TargetIdentifier, blockchain);
                if (result.Success && result.TransactionGraph != null)
                {
                    transactions.AddRange(result.TransactionGraph.Select(tx => new FinancialTransaction
                    {
                        TransactionId = tx.TxHash,
                        Source = tx.FromAddress,
                        Destination = tx.ToAddress,
                        Amount = tx.Amount,
                        Currency = blockchain,
                        Timestamp = tx.Timestamp
                    }));
                }
            }

            var totalVolume = transactions.Sum(t => t.Amount);
            
            return new FinancialIntelligenceResult
            {
                Success = true,
                Transactions = transactions,
                TotalVolumeUSD = totalVolume,
                RiskIndicators = new List<string>(),
                MoneyLaunderingScore = "Low"
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Financial intelligence analysis failed");
            return new FinancialIntelligenceResult
            {
                Success = false,
                Transactions = new List<FinancialTransaction>(),
                TotalVolumeUSD = 0,
                RiskIndicators = new List<string> { $"Analysis failed: {ex.Message}" },
                MoneyLaunderingScore = "Unknown"
            };
        }
    }
}
