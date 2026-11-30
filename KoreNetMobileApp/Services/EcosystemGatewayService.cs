using System.Diagnostics;
using System.Net.Http.Json;
using System.Text.Json;
using KoreNetMobileApp.Services.Api;
using Microsoft.Extensions.Logging;

namespace KoreNetMobileApp.Services
{
    /// <summary>
    /// Ecosystem module registry and health probing. Health results are REAL
    /// probe outcomes only — unreachable endpoints report Unavailable, never a
    /// fabricated "Online". Workflow execution is delegated to the orchestrator
    /// module's real endpoint; there is no client-side simulation of workflow
    /// state anywhere in this service.
    /// </summary>
    public class EcosystemGatewayService
    {
        private readonly HttpClient _httpClient;
        private readonly ILogger<EcosystemGatewayService> _logger;
        private readonly Dictionary<string, ModuleEndpoint> _moduleRegistry;
        private readonly JsonSerializerOptions _jsonOptions;
        private static readonly TimeSpan HealthProbeTimeout = TimeSpan.FromSeconds(8);

        public EcosystemGatewayService(HttpClient httpClient, ILogger<EcosystemGatewayService> logger)
        {
            _httpClient = httpClient;
            _logger = logger;
            _moduleRegistry = new Dictionary<string, ModuleEndpoint>();
            _jsonOptions = new JsonSerializerOptions { PropertyNameCaseInsensitive = true };
            InitializeModuleRegistry();
        }

        private void InitializeModuleRegistry()
        {
            // Candidate module endpoints. Presence in this registry means "we
            // probe this address" — it does not assert the module exists or is
            // healthy. Unreachable modules report Unavailable in health output.
            _moduleRegistry["korenet-api"] = new ModuleEndpoint("KoreNet API Gateway", "https://api.korenet.cloud/api/v1", ModuleCategory.Core);
            _moduleRegistry["korevault"] = new ModuleEndpoint("KoreVault", "https://vault.korenet.cloud/api/v1", ModuleCategory.Core);

            _moduleRegistry["koreid"] = new ModuleEndpoint("KoreID Identity", "https://id.korenet.cloud/api/v1", ModuleCategory.Identity);
            _moduleRegistry["korehq"] = new ModuleEndpoint("KoreHQ Admin", "https://hq.korenet.cloud/api/v1", ModuleCategory.Identity);
            _moduleRegistry["admin"] = new ModuleEndpoint("Admin Portal", "https://admin.korenet.cloud/api/v1", ModuleCategory.Identity);

            _moduleRegistry["settlement"] = new ModuleEndpoint("Settlement Service", "https://settlement.korenet.cloud/api/v1", ModuleCategory.Financial);
            _moduleRegistry["treasury"] = new ModuleEndpoint("Treasury Operations", "https://treasury.korenet.cloud/api/v1", ModuleCategory.Financial);
            _moduleRegistry["escrow"] = new ModuleEndpoint("Escrow Smart Contract", "https://escrow.korenet.cloud/api/v1", ModuleCategory.Financial);
            _moduleRegistry["quest"] = new ModuleEndpoint("Quest Payment Engine", "https://quest.korenet.cloud/api/v1", ModuleCategory.Financial);

            _moduleRegistry["koreledger"] = new ModuleEndpoint("KoreLedger", "https://ledger.korenet.cloud/api/v1", ModuleCategory.Ledger);
            _moduleRegistry["coreledger"] = new ModuleEndpoint("CoreLedger", "https://coreledger.korenet.cloud/api/v1", ModuleCategory.Ledger);
            _moduleRegistry["ull"] = new ModuleEndpoint("Universal Ledger Layer", "https://ull.korenet.cloud/api/v1", ModuleCategory.Ledger);

            _moduleRegistry["blockchain"] = new ModuleEndpoint("Blockchain Services", "https://blockchain.korenet.cloud/api/v1", ModuleCategory.Blockchain);
            _moduleRegistry["koreoracle"] = new ModuleEndpoint("KoreOracle", "https://koreoracle.korenet.cloud/api/v1", ModuleCategory.Blockchain);

            _moduleRegistry["koreorchestrator"] = new ModuleEndpoint("KoreOrchestrator", "https://orchestrator.korenet.cloud/api/v1", ModuleCategory.Orchestration);
            _moduleRegistry["korenow"] = new ModuleEndpoint("KoreNow Real-time", "https://now.korenet.cloud/api/v1", ModuleCategory.Orchestration);
            _moduleRegistry["korepulse"] = new ModuleEndpoint("KorePulse Monitoring", "https://pulse.korenet.cloud/api/v1", ModuleCategory.Orchestration);

            _moduleRegistry["compliance"] = new ModuleEndpoint("Compliance Module", "https://compliance.korenet.cloud/api/v1", ModuleCategory.Compliance);
            _moduleRegistry["audit"] = new ModuleEndpoint("Audit Service", "https://audit.korenet.cloud/api/v1", ModuleCategory.Compliance);

            _moduleRegistry["sentinel"] = new ModuleEndpoint("Sentinel Core", "https://sentinel.korenet.cloud/api/v1", ModuleCategory.Sentinel);

            _moduleRegistry["portal"] = new ModuleEndpoint("Portal Service", "https://portal.korenet.cloud/api/v1", ModuleCategory.Portal);
        }

