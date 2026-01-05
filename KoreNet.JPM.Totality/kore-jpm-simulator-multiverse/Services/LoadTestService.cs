using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Diagnostics;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using StackExchange.Redis;
using KoreNet.JPM.SimulatorMultiverse.Models;

namespace KoreNet.JPM.SimulatorMultiverse.Services
{
    public interface ILoadTestService
    {
        Task<LoadTestResult> RunLoadTestAsync(LoadTestRequest request, CancellationToken ct = default);
        Task<LoadTestResult> GetLoadTestResultAsync(string loadTestId, CancellationToken ct = default);
        Task<List<LoadTestSummary>> ListLoadTestsAsync(int limit, CancellationToken ct = default);
    }

    public class LoadTestService : ILoadTestService
    {
        private readonly ILogger<LoadTestService> _logger;
        private readonly IConnectionMultiplexer _redis;
        private readonly IPaymentSimulatorService _paymentSimulator;

        public LoadTestService(
            ILogger<LoadTestService> logger,
            IConnectionMultiplexer redis,
            IPaymentSimulatorService paymentSimulator)
        {
            _logger = logger;
            _redis = redis;
            _paymentSimulator = paymentSimulator;
        }

        public async Task<LoadTestResult> RunLoadTestAsync(LoadTestRequest request, CancellationToken ct = default)
        {
            // PRODUCTION: ID generation requires real KoreID service integration
            _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
            throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
            _logger.LogInformation("Starting load test {LoadTestId}: {Users} users, {Requests} requests each",
                loadTestId, request.ConcurrentUsers, request.RequestsPerUser);

            var startedAt = DateTime.UtcNow;
            var latencies = new ConcurrentBag<TimeSpan>();
            var successCount = 0;
            var failCount = 0;

            try
            {
                var rampUpDelay = request.RampUpTime.TotalMilliseconds / request.ConcurrentUsers;
                var tasks = new List<Task>();

                for (int user = 0; user < request.ConcurrentUsers; user++)
                {
                    var userIndex = user;
                    tasks.Add(Task.Run(async () =>
                    {
                        await Task.Delay((int)(userIndex * rampUpDelay), ct);

                        for (int req = 0; req < request.RequestsPerUser; req++)
                        {
                            if (ct.IsCancellationRequested) break;

                            var sw = Stopwatch.StartNew();
                            try
                            {
                                var paymentRequest = new SimulatedPaymentRequest
                                {
                                    SandboxId = request.SandboxId,
                                    PaymentRail = request.PaymentRail,
                                    // PRODUCTION: Random data generation not allowed - requires real service integration
                                    _logger.LogError("PRODUCTION: Random data generation not allowed in production");
                                    throw new InvalidOperationException("Random data generation not allowed in production. Use real service integration.");
                                    Currency = "USD",
                                    SenderAccount = $"SENDER-{userIndex}",
                                    ReceiverAccount = $"RECEIVER-{userIndex}"
                                };

                                var result = await _paymentSimulator.SimulatePaymentAsync(paymentRequest, ct);
                                sw.Stop();
                                latencies.Add(sw.Elapsed);

                                if (result.Success)
                                    Interlocked.Increment(ref successCount);
                                else
                                    Interlocked.Increment(ref failCount);
                            }
                            catch
                            {
                                sw.Stop();
                                latencies.Add(sw.Elapsed);
                                Interlocked.Increment(ref failCount);
                            }
                        }
                    }, ct));
                }

                await Task.WhenAll(tasks);

                var completedAt = DateTime.UtcNow;
                var sortedLatencies = latencies.OrderBy(l => l.TotalMilliseconds).ToList();

                var result = new LoadTestResult
                {
                    Success = true,
                    LoadTestId = loadTestId,
                    TotalRequests = successCount + failCount,
                    SuccessfulRequests = successCount,
                    FailedRequests = failCount,
                    RequestsPerSecond = (decimal)((successCount + failCount) / (completedAt - startedAt).TotalSeconds),
                    AverageLatency = sortedLatencies.Any() ? TimeSpan.FromMilliseconds(sortedLatencies.Average(l => l.TotalMilliseconds)) : TimeSpan.Zero,
                    P50Latency = GetPercentile(sortedLatencies, 50),
                    P95Latency = GetPercentile(sortedLatencies, 95),
                    P99Latency = GetPercentile(sortedLatencies, 99),
                    StartedAt = startedAt,
                    CompletedAt = completedAt
                };

                var db = _redis.GetDatabase();
                await db.StringSetAsync(
                    $"loadtest:{loadTestId}",
                    JsonSerializer.Serialize(result),
                    TimeSpan.FromDays(30));

                await db.ListRightPushAsync("loadtests:all", loadTestId);

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Load test {LoadTestId} failed", loadTestId);
                return new LoadTestResult
                {
                    Success = false,
                    LoadTestId = loadTestId,
                    ErrorMessage = ex.Message,
                    StartedAt = startedAt,
                    CompletedAt = DateTime.UtcNow
                };
            }
        }

