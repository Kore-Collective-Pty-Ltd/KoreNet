using System;
using System.Collections.Generic;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using StackExchange.Redis;
using KoreNet.JPM.SimulatorMultiverse.Models;

namespace KoreNet.JPM.SimulatorMultiverse.Services
{
    public interface IScenarioService
    {
        Task<ScenarioResult> CreateScenarioAsync(ScenarioRequest request, CancellationToken ct = default);
        Task<ScenarioResult> GetScenarioAsync(string scenarioId, CancellationToken ct = default);
        Task<ScenarioExecutionResult> ExecuteScenarioAsync(string scenarioId, string sandboxId, CancellationToken ct = default);
        Task<List<Scenario>> ListScenariosAsync(ScenarioType? type, int limit, CancellationToken ct = default);
        Task<List<Scenario>> GetBuiltInScenariosAsync(CancellationToken ct = default);
    }

    public class ScenarioService : IScenarioService
    {
        private readonly ILogger<ScenarioService> _logger;
        private readonly IConnectionMultiplexer _redis;

        public ScenarioService(
            ILogger<ScenarioService> logger,
            IConnectionMultiplexer redis)
        {
            _logger = logger;
            _redis = redis;
        }

        public async Task<ScenarioResult> CreateScenarioAsync(ScenarioRequest request, CancellationToken ct = default)
        {
            // PRODUCTION: ID generation requires real KoreID service integration
            _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
            throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
            _logger.LogInformation("Creating scenario {ScenarioId}: {Name}", scenarioId, request.Name);

            try
            {
                var scenario = new Scenario
                {
                    ScenarioId = scenarioId,
                    Name = request.Name,
                    Description = request.Description,
                    ScenarioType = request.ScenarioType,
                    Steps = request.Steps ?? new List<ScenarioStep>(),
                    Parameters = request.Parameters,
                    CreatedAt = DateTime.UtcNow
                };

                var db = _redis.GetDatabase();
                await db.StringSetAsync(
                    $"scenario:{scenarioId}",
                    JsonSerializer.Serialize(scenario),
                    TimeSpan.FromDays(365));

                await db.ListRightPushAsync("scenarios:all", scenarioId);

                return new ScenarioResult
                {
                    Success = true,
                    ScenarioId = scenarioId,
                    Scenario = scenario
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to create scenario {ScenarioId}", scenarioId);
                return new ScenarioResult
                {
                    Success = false,
                    ScenarioId = scenarioId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<ScenarioResult> GetScenarioAsync(string scenarioId, CancellationToken ct = default)
        {
            _logger.LogInformation("Getting scenario {ScenarioId}", scenarioId);

            try
            {
                var db = _redis.GetDatabase();
                var scenarioJson = await db.StringGetAsync($"scenario:{scenarioId}");

                if (!scenarioJson.HasValue)
                {
                    var builtIn = GetBuiltInScenario(scenarioId);
                    if (builtIn != null)
                    {
                        return new ScenarioResult
                        {
                            Success = true,
                            ScenarioId = scenarioId,
                            Scenario = builtIn
                        };
                    }

                    return new ScenarioResult
                    {
                        Success = false,
                        ScenarioId = scenarioId,
                        ErrorMessage = "Scenario not found"
                    };
                }

                var scenario = JsonSerializer.Deserialize<Scenario>(scenarioJson!);
                return new ScenarioResult
                {
                    Success = true,
                    ScenarioId = scenarioId,
                    Scenario = scenario
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get scenario {ScenarioId}", scenarioId);
                return new ScenarioResult
                {
                    Success = false,
                    ScenarioId = scenarioId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<ScenarioExecutionResult> ExecuteScenarioAsync(string scenarioId, string sandboxId, CancellationToken ct = default)
        {
            // PRODUCTION: ID generation requires real KoreID service integration
            _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
            throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
            _logger.LogInformation("Executing scenario {ScenarioId} in sandbox {SandboxId}, execution {ExecutionId}",
                scenarioId, sandboxId, executionId);

            try
            {
                var scenarioResult = await GetScenarioAsync(scenarioId, ct);
                if (!scenarioResult.Success || scenarioResult.Scenario == null)
                {
                    return new ScenarioExecutionResult
                    {
                        Success = false,
                        ExecutionId = executionId,
                        ScenarioId = scenarioId,
                        ErrorMessage = "Scenario not found"
                    };
                }

                var scenario = scenarioResult.Scenario;
                var stepResults = new List<ScenarioStepResult>();
                var startedAt = DateTime.UtcNow;

                foreach (var step in scenario.Steps)
                {
                    var stepResult = await ExecuteStepAsync(step, sandboxId, ct);
                    stepResults.Add(stepResult);

                    if (!stepResult.Success && scenario.ScenarioType != ScenarioType.FailureRecovery)
                    {
                        break;
                    }

                    if (step.Delay.HasValue)
                    {
                        await Task.Delay(step.Delay.Value, ct);
                    }
                }

                var completedAt = DateTime.UtcNow;
                var allSuccess = stepResults.TrueForAll(r => r.Success);

                var db = _redis.GetDatabase();
                await db.StringSetAsync(
                    $"scenario:execution:{executionId}",
                    JsonSerializer.Serialize(new
                    {
                        executionId,
                        scenarioId,
                        sandboxId,
                        stepResults,
                        startedAt,
                        completedAt,
                        success = allSuccess
                    }),
                    TimeSpan.FromDays(30));

                return new ScenarioExecutionResult
                {
                    Success = allSuccess,
                    ExecutionId = executionId,
                    ScenarioId = scenarioId,
                    StepResults = stepResults,
                    StartedAt = startedAt,
                    CompletedAt = completedAt
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to execute scenario {ScenarioId}", scenarioId);
                return new ScenarioExecutionResult
                {
                    Success = false,
                    ExecutionId = executionId,
                    ScenarioId = scenarioId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<List<Scenario>> ListScenariosAsync(ScenarioType? type, int limit, CancellationToken ct = default)
        {
            _logger.LogInformation("Listing scenarios of type {Type}", type?.ToString() ?? "all");

            try
            {
                var scenarios = new List<Scenario>();

                var builtIn = await GetBuiltInScenariosAsync(ct);
                scenarios.AddRange(builtIn);

                var db = _redis.GetDatabase();
                var scenarioIds = await db.ListRangeAsync("scenarios:all", 0, limit - 1);

                foreach (var scenarioId in scenarioIds)
                {
                    var scenarioJson = await db.StringGetAsync($"scenario:{scenarioId}");
                    if (scenarioJson.HasValue)
                    {
                        var scenario = JsonSerializer.Deserialize<Scenario>(scenarioJson!);
                        if (scenario != null)
                        {
                            if (!type.HasValue || scenario.ScenarioType == type.Value)
                            {
                                scenarios.Add(scenario);
                            }
                        }
                    }
                }

                return scenarios;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to list scenarios");
                return new List<Scenario>();
            }
        }

        public Task<List<Scenario>> GetBuiltInScenariosAsync(CancellationToken ct = default)
        {
            var scenarios = new List<Scenario>
            {
                new Scenario
                {
                    ScenarioId = "BUILTIN-HAPPY-PATH",
                    Name = "Happy Path - Single SWIFT Payment",
                    Description = "Standard successful SWIFT payment flow",
                    ScenarioType = ScenarioType.HappyPath,
                    Steps = new List<ScenarioStep>
                    {
                        new ScenarioStep { StepNumber = 1, Action = "InitiatePayment", Parameters = new Dictionary<string, object> { { "rail", "SWIFT" }, { "amount", 100000m } }, ExpectedResult = "ACCEPTED" },
                        new ScenarioStep { StepNumber = 2, Action = "ValidateCompliance", ExpectedResult = "PASSED" },
                        new ScenarioStep { StepNumber = 3, Action = "AuthorizePayment", ExpectedResult = "AUTHORIZED" },
                        new ScenarioStep { StepNumber = 4, Action = "ExecutePayment", ExpectedResult = "EXECUTED" },
                        new ScenarioStep { StepNumber = 5, Action = "ConfirmSettlement", ExpectedResult = "SETTLED" }
                    },
                    CreatedAt = DateTime.UtcNow
                },
                new Scenario
                {
                    ScenarioId = "BUILTIN-COMPLIANCE-REJECTION",
                    Name = "Compliance Rejection Scenario",
                    Description = "Payment rejected due to compliance failure",
                    ScenarioType = ScenarioType.ComplianceRejection,
                    Steps = new List<ScenarioStep>
                    {
                        new ScenarioStep { StepNumber = 1, Action = "InitiatePayment", Parameters = new Dictionary<string, object> { { "rail", "SWIFT" }, { "amount", 100000m }, { "sanctionedCountry", true } }, ExpectedResult = "ACCEPTED" },
                        new ScenarioStep { StepNumber = 2, Action = "ValidateCompliance", ExpectedResult = "FAILED" },
                        new ScenarioStep { StepNumber = 3, Action = "RejectPayment", ExpectedResult = "REJECTED" }
                    },
                    CreatedAt = DateTime.UtcNow
                },
                new Scenario
                {
                    ScenarioId = "BUILTIN-TIMEOUT-RECOVERY",
                    Name = "Timeout and Recovery Scenario",
                    Description = "Payment times out and recovers",
                    ScenarioType = ScenarioType.Timeout,
                    Steps = new List<ScenarioStep>
                    {
                        new ScenarioStep { StepNumber = 1, Action = "InitiatePayment", Parameters = new Dictionary<string, object> { { "rail", "SWIFT" }, { "amount", 100000m } }, ExpectedResult = "ACCEPTED" },
                        new ScenarioStep { StepNumber = 2, Action = "SimulateTimeout", Delay = TimeSpan.FromSeconds(5), ExpectedResult = "TIMEOUT" },
                        new ScenarioStep { StepNumber = 3, Action = "RetryPayment", ExpectedResult = "ACCEPTED" },
                        new ScenarioStep { StepNumber = 4, Action = "ExecutePayment", ExpectedResult = "EXECUTED" }
                    },
                    CreatedAt = DateTime.UtcNow
                },
                new Scenario
                {
                    ScenarioId = "BUILTIN-HIGH-VALUE",
                    Name = "High Value Payment with Multi-Signature",
                    Description = "High value payment requiring multiple signatures",
                    ScenarioType = ScenarioType.HappyPath,
                    Steps = new List<ScenarioStep>
                    {
                        new ScenarioStep { StepNumber = 1, Action = "InitiatePayment", Parameters = new Dictionary<string, object> { { "rail", "Fedwire" }, { "amount", 150000000m } }, ExpectedResult = "ACCEPTED" },
                        new ScenarioStep { StepNumber = 2, Action = "ValidateCompliance", ExpectedResult = "PASSED" },
                        new ScenarioStep { StepNumber = 3, Action = "RequestMultiSignature", Parameters = new Dictionary<string, object> { { "requiredSigners", 4 } }, ExpectedResult = "PENDING_SIGNATURES" },
                        new ScenarioStep { StepNumber = 4, Action = "CollectSignature", Parameters = new Dictionary<string, object> { { "signer", "BW Maiden Governor" } }, ExpectedResult = "SIGNATURE_COLLECTED" },
                        new ScenarioStep { StepNumber = 5, Action = "CollectSignature", Parameters = new Dictionary<string, object> { { "signer", "General Benjii" } }, ExpectedResult = "SIGNATURE_COLLECTED" },
                        new ScenarioStep { StepNumber = 6, Action = "CollectSignature", Parameters = new Dictionary<string, object> { { "signer", "Kore Society Sovereign DAO" } }, ExpectedResult = "SIGNATURE_COLLECTED" },
                        new ScenarioStep { StepNumber = 7, Action = "CollectSignature", Parameters = new Dictionary<string, object> { { "signer", "Notary Public" } }, ExpectedResult = "SIGNATURE_COLLECTED" },
                        new ScenarioStep { StepNumber = 8, Action = "AuthorizePayment", ExpectedResult = "AUTHORIZED" },
                        new ScenarioStep { StepNumber = 9, Action = "ExecutePayment", ExpectedResult = "EXECUTED" }
                    },
                    CreatedAt = DateTime.UtcNow
                },
                new Scenario
                {
                    ScenarioId = "BUILTIN-MULTI-RAIL",
                    Name = "Multi-Rail Payment Routing",
                    Description = "Payment routed through multiple rails",
                    ScenarioType = ScenarioType.HappyPath,
                    Steps = new List<ScenarioStep>
                    {
                        new ScenarioStep { StepNumber = 1, Action = "InitiatePayment", Parameters = new Dictionary<string, object> { { "rail", "AUTO" }, { "amount", 500000m } }, ExpectedResult = "ACCEPTED" },
                        new ScenarioStep { StepNumber = 2, Action = "DetermineOptimalRail", ExpectedResult = "SWIFT" },
                        new ScenarioStep { StepNumber = 3, Action = "ValidateCompliance", ExpectedResult = "PASSED" },
                        new ScenarioStep { StepNumber = 4, Action = "ExecutePayment", ExpectedResult = "EXECUTED" }
                    },
                    CreatedAt = DateTime.UtcNow
                }
            };

            return Task.FromResult(scenarios);
        }

        private Scenario? GetBuiltInScenario(string scenarioId)
        {
            var builtIn = GetBuiltInScenariosAsync(CancellationToken.None).Result;
            return builtIn.Find(s => s.ScenarioId == scenarioId);
        }

        private async Task<ScenarioStepResult> ExecuteStepAsync(ScenarioStep step, string sandboxId, CancellationToken ct)
        {
            var startTime = DateTime.UtcNow;

            try
            {
                await Task.Delay(0, ct);

                var success = step.Action switch
                {
                    "SimulateTimeout" => false,
                    "ValidateCompliance" when step.Parameters?.ContainsKey("sanctionedCountry") == true => false,
                    _ => true
                };

                return new ScenarioStepResult
                {
                    StepNumber = step.StepNumber,
                    Success = success,
                    ActualResult = success ? step.ExpectedResult : "FAILED",
                    Duration = DateTime.UtcNow - startTime
                };
            }
            catch (Exception ex)
            {
                return new ScenarioStepResult
                {
                    StepNumber = step.StepNumber,
                    Success = false,
                    ActualResult = "ERROR",
                    Duration = DateTime.UtcNow - startTime,
                    ErrorMessage = ex.Message
                };
            }
        }
    }
}