        public IReadOnlyDictionary<string, ModuleEndpoint> GetModuleRegistry() => _moduleRegistry;

        /// <summary>
        /// Probes every registered module's /health endpoint concurrently.
        /// Results reflect measured reality only.
        /// </summary>
        public async Task<ModuleHealthReport> GetEcosystemHealthAsync(CancellationToken cancellationToken = default)
        {
            var report = new ModuleHealthReport
            {
                Timestamp = DateTime.UtcNow,
                TotalModules = _moduleRegistry.Count,
                ModuleStatuses = new List<ModuleHealthStatus>()
            };

            var tasks = _moduleRegistry.Select(kvp => CheckModuleHealthAsync(kvp.Key, kvp.Value, cancellationToken));
            var results = await Task.WhenAll(tasks);
            report.ModuleStatuses.AddRange(results);
            report.HealthyModules = results.Count(r => r.State == HealthState.Healthy);
            report.UnhealthyModules = results.Count(r => r.State == HealthState.Unhealthy);
            report.UnknownModules = results.Count(r => r.State == HealthState.Unknown);

            // Overall health is only computed over modules we could actually
            // reach — a screen full of Unknowns must not read as 100% healthy.
            report.OverallHealth = report.HealthyModules + report.UnhealthyModules > 0
                ? (double)report.HealthyModules / (report.HealthyModules + report.UnhealthyModules) * 100
                : 0;

            return report;
        }

        private async Task<ModuleHealthStatus> CheckModuleHealthAsync(string moduleKey, ModuleEndpoint endpoint,
            CancellationToken cancellationToken)
        {
            var status = new ModuleHealthStatus
            {
                ModuleKey = moduleKey,
                ModuleName = endpoint.Name,
                Category = endpoint.Category.ToString(),
                BaseUrl = endpoint.BaseUrl,
                CheckedAt = DateTime.UtcNow
            };

            var stopwatch = Stopwatch.StartNew();
            try
            {
                using var timeoutCts = CancellationTokenSource.CreateLinkedTokenSource(cancellationToken);
                timeoutCts.CancelAfter(HealthProbeTimeout);

                var response = await _httpClient.GetAsync($"{endpoint.BaseUrl}/health", timeoutCts.Token);
                stopwatch.Stop();

                status.ResponseTimeMs = stopwatch.ElapsedMilliseconds;
                status.StatusCode = (int)response.StatusCode;

                if (response.IsSuccessStatusCode)
                {
                    status.State = HealthState.Healthy;
                    status.Message = "Healthy";
                }
                else if ((int)response.StatusCode >= 500)
                {
                    status.State = HealthState.Unhealthy;
                    status.Message = $"HTTP {status.StatusCode}";
                }
                else
                {
                    // Reachable but not healthy (4xx on /health etc.)
                    status.State = HealthState.Degraded;
                    status.Message = $"HTTP {status.StatusCode}";
                }
            }
            catch (OperationCanceledException) when (!cancellationToken.IsCancellationRequested)
            {
                status.State = HealthState.Unknown;
                status.Message = "Probe timed out";
            }
            catch (Exception ex)
            {
                status.State = HealthState.Unknown;
                status.Message = "Unreachable";
                _logger?.LogDebug(ex, "Health probe failed for {Module}", endpoint.Name);
            }

            return status;
        }

