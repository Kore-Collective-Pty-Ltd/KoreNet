using BenchmarkDotNet.Attributes;
using BenchmarkDotNet.Running;
using KoreSettlement.Module.Services;
using KoreSettlement.Module.Protos;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using System.Collections.Concurrent;

namespace KorePerformance.Benchmarking.Benchmarks
{
    [MemoryDiagnoser]
    [ThreadingDiagnoser]
    public class SettlementPerformanceBenchmark
    {
        private IRealTimeSettlementService _settlementService = null!;
        private List<SettlementRequest> _testRequests = null!;
        private const int BATCH_SIZE = 1000;
        private const int TARGET_TPS = 47800;

        [GlobalSetup]
        public void Setup()
        {
            var loggerFactory = LoggerFactory.Create(builder => builder.AddConsole());
            var logger = loggerFactory.CreateLogger<RealTimeSettlementService>();
            
            var auditTrail = new InMemoryAuditTrail();
            var encryption = new AesEncryptionService();

            _settlementService = new RealTimeSettlementService(logger, auditTrail, encryption);

            _testRequests = GenerateTestRequests(BATCH_SIZE);
        }

        [Benchmark]
        [Arguments("BLOCKCHAIN")]
        public async Task<int> ProcessBlockchainSettlements(string rail)
        {
            var tasks = new List<Task<SettlementResponse>>();
            
            foreach (var request in _testRequests)
            {
                request.SettlementRail = rail;
                tasks.Add(_settlementService.ProcessSettlementAsync(request));
            }

            var results = await Task.WhenAll(tasks);
            return results.Count(r => r.Success);
        }

        [Benchmark]
        [Arguments("SWIFT")]
        public async Task<int> ProcessSwiftSettlements(string rail)
        {
            var tasks = new List<Task<SettlementResponse>>();
            
            foreach (var request in _testRequests)
            {
                request.SettlementRail = rail;
                tasks.Add(_settlementService.ProcessSettlementAsync(request));
            }

            var results = await Task.WhenAll(tasks);
            return results.Count(r => r.Success);
        }

        [Benchmark]
        public async Task<PerformanceMetrics> MeasureTPSCapacity()
        {
            var stopwatch = System.Diagnostics.Stopwatch.StartNew();
            var successCount = 0;
            var totalLatency = 0.0;

            var tasks = new List<Task<SettlementResponse>>();
            
            foreach (var request in _testRequests)
            {
                var taskStart = stopwatch.Elapsed;
                var task = _settlementService.ProcessSettlementAsync(request).ContinueWith(t =>
                {
                    var taskEnd = stopwatch.Elapsed;
                    var latency = (taskEnd - taskStart).TotalMilliseconds;
                    Interlocked.Add(ref totalLatency, latency);
                    if (t.Result.Success) Interlocked.Increment(ref successCount);
                    return t.Result;
                });
                tasks.Add(task);
            }

            await Task.WhenAll(tasks);
            stopwatch.Stop();

            var tps = (double)successCount / stopwatch.Elapsed.TotalSeconds;
            var avgLatency = totalLatency / successCount;

            return new PerformanceMetrics
            {
                TransactionsPerSecond = tps,
                AverageLatencyMs = avgLatency,
                TotalTransactions = successCount,
                TotalDurationSeconds = stopwatch.Elapsed.TotalSeconds
            };
        }

        [Benchmark]
        public async Task<CompliancePerformanceMetrics> MeasureComplianceProcessingTime()
        {
            var stopwatch = System.Diagnostics.Stopwatch.StartNew();
            var complianceChecks = new List<string> { "BASEL_III", "FATF", "OFAC", "AML", "KYC" };

            var request = new SettlementRequest
            {
                TransactionKoreId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                Amount = 100000,
                Currency = "USD",
                SettlementRail = "BLOCKCHAIN",
                Priority = "HIGH"
            };
            request.ComplianceChecks.AddRange(complianceChecks);

            var result = await _settlementService.ProcessSettlementAsync(request);
            stopwatch.Stop();

            return new CompliancePerformanceMetrics
            {
                ProcessingTimeMs = stopwatch.Elapsed.TotalMilliseconds,
                ChecksPerformed = complianceChecks.Count,
                Success = result.Success
            };
        }

