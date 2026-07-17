using Microsoft.AspNetCore.Mvc;
using Sentinel.Core.Models;
using Sentinel.Core.Services;
using System.Text.Json;

namespace SentinelWebApi.Controllers;

[ApiController]
[Route("api/[controller]")]
public class PersonaController : ControllerBase
{
    private readonly ILogger<PersonaController> _logger;
    private readonly List<Persona> _personas;

    public PersonaController(ILogger<PersonaController> logger)
    {
        _logger = logger;
        _personas = new List<Persona>
        {
            new GeneralBenjiiPersona(),
            new AdmiralTogoPersona(),
            new CaptainBentonPersona(),
            new KingKongPersona(),
            new HachikoPersona(),
            new SentinelPersona(),
            new KoreMeshPersona(),
            new MASSPersona(),
            new AnanziPersona(),
            new TheDominatrixPersona(),
            new TheOraclePersona(),
            new InspectorGadgetPersona(),
            new TheJuristPersona(),
            new BobTheBuilderPersona(),
            new LexPersona(),
            new BryanFuryPersona(),
            new LordVaderPersona(),
            new LiVinciPersona()
        };
    }

    /// <summary>
    /// Get All Personas.
    /// </summary>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet]
    public IActionResult GetAllPersonas()
    {
        try
        {
            var personaData = _personas.Select(p => new
            {
                p.Name,
                p.Role,
                p.Description,
                p.Specialties,
                p.Status,
                p.TrainingCompletionPercentage,
                p.LastTrainingDate,
                TrainingModuleCount = p.TrainingModules.Count
            });

            return Ok(personaData);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving personas");
            return StatusCode(500, new { error = "Failed to retrieve personas" });
        }
    }

    /// <summary>
    /// Get Persona.
    /// </summary>
    /// <param name="personaName">The name value.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("{personaName}")]
    public IActionResult GetPersona(string personaName)
    {
        try
        {
            var persona = _personas.FirstOrDefault(p =>
                p.Name.Equals(personaName, StringComparison.OrdinalIgnoreCase));

            if (persona == null)
            {
                return NotFound(new { error = $"Persona '{personaName}' not found" });
            }

            var personaDetails = new
            {
                persona.Name,
                persona.Role,
                persona.Description,
                persona.Specialties,
                persona.Status,
                persona.TrainingCompletionPercentage,
                persona.LastTrainingDate,
                persona.Metrics,
                TrainingModules = persona.TrainingModules.Select(tm => new
                {
                    tm.Name,
                    tm.Description,
                    tm.EstimatedDuration,
                    tm.Difficulty,
                    tm.ValidationCriteria
                })
            };

            return Ok(personaDetails);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving persona {PersonaName}", personaName);
            return StatusCode(500, new { error = "Failed to retrieve persona details" });
        }
    }

    /// <summary>
    /// Train Persona.
    /// </summary>
    /// <param name="personaName">The name value.</param>
    /// <param name="request">The request payload.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("{personaName}/train")]
    public async Task<IActionResult> TrainPersona(string personaName, [FromBody] TrainingRequest request)
    {
        try
        {
            var persona = _personas.FirstOrDefault(p =>
                p.Name.Equals(personaName, StringComparison.OrdinalIgnoreCase));

            if (persona == null)
            {
                return NotFound(new { error = $"Persona '{personaName}' not found" });
            }

            _logger.LogInformation("Starting training for persona {PersonaName}", personaName);
            persona.Status = PersonaStatus.Training;

            List<ProcessResult> results;

            if (string.IsNullOrEmpty(request.ModuleName))
            {
                results = await persona.ExecuteAllTrainingModules();
            }
            else
            {
                var result = await persona.ExecuteTrainingModule(request.ModuleName);
                results = new List<ProcessResult> { result };
            }

            persona.Status = PersonaStatus.Active;

            var trainingReport = new
            {
                PersonaName = persona.Name,
                TrainingCompleted = DateTime.UtcNow,
                ModulesTrained = results.Count,
                SuccessfulModules = results.Count(r => r.IsSuccess),
                FailedModules = results.Count(r => !r.IsSuccess),
                CompletionPercentage = persona.TrainingCompletionPercentage,
                Results = results.Select(r => new
                {
                    r.IsSuccess,
                    r.Status,
                    r.Message,
                    r.Timestamp
                })
            };

            return Ok(trainingReport);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error training persona {PersonaName}", personaName);
            return StatusCode(500, new { error = "Training failed", details = ex.Message });
        }
    }