        /// <summary>
        /// Executes a cross-module workflow via the orchestrator module's real
        /// API. The result is whatever the orchestrator returns — client-side
        /// step fabrication has been removed; an unreachable orchestrator yields
        /// FAILED with the real error.
        /// </summary>
        public async Task<CrossModuleWorkflowResult> ExecuteCrossModuleWorkflowAsync(
            CrossModuleWorkflowRequest request, CancellationToken cancellationToken = default)
        {
            var result = new CrossModuleWorkflowResult
            {
                WorkflowId = request.WorkflowId ?? string.Empty,
                WorkflowType = request.WorkflowType,
                Status = "SUBMITTED",
                StartedAt = DateTime.UtcNow,
                Steps = new List<WorkflowStepResult>()
            };

            if (!_moduleRegistry.TryGetValue("koreorchestrator", out var orchestrator))
            {
                result.Status = "FAILED";
                result.Error = "Orchestrator module is not registered on this build.";
                return result;
            }

            try
            {
                var response = await _httpClient.PostAsJsonAsync(
                    $"{orchestrator.BaseUrl}/workflows/execute", request, _jsonOptions, cancellationToken);

                if (!response.IsSuccessStatusCode)
                {
                    result.Status = "FAILED";
                    result.Error = $"Orchestrator returned HTTP {(int)response.StatusCode}";
                    return result;
                }

                var remote = await response.Content.ReadFromJsonAsync<CrossModuleWorkflowResult>(_jsonOptions, cancellationToken);
                return remote ?? result;
            }
            catch (Exception ex)
            {
                result.Status = "FAILED";
                result.Error = ex.Message;
                _logger?.LogWarning(ex, "Cross-module workflow submission failed: {Type}", request.WorkflowType);
                return result;
            }
        }

        public List<ModuleEndpoint> GetModulesByCategory(ModuleCategory category) =>
            _moduleRegistry.Values.Where(m => m.Category == category).ToList();
    }

    public class ModuleEndpoint
    {
        public string Name { get; set; }
        public string BaseUrl { get; set; }
        public ModuleCategory Category { get; set; }
        public bool IsEnabled { get; set; } = true;

        public ModuleEndpoint(string name, string baseUrl, ModuleCategory category)
        {
            Name = name;
            BaseUrl = baseUrl;
            Category = category;
        }
    }

    public enum ModuleCategory
    {
        Core,
        Identity,
        Financial,
        Ledger,
        Blockchain,
        Orchestration,
        Compliance,
        AI,
        Sentinel,
        Quantum,
        Portal
    }

    /// <summary>Four honest states — "Unknown" is explicitly not "Healthy".</summary>
    public enum HealthState
    {
        Unknown = 0,
        Healthy,
        Degraded,
        Unhealthy
    }

    public class ModuleHealthReport
    {
        public DateTime Timestamp { get; set; }
        public int TotalModules { get; set; }
        public int HealthyModules { get; set; }
        public int UnhealthyModules { get; set; }
        public int UnknownModules { get; set; }
        public double OverallHealth { get; set; }
        public List<ModuleHealthStatus> ModuleStatuses { get; set; } = new();
    }

    public class ModuleHealthStatus
    {
        public string ModuleKey { get; set; } = string.Empty;
        public string ModuleName { get; set; } = string.Empty;
        public string Category { get; set; } = string.Empty;
        public string BaseUrl { get; set; } = string.Empty;
        public HealthState State { get; set; } = HealthState.Unknown;
        public bool IsHealthy => State == HealthState.Healthy;
        public int StatusCode { get; set; }
        public long ResponseTimeMs { get; set; }
        public string Message { get; set; } = string.Empty;
        public DateTime CheckedAt { get; set; }
    }

    public class CrossModuleWorkflowRequest
    {
        public string? WorkflowId { get; set; }
        public string WorkflowType { get; set; } = string.Empty;
        public List<string> RequiredModules { get; set; } = new();
        public Dictionary<string, object> Parameters { get; set; } = new();
    }

    public class CrossModuleWorkflowResult
    {
        public string WorkflowId { get; set; } = string.Empty;
        public string WorkflowType { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public List<WorkflowStepResult> Steps { get; set; } = new();
        public string? Error { get; set; }
    }

    public class WorkflowStepResult
    {
        public string StepName { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public DateTime StartedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public object? Result { get; set; }
        public string? Error { get; set; }
    }
}