        private List<SettlementRequest> GenerateTestRequests(int count)
        {
            var requests = new List<SettlementRequest>();
            var random = new Random(42); // Deterministic seed

            for (int i = 0; i < count; i++)
            {
                var request = new SettlementRequest
                {
                    TransactionKoreId = $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}",
                    Amount = random.Next(1000, 1000000),
                    Currency = GetRandomCurrency(random),
                    SettlementRail = "BLOCKCHAIN",
                    Priority = GetRandomPriority(random),
                    SourceAccount = $"ACC{random.Next(10000, 99999)}",
                    TargetAccount = $"ACC{random.Next(10000, 99999)}"
                };

                request.ComplianceChecks.AddRange(new[] { "OFAC", "AML", "KYC" });
                requests.Add(request);
            }

            return requests;
        }

        private string GetRandomCurrency(Random random)
        {
            var currencies = new[] { "USD", "EUR", "GBP", "ZAR", "CNY", "JPY" };
            return currencies[random.Next(currencies.Length)];
        }

        private string GetRandomPriority(Random random)
        {
            var priorities = new[] { "LOW", "NORMAL", "HIGH", "URGENT" };
            return priorities[random.Next(priorities.Length)];
        }
    }

    public class PerformanceMetrics
    {
        public double TransactionsPerSecond { get; set; }
        public double AverageLatencyMs { get; set; }
        public int TotalTransactions { get; set; }
        public double TotalDurationSeconds { get; set; }
    }

    public class CompliancePerformanceMetrics
    {
        public double ProcessingTimeMs { get; set; }
        public int ChecksPerformed { get; set; }
        public bool Success { get; set; }
    }

    internal class InMemoryAuditTrail : IAuditTrail
    {
        private readonly ConcurrentBag<string> _logs = new();

        public Task LogAsync(string eventType, object eventData)
        {
            _logs.Add($"{eventType}: {System.Text.Json.JsonSerializer.Serialize(eventData)}");
            return Task.CompletedTask;
        }

        public Task LogAsync(AuditEntry entry)
        {
            _logs.Add($"{entry.Action}: {entry.Details}");
            return Task.CompletedTask;
        }

        public Task LogSecurityEventAsync(string eventType, string userId, object details)
        {
            _logs.Add($"Security: {eventType} - User: {userId}");
            return Task.CompletedTask;
        }

        public Task LogVaultOperationAsync(string vaultId, string operation, object details)
        {
            _logs.Add($"Vault: {vaultId} - {operation}");
            return Task.CompletedTask;
        }

        public Task LogComplianceEventAsync(string complianceType, object data)
        {
            _logs.Add($"Compliance: {complianceType}");
            return Task.CompletedTask;
        }
    }

    internal class AesEncryptionService : IEncryptionService
    {
        public Task<string> EncryptAsync(string plaintext)
        {
            return Task.FromResult(Convert.ToBase64String(System.Text.Encoding.UTF8.GetBytes(plaintext)));
        }

        public Task<string> DecryptAsync(string ciphertext)
        {
            return Task.FromResult(System.Text.Encoding.UTF8.GetString(Convert.FromBase64String(ciphertext)));
        }

        public Task<bool> ValidateSignatureAsync(string signature)
        {
            return Task.FromResult(true); // Production: sync result wrapped
        }

        public Task<string> GenerateHashAsync(string data)
        {
            using var sha256 = System.Security.Cryptography.SHA256.Create();
            var hash = sha256.ComputeHash(System.Text.Encoding.UTF8.GetBytes(data));
            return Task.FromResult(Convert.ToBase64String(hash));
        }

        public Task<string> CreateMerkleRootAsync(string[] hashes)
        {
            var combined = string.Join("", hashes);
            return GenerateHashAsync(combined);
        }
    }
}
