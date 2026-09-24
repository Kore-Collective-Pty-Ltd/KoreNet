using Microsoft.Extensions.Logging;
using Sentinel.Core.Models;
using SentinelDesktop.Forms;

namespace SentinelDesktop.Services;

public class PersonaTrainingService
{
    private readonly ILogger<PersonaTrainingService> _logger;

    public PersonaTrainingService(ILogger<PersonaTrainingService> logger)
    {
        _logger = logger;
    }

    public async Task<ProcessResult> ExecuteTrainingModule(Sentinel.Core.Models.Persona persona, Sentinel.Core.Models.TrainingModule module)
    {
        try
        {
            _logger.LogInformation("Executing training module {ModuleName} for persona {PersonaName}", 
                module.Name, persona.Name);

            var result = await module.ExecuteAction();
            
            _logger.LogInformation("Training module {ModuleName} completed with status {Status}", 
                module.Name, result.IsSuccess ? "Success" : "Failed");

            return result;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error executing training module {ModuleName} for persona {PersonaName}", 
                module.Name, persona.Name);
            
            return ProcessResult.Failed($"Training module execution failed: {ex.Message}");
        }
    }

    public async Task<List<ProcessResult>> ExecuteAllTrainingModules(Sentinel.Core.Models.Persona persona)
    {
        var results = new List<ProcessResult>();
        
        foreach (var module in persona.TrainingModules)
        {
            var result = await ExecuteTrainingModule(persona, module);
            results.Add(result);
        }

        return results;
    }
}