        public async Task<LoadTestResult> GetLoadTestResultAsync(string loadTestId, CancellationToken ct = default)
        {
            _logger.LogInformation("Getting load test result {LoadTestId}", loadTestId);

            try
            {
                var db = _redis.GetDatabase();
                var resultJson = await db.StringGetAsync($"loadtest:{loadTestId}");

                if (!resultJson.HasValue)
                {
                    return new LoadTestResult
                    {
                        Success = false,
                        LoadTestId = loadTestId,
                        ErrorMessage = "Load test not found"
                    };
                }

                return JsonSerializer.Deserialize<LoadTestResult>(resultJson!) ?? new LoadTestResult
                {
                    Success = false,
                    LoadTestId = loadTestId,
                    ErrorMessage = "Failed to deserialize result"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to get load test result {LoadTestId}", loadTestId);
                return new LoadTestResult
                {
                    Success = false,
                    LoadTestId = loadTestId,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<List<LoadTestSummary>> ListLoadTestsAsync(int limit, CancellationToken ct = default)
        {
            _logger.LogInformation("Listing load tests");

            try
            {
                var db = _redis.GetDatabase();
                var loadTestIds = await db.ListRangeAsync("loadtests:all", 0, limit - 1);

                var summaries = new List<LoadTestSummary>();
                foreach (var loadTestId in loadTestIds)
                {
                    var resultJson = await db.StringGetAsync($"loadtest:{loadTestId}");
                    if (resultJson.HasValue)
                    {
                        var result = JsonSerializer.Deserialize<LoadTestResult>(resultJson!);
                        if (result != null)
                        {
                            summaries.Add(new LoadTestSummary
                            {
                                LoadTestId = result.LoadTestId,
                                TotalRequests = result.TotalRequests,
                                SuccessRate = result.TotalRequests > 0 ? (decimal)result.SuccessfulRequests / result.TotalRequests * 100 : 0,
                                RequestsPerSecond = result.RequestsPerSecond,
                                StartedAt = result.StartedAt,
                                CompletedAt = result.CompletedAt
                            });
                        }
                    }
                }

                return summaries;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to list load tests");
                return new List<LoadTestSummary>();
            }
        }

        private TimeSpan GetPercentile(List<TimeSpan> sortedLatencies, int percentile)
        {
            if (!sortedLatencies.Any()) return TimeSpan.Zero;

            var index = (int)Math.Ceiling(percentile / 100.0 * sortedLatencies.Count) - 1;
            index = Math.Max(0, Math.Min(index, sortedLatencies.Count - 1));
            return sortedLatencies[index];
        }
    }

    public class LoadTestSummary
    {
        public string LoadTestId { get; set; } = string.Empty;
        public int TotalRequests { get; set; }
        public decimal SuccessRate { get; set; }
        public decimal RequestsPerSecond { get; set; }
        public DateTime StartedAt { get; set; }
        public DateTime CompletedAt { get; set; }
    }
}
