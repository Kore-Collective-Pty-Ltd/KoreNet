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
    [Route("api/settlement")]
    public class SettlementConfigController : ControllerBase
    {
        private readonly IUniversalSettlementService _settlementService;
        private readonly ILogger<SettlementConfigController> _logger;

        public SettlementConfigController(IUniversalSettlementService settlementService, ILogger<SettlementConfigController> logger)
        {
            _settlementService = settlementService;
            _logger = logger;
        }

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

        [HttpGet("{configId}")]
        public async Task<IActionResult> GetConfiguration(string configId)
        {
            var config = await _settlementService.GetConfigurationAsync(configId);
            if (config == null) return NotFound(new { message = $"Configuration {configId} not found" });
            return Ok(config);
        }

        [HttpGet("tenant/{tenantId}")]
        public async Task<IActionResult> ListConfigurations(string tenantId)
        {
            var configs = await _settlementService.ListConfigurationsAsync(tenantId);
            return Ok(new { configurations = configs, totalCount = configs.Length });
        }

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
    }
}
