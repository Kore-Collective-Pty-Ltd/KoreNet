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
    [Route("api/governance")]
    public class GovernanceController : ControllerBase
    {
        private readonly IConfigMapGovernanceService _governanceService;
        private readonly ILogger<GovernanceController> _logger;

        public GovernanceController(IConfigMapGovernanceService governanceService, ILogger<GovernanceController> logger)
        {
            _governanceService = governanceService;
            _logger = logger;
        }

        [HttpPost("config")]
        public async Task<IActionResult> CreateOrUpdateConfig([FromBody] ConfigMapUpdateRequest request)
        {
            if (!ModelState.IsValid) return BadRequest(ModelState);

            var entry = await _governanceService.CreateOrUpdateEntryAsync(
                request.TenantId,
                request.ConfigType,
                request.ConfigKey,
                JsonSerializer.Serialize(request.ConfigValue),
                "admin",
                request.ChangeReason
            );

            return Ok(new ConfigMapResponse
            {
                Success = true,
                EntryId = entry.EntryId,
                Version = entry.Version,
                Message = $"Config {request.ConfigKey} saved (version {entry.Version})"
            });
        }

        [HttpGet("config/{entryId}")]
        public async Task<IActionResult> GetConfig(string entryId)
        {
            var entry = await _governanceService.GetEntryAsync(entryId);
            if (entry == null) return NotFound(new { message = $"Config entry {entryId} not found" });
            return Ok(new ConfigMapEntryDto
            {
                EntryId = entry.EntryId,
                ConfigType = entry.ConfigType,
                ConfigKey = entry.ConfigKey,
                ConfigValue = entry.ConfigValue,
                Version = entry.Version,
                Status = entry.Status,
                ModifiedBy = entry.ModifiedBy,
                UpdatedAt = entry.UpdatedAt
            });
        }

        [HttpGet("config/tenant/{tenantId}")]
        public async Task<IActionResult> ListConfigs(string tenantId, [FromQuery] string? configType = null)
        {
            var entries = await _governanceService.ListEntriesAsync(tenantId, configType);
            return Ok(new ConfigMapListResponse
            {
                Entries = entries.Select(e => new ConfigMapEntryDto
                {
                    EntryId = e.EntryId,
                    ConfigType = e.ConfigType,
                    ConfigKey = e.ConfigKey,
                    ConfigValue = e.ConfigValue,
                    Version = e.Version,
                    Status = e.Status,
                    ModifiedBy = e.ModifiedBy,
                    UpdatedAt = e.UpdatedAt
                }).ToArray(),
                TotalCount = entries.Length
            });
        }

        [HttpPost("config/rollback")]
        public async Task<IActionResult> RollbackConfig([FromBody] ConfigMapRollbackRequest request)
        {
            if (!ModelState.IsValid) return BadRequest(ModelState);

            var entry = await _governanceService.RollbackEntryAsync(request.EntryId, request.TargetVersion, "admin");
            return Ok(new ConfigMapResponse
            {
                Success = true,
                EntryId = entry.EntryId,
                Version = entry.Version,
                Message = $"Rolled back to version {request.TargetVersion}"
            });
        }

        [HttpGet("config/history/{tenantId}/{configKey}")]
        public async Task<IActionResult> GetConfigHistory(string tenantId, string configKey)
        {
            var entries = await _governanceService.GetEntryHistoryAsync(tenantId, configKey);
            return Ok(new { entries, totalCount = entries.Length });
        }

        [HttpDelete("config/{entryId}")]
        public async Task<IActionResult> DeleteConfig(string entryId)
        {
            await _governanceService.DeleteEntryAsync(entryId, "admin");
            return Ok(new { success = true, message = "Config entry deleted" });
        }
    }
}
