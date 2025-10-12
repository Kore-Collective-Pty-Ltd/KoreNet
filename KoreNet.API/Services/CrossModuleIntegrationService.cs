using System;
using System.Collections.Generic;
using System.Diagnostics.CodeAnalysis;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;

namespace KoreNet.API.Services
{
    public interface ICrossModuleIntegrationService
    {
        Task<ModuleIntegrationResult> CoordinateModulesAsync(string migrationId, List<string> modules, CancellationToken ct = default);
        Task<bool> NotifyModuleAsync(string moduleName, string eventType, object data, CancellationToken ct = default);
        Task<ModuleHealthStatus> CheckModuleHealthAsync(string moduleName, CancellationToken ct = default);
        Task<List<ModuleIntegration>> GetRegisteredModulesAsync(CancellationToken ct = default);
    }

    public class CrossModuleIntegrationService : ICrossModuleIntegrationService
    {
        private readonly ILogger<CrossModuleIntegrationService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IWebhookManagementService _webhookService;

        private static readonly List<ModuleIntegration> _registeredModules = new()
        {
            new ModuleIntegration { ModuleName = "KoreVault", Endpoint = "https://vault.korenet.cloud/api/v1", Enabled = true },
            new ModuleIntegration { ModuleName = "KoreChain", Endpoint = "https://blockchain.korenet.cloud/api/v1", Enabled = true },
            new ModuleIntegration { ModuleName = "KoreDNA", Endpoint = "https://dna.korenet.cloud/api/v1", Enabled = true },
            new ModuleIntegration { ModuleName = "KoreSettlement", Endpoint = "https://settlement.korenet.cloud/api/v1", Enabled = true },
            new ModuleIntegration { ModuleName = "SniffSniffAI", Endpoint = "https://ai.korenet.cloud/api/v1", Enabled = true },
            new ModuleIntegration { ModuleName = "KoreTradex", Endpoint = "https://tradex.korenet.cloud/api/v1", Enabled = true }
        };

        public CrossModuleIntegrationService(
            ILogger<CrossModuleIntegrationService> logger,
            IAuditTrail auditTrail,
            IWebhookManagementService webhookService)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _webhookService = webhookService;
        }

        [SuppressMessage("Security", "CA2254:Template should be a static expression", Justification = "Using structured logging with parameterized values prevents log injection")]
        public async Task<ModuleIntegrationResult> CoordinateModulesAsync(
            string migrationId,
            List<string> modules,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Coordinating {ModuleCount} modules for migration {MigrationId}",
                modules.Count, migrationId);

            var coordinations = new List<ModuleCoordination>();
            var allSuccessful = true;

            foreach (var moduleName in modules)
            {
                try
                {
                    var module = _registeredModules.Find(m => m.ModuleName == moduleName);
                    if (module == null || !module.Enabled)
                    {
                        coordinations.Add(new ModuleCoordination
                        {
                            ModuleName = moduleName,
                            Success = false,
                            ErrorMessage = "Module not registered or disabled"
                        });
                        allSuccessful = false;
                        continue;
                    }

                    var notified = await NotifyModuleAsync(moduleName, "MIGRATION_STARTED", new { migrationId }, ct);
                    
                    coordinations.Add(new ModuleCoordination
                    {
                        ModuleName = moduleName,
                        Success = notified,
                        ResponseTime = DateTime.UtcNow
                    });

                    if (!notified)
                    {
                        allSuccessful = false;
                    }
                }
                catch (Exception ex)
                {
                    _logger.LogError(ex, "Failed to coordinate module {ModuleName}", moduleName);
                    
                    coordinations.Add(new ModuleCoordination
                    {
                        ModuleName = moduleName,
                        Success = false,
                        ErrorMessage = ex.Message
                    });
                    
                    allSuccessful = false;
                }
            }

