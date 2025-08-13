using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    [Authorize]
    public class PersonaController : ControllerBase
    {
        private readonly ISentinelIntegrationService _sentinelService;
        private readonly ILogger<PersonaController> _logger;

        public PersonaController(
            ISentinelIntegrationService sentinelService,
            ILogger<PersonaController> logger)
        {
            _sentinelService = sentinelService;
            _logger = logger;
        }

        [HttpGet]
        public async Task<IActionResult> GetAllPersonas()
        {
            try
            {
                var personas = await _sentinelService.GetAsync<PersonaListResponse>("api/persona");
                return Ok(personas);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error retrieving personas");
                return StatusCode(500, new { error = "Failed to retrieve personas", details = ex.Message });
            }
        }

        [HttpGet("{name}")]
        public async Task<IActionResult> GetPersona(string name)
        {
            try
            {
                var persona = await _sentinelService.GetAsync<PersonaResponse>($"api/persona/{name}");
                return Ok(persona);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error retrieving persona {PersonaName}", name);
                return StatusCode(500, new { error = $"Failed to retrieve persona {name}", details = ex.Message });
            }
        }

        [HttpPost]
        public async Task<IActionResult> CreatePersona([FromBody] CreatePersonaRequest request)
        {
            try
            {
                var persona = await _sentinelService.PostAsync<PersonaResponse>("api/persona", request);
                return CreatedAtAction(nameof(GetPersona), new { name = persona.Name }, persona);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error creating persona");
                return StatusCode(500, new { error = "Failed to create persona", details = ex.Message });
            }
        }

        [HttpPut("{name}")]
        public async Task<IActionResult> UpdatePersona(string name, [FromBody] UpdatePersonaRequest request)
        {
            try
            {
                var persona = await _sentinelService.PutAsync<PersonaResponse>($"api/persona/{name}", request);
                return Ok(persona);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error updating persona {PersonaName}", name);
                return StatusCode(500, new { error = $"Failed to update persona {name}", details = ex.Message });
            }
        }

        [HttpDelete("{name}")]
        public async Task<IActionResult> DeletePersona(string name)
        {
            try
            {
                await _sentinelService.DeleteAsync($"api/persona/{name}");
                return NoContent();
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error deleting persona {PersonaName}", name);
                return StatusCode(500, new { error = $"Failed to delete persona {name}", details = ex.Message });
            }
        }

        [HttpPost("{name}/activate")]
        public async Task<IActionResult> ActivatePersona(string name)
        {
            try
            {
                var result = await _sentinelService.PostAsync<PersonaActivationResponse>($"api/persona/{name}/activate", new { });
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error activating persona {PersonaName}", name);
                return StatusCode(500, new { error = $"Failed to activate persona {name}", details = ex.Message });
            }
        }

        [HttpPost("{name}/deactivate")]
        public async Task<IActionResult> DeactivatePersona(string name)
        {
            try
            {
                var result = await _sentinelService.PostAsync<PersonaActivationResponse>($"api/persona/{name}/deactivate", new { });
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error deactivating persona {PersonaName}", name);
                return StatusCode(500, new { error = $"Failed to deactivate persona {name}", details = ex.Message });
            }
        }

        [HttpGet("{name}/metrics")]
        public async Task<IActionResult> GetPersonaMetrics(string name)
        {
            try
            {
                var metrics = await _sentinelService.GetAsync<PersonaMetricsResponse>($"api/persona/{name}/metrics");
                return Ok(metrics);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error retrieving metrics for persona {PersonaName}", name);
                return StatusCode(500, new { error = $"Failed to retrieve metrics for persona {name}", details = ex.Message });
            }
        }

        [HttpPost("{name}/train")]
        public async Task<IActionResult> TrainPersona(string name, [FromBody] TrainPersonaRequest request)
        {
            try
            {
                var result = await _sentinelService.PostAsync<TrainingResponse>($"api/persona/{name}/train", request);
                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error training persona {PersonaName}", name);
                return StatusCode(500, new { error = $"Failed to train persona {name}", details = ex.Message });
            }
        }
    }

    public class PersonaListResponse
    {
        public List<PersonaResponse> Personas { get; set; } = new();
        public int TotalCount { get; set; }
    }

    public class PersonaResponse
    {
        public string Name { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public string Model { get; set; } = string.Empty;
        public bool IsActive { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime UpdatedAt { get; set; }
        public Dictionary<string, object> Configuration { get; set; } = new();
        public PersonaMetrics Metrics { get; set; } = new();
    }

    public class PersonaMetrics
    {
        public int TotalInteractions { get; set; }
        public double AverageResponseTime { get; set; }
        public double SuccessRate { get; set; }
        public DateTime LastInteraction { get; set; }
    }

    public class CreatePersonaRequest
    {
        public string Name { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public string Model { get; set; } = "gpt-4o";
        public Dictionary<string, object> Configuration { get; set; } = new();
    }

    public class UpdatePersonaRequest
    {
        public string Description { get; set; } = string.Empty;
        public string Model { get; set; } = string.Empty;
        public Dictionary<string, object> Configuration { get; set; } = new();
    }

    public class PersonaActivationResponse
    {
        public bool Success { get; set; }
        public string Message { get; set; } = string.Empty;
        public bool IsActive { get; set; }
    }

    public class PersonaMetricsResponse
    {
        public string PersonaName { get; set; } = string.Empty;
        public PersonaMetrics Metrics { get; set; } = new();
        public List<InteractionLog> RecentInteractions { get; set; } = new();
    }

    public class InteractionLog
    {
        public DateTime Timestamp { get; set; }
        public string Type { get; set; } = string.Empty;
        public double ResponseTime { get; set; }
        public bool Success { get; set; }
    }

    public class TrainPersonaRequest
    {
        public string TrainingData { get; set; } = string.Empty;
        public string TrainingType { get; set; } = "incremental";
        public Dictionary<string, object> Parameters { get; set; } = new();
    }

    public class TrainingResponse
    {
        public bool Success { get; set; }
        public string TrainingId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
    }
}
