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
    [Route("api/modules")]
    public class ModulesController : ControllerBase
    {
        private readonly IModuleRegistryService _moduleService;
        private readonly ILogger<ModulesController> _logger;

        public ModulesController(IModuleRegistryService moduleService, ILogger<ModulesController> logger)
        {
            _moduleService = moduleService;
            _logger = logger;
        }

        [HttpPost("register")]
        public async Task<IActionResult> RegisterModule([FromBody] ModuleRegisterRequest request)
        {
            if (!ModelState.IsValid) return BadRequest(ModelState);

            var module = await _moduleService.RegisterModuleAsync(
                request.TenantId,
                request.ModuleName,
                request.ModuleType,
                request.Endpoint,
                JsonSerializer.Serialize(request.Configuration ?? new { })
            );

            return Ok(new ModuleRegisterResponse
            {
                Success = true,
                ModuleId = module.ModuleId,
                Status = module.Status,
                Message = $"Module {request.ModuleName} registered"
            });
        }

        [HttpGet("{moduleId}")]
        public async Task<IActionResult> GetModule(string moduleId)
        {
            var module = await _moduleService.GetModuleAsync(moduleId);
            if (module == null) return NotFound(new { message = $"Module {moduleId} not found" });

            return Ok(new ModuleDetailDto
            {
                ModuleId = module.ModuleId,
                ModuleName = module.ModuleName,
                ModuleType = module.ModuleType,
                Version = module.Version,
                Status = module.Status,
                Endpoint = module.Endpoint,
                Metrics = module.Metrics,
                HealthStatus = module.HealthStatus,
                LastHeartbeatAt = module.LastHeartbeatAt,
                RegisteredAt = module.RegisteredAt
            });
        }

        [HttpGet("tenant/{tenantId}")]
        public async Task<IActionResult> ListModules(string tenantId, [FromQuery] string? moduleType = null)
        {
            var modules = await _moduleService.ListModulesAsync(tenantId, moduleType);
            return Ok(new ModuleListResponse
            {
                Modules = modules.Select(m => new ModuleDetailDto
                {
                    ModuleId = m.ModuleId,
                    ModuleName = m.ModuleName,
                    ModuleType = m.ModuleType,
                    Version = m.Version,
                    Status = m.Status,
                    Endpoint = m.Endpoint,
                    Metrics = m.Metrics,
                    HealthStatus = m.HealthStatus,
                    LastHeartbeatAt = m.LastHeartbeatAt,
                    RegisteredAt = m.RegisteredAt
                }).ToArray(),
                TotalCount = modules.Length
            });
        }

        [HttpPost("{moduleId}/heartbeat")]
        public async Task<IActionResult> Heartbeat(string moduleId, [FromBody] ModuleHeartbeatRequest request)
        {
            var module = await _moduleService.UpdateHeartbeatAsync(
                moduleId,
                JsonSerializer.Serialize(request.Metrics ?? new { }),
                JsonSerializer.Serialize(request.HealthStatus ?? new { })
            );

            return Ok(new { success = true, moduleId = module.ModuleId, lastHeartbeat = module.LastHeartbeatAt });
        }

        [HttpPost("{moduleId}/deregister")]
        public async Task<IActionResult> DeregisterModule(string moduleId)
        {
            var module = await _moduleService.DeregisterModuleAsync(moduleId);
            return Ok(new { success = true, moduleId = module.ModuleId, status = module.Status });
        }

        [HttpPost("{moduleId}/activate")]
        public async Task<IActionResult> ActivateModule(string moduleId)
        {
            var module = await _moduleService.ActivateModuleAsync(moduleId);
            return Ok(new { success = true, moduleId = module.ModuleId, status = module.Status });
        }
    }
}