            await _auditTrail.LogAsync("MODULES_COORDINATED", new
            {
                migrationId,
                totalModules = modules.Count,
                successfulModules = coordinations.Count(c => c.Success),
                failedModules = coordinations.Count(c => !c.Success),
                timestamp = DateTime.UtcNow
            });

            return new ModuleIntegrationResult
            {
                Success = allSuccessful,
                MigrationId = migrationId,
                Coordinations = coordinations,
                CoordinatedAt = DateTime.UtcNow
            };
        }

        [SuppressMessage("Security", "CA2254:Template should be a static expression", Justification = "Using structured logging with parameterized values prevents log injection")]
        public async Task<bool> NotifyModuleAsync(
            string moduleName,
            string eventType,
            object data,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Notifying module {ModuleName} of event {EventType}", moduleName, eventType);

            var module = _registeredModules.Find(m => m.ModuleName == moduleName);
            if (module == null || !module.Enabled)
            {
                return false;
            }

            try
            {
                var webhookUrl = $"{module.Endpoint}/webhooks/migration";
                var payload = new
                {
                    moduleName,
                    eventType,
                    data,
                    timestamp = DateTime.UtcNow
                };

                var result = await _webhookService.DeliverWebhookWithRetryAsync(
                    webhookUrl,
                    payload,
                    new WebhookDeliveryOptions { MaxRetries = 3, BaseDelaySeconds = 2 },
                    ct);

                await _auditTrail.LogAsync("MODULE_NOTIFIED", new
                {
                    moduleName,
                    eventType,
                    success = result.Success,
                    timestamp = DateTime.UtcNow
                });

                return result.Success;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to notify module {ModuleName}", moduleName);
                return false;
            }
        }

        [SuppressMessage("Security", "CA2254:Template should be a static expression", Justification = "Using structured logging with parameterized values prevents log injection")]
        public async Task<ModuleHealthStatus> CheckModuleHealthAsync(string moduleName, CancellationToken ct = default)
        {
            _logger.LogInformation("Checking health of module {ModuleName}", moduleName);

            await Task.Delay(50, ct);

            var module = _registeredModules.Find(m => m.ModuleName == moduleName);
            if (module == null)
            {
                return new ModuleHealthStatus
                {
                    ModuleName = moduleName,
                    IsHealthy = false,
                    Status = "NOT_REGISTERED",
                    Message = "Module not registered",
                    CheckedAt = DateTime.UtcNow
                };
            }

            return new ModuleHealthStatus
            {
                ModuleName = moduleName,
                IsHealthy = module.Enabled,
                Status = module.Enabled ? "HEALTHY" : "DISABLED",
                Message = module.Enabled ? "Module operational" : "Module disabled",
                Endpoint = module.Endpoint,
                CheckedAt = DateTime.UtcNow
            };
        }

        public async Task<List<ModuleIntegration>> GetRegisteredModulesAsync(CancellationToken ct = default)
        {
            await Task.CompletedTask;
            return _registeredModules;
        }
    }

    public class ModuleIntegrationResult
    {
        public bool Success { get; set; }
        public string MigrationId { get; set; } = string.Empty;
        public List<ModuleCoordination> Coordinations { get; set; } = new();
        public DateTime CoordinatedAt { get; set; }
    }

    public class ModuleCoordination
    {
        public string ModuleName { get; set; } = string.Empty;
        public bool Success { get; set; }
        public DateTime? ResponseTime { get; set; }
        public string? ErrorMessage { get; set; }
    }

    public class ModuleIntegration
    {
        public string ModuleName { get; set; } = string.Empty;
        public string Endpoint { get; set; } = string.Empty;
        public bool Enabled { get; set; }
        public DateTime RegisteredAt { get; set; } = DateTime.UtcNow;
    }

    public class ModuleHealthStatus
    {
        public string ModuleName { get; set; } = string.Empty;
        public bool IsHealthy { get; set; }
        public string Status { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public string? Endpoint { get; set; }
        public DateTime CheckedAt { get; set; }
    }
}
