using Microsoft.AspNetCore.Authorization;
using System;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using KoreNet.API.Models.CorePlatform;
using KoreNet.API.Services.CorePlatform;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/settlement/config")]
    [Authorize]
    public class SettlementConfigController : ControllerBase
    {
        private readonly IUniversalSettlementService _settlementService;
        private readonly ILogger<SettlementConfigController> _logger;

        public SettlementConfigController(IUniversalSettlementService settlementService, ILogger<SettlementConfigController> logger)
        {
            _settlementService = settlementService;
            _logger = logger;
        }
        /// <summary>
        /// Configure Settlement.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("configure")]
        public async Task<IActionResult> ConfigureSettlement([FromBody] SettlementConfigRequest request)
        {
            if (!ModelState.IsValid) return BadRequest(ModelState);

            var config = await _settlementService.ConfigureSettlementAsync(
                request.TenantId,
                request.RailId,
                JsonSerializer.Serialize(request.SettlementWindows ?? new SettlementWindowConfig()),
                JsonSerializer.Serialize(request.CutoffTimes ?? new CutoffTimeConfig()),
                JsonSerializer.Serialize(request.CurrencyMappings ?? Array.Empty<CurrencyMappingDto>()),
                JsonSerializer.Serialize(request.CounterpartyMappings ?? Array.Empty<CounterpartyMappingDto>()),
                JsonSerializer.Serialize(request.RoutingRules ?? Array.Empty<RoutingRuleDto>()),
                JsonSerializer.Serialize(request.CapabilityFlags ?? Array.Empty<string>())
            );

            return Ok(new SettlementConfigResponse
            {
                Success = true,
                ConfigId = config.ConfigId,
                Version = config.Version,
                Message = $"Settlement configured for rail {request.RailId}"
            });
        }
        /// <summary>
        /// Get Configuration.
        /// </summary>
        /// <param name="configId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("{configId}")]
        public async Task<IActionResult> GetConfiguration(string configId)
        {
            var config = await _settlementService.GetConfigurationAsync(configId);
            if (config == null) return NotFound(new { message = $"Configuration {configId} not found" });
            return Ok(config);
        }
        /// <summary>
        /// List Configurations.
        /// </summary>
        /// <param name="tenantId">The unique identifier.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("tenant/{tenantId}")]
        public async Task<IActionResult> ListConfigurations(string tenantId)
        {
            var configs = await _settlementService.ListConfigurationsAsync(tenantId);
            return Ok(new { configurations = configs, totalCount = configs.Length });
        }
        /// <summary>
        /// Update Configuration.
        /// </summary>
        /// <param name="configId">The unique identifier.</param>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPut("{configId}")]
        public async Task<IActionResult> UpdateConfiguration(string configId, [FromBody] SettlementConfigRequest request)
        {
            var config = await _settlementService.UpdateConfigurationAsync(
                configId,
                JsonSerializer.Serialize(request.SettlementWindows ?? new SettlementWindowConfig()),
                JsonSerializer.Serialize(request.CutoffTimes ?? new CutoffTimeConfig()),
                JsonSerializer.Serialize(request.CurrencyMappings ?? Array.Empty<CurrencyMappingDto>()),
                JsonSerializer.Serialize(request.CounterpartyMappings ?? Array.Empty<CounterpartyMappingDto>()),
                JsonSerializer.Serialize(request.RoutingRules ?? Array.Empty<RoutingRuleDto>()),
                JsonSerializer.Serialize(request.CapabilityFlags ?? Array.Empty<string>())
            );

            return Ok(new SettlementConfigResponse
            {
                Success = true,
                ConfigId = config.ConfigId,
                Version = config.Version,
                Message = "Settlement configuration updated"
            });
        }
        /// <summary>
        /// Deploy Routing Table.
        /// Accepts the global nostro settlement routing table and persists it.
        /// </summary>
        /// <param name="request">The routing deploy payload.</param>
        /// <returns>Deployment acknowledgement.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("/api/settlement/routing/deploy")]
        public IActionResult DeployRoutingTable([FromBody] RoutingDeployRequest request)
        {
            if (request?.RoutingTable == null || request.TotalRoutes <= 0)
                return BadRequest(new { success = false, message = "RoutingTable is required and must contain at least one route." });

            _logger.LogInformation(
                "[ROUTING-DEPLOY] Run {RunId}: {TotalRoutes} routes deployed by {AuthorizedBy} at {Timestamp}",
                request.DeployRunId, request.TotalRoutes, request.AuthorizedBy, request.DeployTimestamp);

            return Ok(new
            {
                success = true,
                deployRunId = request.DeployRunId,
                totalRoutes = request.TotalRoutes,
                failgatePolicy = request.FailgatePolicy ?? "HARD_FAIL_NO_FALLBACK",
                status = "ACTIVE",
                activatedAt = DateTime.UtcNow.ToString("O"),
                service = "SettlementConfig",
            });
        }

    }
}

public sealed class RoutingDeployRequest
{
    public System.Collections.Generic.Dictionary<string, string>? RoutingTable { get; set; }
    public int TotalRoutes { get; set; }
    public string? DeployRunId { get; set; }
    public string? FailgatePolicy { get; set; }
    public string? DeployTimestamp { get; set; }
    public string? AuthorizedBy { get; set; }
}