    /// <summary>
    /// Activate Persona.
    /// </summary>
    /// <param name="personaName">The name value.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("{personaName}/activate")]
    public IActionResult ActivatePersona(string personaName)
    {
        try
        {
            var persona = _personas.FirstOrDefault(p =>
                p.Name.Equals(personaName, StringComparison.OrdinalIgnoreCase));

            if (persona == null)
            {
                return NotFound(new { error = $"Persona '{personaName}' not found" });
            }

            persona.Status = PersonaStatus.Active;
            _logger.LogInformation("Persona {PersonaName} activated", personaName);

            return Ok(new
            {
                PersonaName = persona.Name,
                Status = persona.Status.ToString(),
                ActivatedAt = DateTime.UtcNow,
                Message = $"Persona {persona.Name} is now active and ready for operations"
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error activating persona {PersonaName}", personaName);
            return StatusCode(500, new { error = "Activation failed" });
        }
    }

    /// <summary>
    /// Deactivate Persona.
    /// </summary>
    /// <param name="personaName">The name value.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpPost("{personaName}/deactivate")]
    public IActionResult DeactivatePersona(string personaName)
    {
        try
        {
            var persona = _personas.FirstOrDefault(p =>
                p.Name.Equals(personaName, StringComparison.OrdinalIgnoreCase));

            if (persona == null)
            {
                return NotFound(new { error = $"Persona '{personaName}' not found" });
            }

            persona.Status = PersonaStatus.Inactive;
            _logger.LogInformation("Persona {PersonaName} deactivated", personaName);

            return Ok(new
            {
                PersonaName = persona.Name,
                Status = persona.Status.ToString(),
                DeactivatedAt = DateTime.UtcNow,
                Message = $"Persona {persona.Name} has been deactivated"
            });
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error deactivating persona {PersonaName}", personaName);
            return StatusCode(500, new { error = "Deactivation failed" });
        }
    }

    /// <summary>
    /// Get Persona Metrics.
    /// </summary>
    /// <param name="personaName">The name value.</param>
    /// <returns>An IActionResult with the operation result.</returns>
    /// <response code="200">Success</response>
    /// <response code="400">Bad Request</response>
    /// <response code="401">Unauthorized</response>
    /// <response code="500">Internal Server Error</response>
    [HttpGet("{personaName}/metrics")]
    public IActionResult GetPersonaMetrics(string personaName)
    {
        try
        {
            var persona = _personas.FirstOrDefault(p =>
                p.Name.Equals(personaName, StringComparison.OrdinalIgnoreCase));

            if (persona == null)
            {
                return NotFound(new { error = $"Persona '{personaName}' not found" });
            }

            var metrics = new
            {
                PersonaName = persona.Name,
                Status = persona.Status.ToString(),
                TrainingCompletionPercentage = persona.TrainingCompletionPercentage,
                LastTrainingDate = persona.LastTrainingDate,
                TotalTrainingModules = persona.TrainingModules.Count,
                Specialties = persona.Specialties,
                DetailedMetrics = persona.Metrics,
                PerformanceIndicators = new
                {
                    Reliability = CalculateReliabilityScore(persona),
                    Efficiency = CalculateEfficiencyScore(persona),
                    Expertise = CalculateExpertiseScore(persona)
                }
            };

            return Ok(metrics);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error retrieving metrics for persona {PersonaName}", personaName);
            return StatusCode(500, new { error = "Failed to retrieve metrics" });
        }
    }

    private double CalculateReliabilityScore(Persona persona)
    {
        if (persona.Metrics.TryGetValue("SuccessRate", out var successRate) && successRate is double rate)
        {
            return rate * 100;
        }
        return persona.TrainingCompletionPercentage * 0.8; // Fallback calculation
    }

    private double CalculateEfficiencyScore(Persona persona)
    {
        var baseScore = persona.TrainingCompletionPercentage;
        var statusMultiplier = persona.Status == PersonaStatus.Active ? 1.0 : 0.7;
        return baseScore * statusMultiplier;
    }

    private double CalculateExpertiseScore(Persona persona)
    {
        var specialtyCount = persona.Specialties.Count;
        var moduleCount = persona.TrainingModules.Count;
        var completionBonus = persona.TrainingCompletionPercentage / 100.0;

        return Math.Min(100, (specialtyCount * 10) + (moduleCount * 5) + (completionBonus * 30));
    }
}

public class TrainingRequest
{
    public string? ModuleName { get; set; }
    public bool RunAllModules { get; set; } = false;
    public Dictionary<string, object> Parameters { get; set; } = new();
}
