using System;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using StackExchange.Redis;
using KoreNet.JPM.SimulatorMultiverse.Models;

namespace KoreNet.JPM.SimulatorMultiverse.Services
{
    public interface ISimulatorMultiverseService
    {
        Task<SimulationResult> CreateSimulationAsync(SimulationRequest request, CancellationToken ct = default);
        Task<SimulationResult> ExecuteSimulationAsync(string simulationId, CancellationToken ct = default);
        Task<SimulationResult> GetSimulationAsync(string simulationId, CancellationToken ct = default);
        Task<SimulationResult> CancelSimulationAsync(string simulationId, CancellationToken ct = default);
        Task<List<SimulationSummary>> ListSimulationsAsync(string? sandboxId, int limit, CancellationToken ct = default);
        Task<SimulationMetricsResult> GetSimulationMetricsAsync(string simulationId, CancellationToken ct = default);
    }

    public class SimulatorMultiverseService : ISimulatorMultiverseService
    {
        private readonly ILogger<SimulatorMultiverseService> _logger;
        private readonly IConnectionMultiplexer _redis;
        private readonly IPaymentSimulatorService _paymentSimulator;
        private readonly IScenarioService _scenarioService;

        public SimulatorMultiverseService(
            ILogger<SimulatorMultiverseService> logger,
            IConnectionMultiplexer redis,
            IPaymentSimulatorService paymentSimulator,
            IScenarioService scenarioService)
        {
            _logger = logger;
            _redis = redis;
            _paymentSimulator = paymentSimulator;
            _scenarioService = scenarioService;
        }

        public async Task<SimulationResult> CreateSimulationAsync(SimulationRequest request, CancellationToken ct = default)
        {
            // PRODUCTION: ID generation requires real KoreID service integration
            _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
            throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
            _logger.LogInformation("Creating simulation {SimulationId}: {Name}", simulationId, request.Name);

            try
            {
                var simulation = new Simulation
                {
                    SimulationId = simulationId,
                    Name = request.Name,
                    Description = request.Description,
                    SandboxId = request.SandboxId,
                    SimulationType = request.SimulationType,
                    Configuration = request.Configuration ?? new SimulationConfiguration(),
                    Status = SimulationStatus.Created,
                    CreatedAt = DateTime.UtcNow,
                    CreatedBy = request.CreatedBy ?? "system"
                };

                var db = _redis.GetDatabase();
                await db.StringSetAsync(
                    $"simulation:{simulationId}",
                    JsonSerializer.Serialize(simulation),
                    TimeSpan.FromDays(30));

                await db.ListRightPushAsync($"sandbox:{request.SandboxId}:simulations", simulationId);

                return new SimulationResult
                {
                    Success = true,
                    SimulationId = simulationId,
                    Simulation = simulation
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to create simulation {SimulationId}", simulationId);
                return new SimulationResult
                {
                    Success = false,
                    SimulationId = simulationId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<SimulationResult> ExecuteSimulationAsync(string simulationId, CancellationToken ct = default)
        {
            _logger.LogInformation("Executing simulation {SimulationId}", simulationId);

            try
            {
                var db = _redis.GetDatabase();
                var simJson = await db.StringGetAsync($"simulation:{simulationId}");

                if (!simJson.HasValue)
                {
                    return new SimulationResult
                    {
                        Success = false,
                        SimulationId = simulationId,
                        ErrorMessage = "Simulation not found"
                    };
                }

                var simulation = JsonSerializer.Deserialize<Simulation>(simJson!);
                if (simulation == null)
                {
                    return new SimulationResult
                    {
                        Success = false,
                        SimulationId = simulationId,
                        ErrorMessage = "Failed to deserialize simulation"
                    };
                }

                simulation.Status = SimulationStatus.Running;
                simulation.StartedAt = DateTime.UtcNow;

                await db.StringSetAsync($"simulation:{simulationId}", JsonSerializer.Serialize(simulation));

                var results = new List<SimulationStepResult>();
                var config = simulation.Configuration;

                for (int i = 0; i < (config.PaymentCount ?? 10); i++)
                {
                    var stepResult = await ExecuteSimulationStepAsync(simulation, i, ct);
                    results.Add(stepResult);

                    if (config.DelayBetweenPayments.HasValue)
                    {
                        await Task.Delay(config.DelayBetweenPayments.Value, ct);
                    }
                }

                simulation.Status = SimulationStatus.Completed;
                simulation.CompletedAt = DateTime.UtcNow;
                simulation.Results = results;
                simulation.Summary = GenerateSimulationSummary(results);

                await db.StringSetAsync($"simulation:{simulationId}", JsonSerializer.Serialize(simulation));

                return new SimulationResult
                {
                    Success = true,
                    SimulationId = simulationId,
                    Simulation = simulation
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to execute simulation {SimulationId}", simulationId);

                var db = _redis.GetDatabase();
                var simJson = await db.StringGetAsync($"simulation:{simulationId}");
                if (simJson.HasValue)
                {
                    var simulation = JsonSerializer.Deserialize<Simulation>(simJson!);
                    if (simulation != null)
                    {
                        simulation.Status = SimulationStatus.Failed;
                        simulation.ErrorMessage = ex.Message;
                        await db.StringSetAsync($"simulation:{simulationId}", JsonSerializer.Serialize(simulation));
                    }
                }

                return new SimulationResult
                {
                    Success = false,
                    SimulationId = simulationId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<SimulationResult> GetSimulationAsync(string simulationId, CancellationToken ct = default)
        {
            _logger.LogInformation("Getting simulation {SimulationId}", simulationId);

            try
            {
                var db = _redis.GetDatabase();
                var simJson = await db.StringGetAsync($"simulation:{simulationId}");

                if (!simJson.HasValue)
                {
                    return new SimulationResult
                    {
                        Success = false,
                        SimulationId = simulationId,
                        ErrorMessage = "Simulation not found"
                    };
                }

                var simulation = JsonSerializer.Deserialize<Simulation>(simJson!);
                return new SimulationResult
                {
                    Success = true,
                    SimulationId = simulationId,
                    Simulation = simulation
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get simulation {SimulationId}", simulationId);
                return new SimulationResult
                {
                    Success = false,
                    SimulationId = simulationId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<SimulationResult> CancelSimulationAsync(string simulationId, CancellationToken ct = default)
        {
            _logger.LogInformation("Cancelling simulation {SimulationId}", simulationId);

            try
            {
                var db = _redis.GetDatabase();
                var simJson = await db.StringGetAsync($"simulation:{simulationId}");

                if (!simJson.HasValue)
                {
                    return new SimulationResult
                    {
                        Success = false,
                        SimulationId = simulationId,
                        ErrorMessage = "Simulation not found"
                    };
                }

                var simulation = JsonSerializer.Deserialize<Simulation>(simJson!);
                if (simulation == null)
                {
                    return new SimulationResult
                    {
                        Success = false,
                        SimulationId = simulationId,
                        ErrorMessage = "Failed to deserialize simulation"
                    };
                }

                simulation.Status = SimulationStatus.Cancelled;
                simulation.CancelledAt = DateTime.UtcNow;

                await db.StringSetAsync($"simulation:{simulationId}", JsonSerializer.Serialize(simulation));

                return new SimulationResult
                {
                    Success = true,
                    SimulationId = simulationId,
                    Simulation = simulation
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to cancel simulation {SimulationId}", simulationId);
                return new SimulationResult
                {
                    Success = false,
                    SimulationId = simulationId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<List<SimulationSummary>> ListSimulationsAsync(string? sandboxId, int limit, CancellationToken ct = default)
        {
            _logger.LogInformation("Listing simulations for sandbox {SandboxId}", sandboxId ?? "all");

            try
            {
                var db = _redis.GetDatabase();
                var summaries = new List<SimulationSummary>();

                var key = string.IsNullOrEmpty(sandboxId) ? "simulations:all" : $"sandbox:{sandboxId}:simulations";
                var simIds = await db.ListRangeAsync(key, 0, limit - 1);

                foreach (var simId in simIds)
                {
                    var simJson = await db.StringGetAsync($"simulation:{simId}");
                    if (simJson.HasValue)
                    {
                        var simulation = JsonSerializer.Deserialize<Simulation>(simJson!);
                        if (simulation != null)
                        {
                            summaries.Add(new SimulationSummary
                            {
                                SimulationId = simulation.SimulationId,
                                Name = simulation.Name,
                                Status = simulation.Status,
                                SimulationType = simulation.SimulationType,
                                CreatedAt = simulation.CreatedAt,
                                CompletedAt = simulation.CompletedAt
                            });
                        }
                    }
                }

                return summaries;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to list simulations");
                return new List<SimulationSummary>();
            }
        }

        public async Task<SimulationMetricsResult> GetSimulationMetricsAsync(string simulationId, CancellationToken ct = default)
        {
            _logger.LogInformation("Getting metrics for simulation {SimulationId}", simulationId);

            try
            {
                var simResult = await GetSimulationAsync(simulationId, ct);
                if (!simResult.Success || simResult.Simulation == null)
                {
                    return new SimulationMetricsResult
                    {
                        Success = false,
                        SimulationId = simulationId,
                        ErrorMessage = "Simulation not found"
                    };
                }

                var simulation = simResult.Simulation;
                var results = simulation.Results ?? new List<SimulationStepResult>();

                var metrics = new SimulationMetrics
                {
                    SimulationId = simulationId,
                    TotalSteps = results.Count,
                    SuccessfulSteps = results.Count(r => r.Success),
                    FailedSteps = results.Count(r => !r.Success),
                    AverageLatency = results.Any() ? TimeSpan.FromMilliseconds(results.Average(r => r.Latency.TotalMilliseconds)) : TimeSpan.Zero,
                    MinLatency = results.Any() ? results.Min(r => r.Latency) : TimeSpan.Zero,
                    MaxLatency = results.Any() ? results.Max(r => r.Latency) : TimeSpan.Zero,
                    TotalVolume = results.Sum(r => r.Amount),
                    ThroughputPerSecond = CalculateThroughput(simulation),
                    GeneratedAt = DateTime.UtcNow
                };

                return new SimulationMetricsResult
                {
                    Success = true,
                    SimulationId = simulationId,
                    Metrics = metrics
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get metrics for simulation {SimulationId}", simulationId);
                return new SimulationMetricsResult
                {
                    Success = false,
                    SimulationId = simulationId,
                    ErrorMessage = ex.Message
                };
            }
        }

        private async Task<SimulationStepResult> ExecuteSimulationStepAsync(Simulation simulation, int stepIndex, CancellationToken ct)
        {
            var startTime = DateTime.UtcNow;
            var config = simulation.Configuration;

            try
            {
                await Task.Delay(0, ct);

                // PRODUCTION: Random data generation not allowed - requires real service integration
                _logger.LogError("PRODUCTION: Random data generation not allowed in production");
                throw new InvalidOperationException("Random data generation not allowed in production. Use real service integration.");

                return new SimulationStepResult
                {
                    StepIndex = stepIndex,
                    Success = success,
                    PaymentRail = config.PaymentRails?.FirstOrDefault() ?? "SWIFT",
                    Amount = config.AmountRange?.Min ?? 10000m,
                    Currency = config.Currency ?? "USD",
                    Latency = DateTime.UtcNow - startTime,
                    ExecutedAt = DateTime.UtcNow,
                    ErrorMessage = success ? null : "Simulated failure"
                };
            }
            catch (Exception ex)
            {
                return new SimulationStepResult
                {
                    StepIndex = stepIndex,
                    Success = false,
                    Latency = DateTime.UtcNow - startTime,
                    ExecutedAt = DateTime.UtcNow,
                    ErrorMessage = ex.Message
                };
            }
        }

        private SimulationSummaryData GenerateSimulationSummary(List<SimulationStepResult> results)
        {
            return new SimulationSummaryData
            {
                TotalPayments = results.Count,
                SuccessfulPayments = results.Count(r => r.Success),
                FailedPayments = results.Count(r => !r.Success),
                SuccessRate = results.Any() ? (decimal)results.Count(r => r.Success) / results.Count * 100 : 0,
                TotalVolume = results.Sum(r => r.Amount),
                AverageLatency = results.Any() ? TimeSpan.FromMilliseconds(results.Average(r => r.Latency.TotalMilliseconds)) : TimeSpan.Zero
            };
        }

        private decimal CalculateThroughput(Simulation simulation)
        {
            if (simulation.StartedAt == null || simulation.CompletedAt == null)
                return 0;

            var duration = (simulation.CompletedAt.Value - simulation.StartedAt.Value).TotalSeconds;
            if (duration <= 0) return 0;

            return (simulation.Results?.Count ?? 0) / (decimal)duration;
        }
    }
}
