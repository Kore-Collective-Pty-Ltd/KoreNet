using BenchmarkDotNet.Attributes;
using BenchmarkDotNet.Running;
using KoreSettlement.Module.Services;
using KoreSettlement.Module.Protos;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Configuration;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using Common.Fabric.Services;
using System.Collections.Concurrent;
using System.Net.Http;
using SettlementRequest = KoreSettlement.Module.Protos.SettlementRequest;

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

            var httpClientFactory = new StubHttpClientFactory();
            var configuration = new ConfigurationBuilder().Build();
            var koreIdService = new StubKoreIdService();
            _settlementService = new RealTimeSettlementService(logger, auditTrail, encryption, httpClientFactory, configuration, koreIdService);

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
            var totalLatencyTicks = 0L;

            var tasks = new List<Task<SettlementResponse>>();
            
            foreach (var request in _testRequests)
            {
                var taskStartTicks = stopwatch.Elapsed.Ticks;
                var task = _settlementService.ProcessSettlementAsync(request).ContinueWith(t =>
                {
                    var taskEndTicks = stopwatch.Elapsed.Ticks;
                    Interlocked.Add(ref totalLatencyTicks, taskEndTicks - taskStartTicks);
                    if (t.Result.Success) Interlocked.Increment(ref successCount);
                    return t.Result;
                });
                tasks.Add(task);
            }

            await Task.WhenAll(tasks);
            stopwatch.Stop();

            var tps = (double)successCount / stopwatch.Elapsed.TotalSeconds;
            var avgLatency = successCount > 0
                ? TimeSpan.FromTicks(totalLatencyTicks / successCount).TotalMilliseconds
                : 0.0;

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
                SettlementRail = "BLOCKCHAIN",
                Priority = "HIGH"
            };
            request.ComplianceChecks.AddRange(complianceChecks.Select(c => new ComplianceCheck { CheckType = c }));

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
                    SettlementRail = "BLOCKCHAIN",
                    Priority = GetRandomPriority(random),
                    SourceAccount = $"ACC{random.Next(10000, 99999)}",
                    DestinationAccount = $"ACC{random.Next(10000, 99999)}"
                };

                request.ComplianceChecks.AddRange(new[] { "OFAC", "AML", "KYC" }.Select(c => new ComplianceCheck { CheckType = c }));
                requests.Add(request);
            }

            return requests;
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

    internal class StubHttpClientFactory : IHttpClientFactory
    {
        public HttpClient CreateClient(string name) => new HttpClient();
    }

    internal class StubKoreIdService : IKoreIdService
    {
        public string GenerateKoreId(KoreIdType type) => Guid.NewGuid().ToString("N");
        public bool ValidateKoreId(string koreId) => true;
        public Task<KoreIdAsyncValidationResult> ValidateKoreIdAsync(string koreId, CancellationToken ct = default) => Task.FromResult(new KoreIdAsyncValidationResult { IsValid = true });
        public KoreIdType GetKoreIdType(string koreId) => KoreIdType.Transaction;
        public string GenerateTransactionKoreId() => Guid.NewGuid().ToString("N");
        public string GenerateEntityKoreId() => Guid.NewGuid().ToString("N");
        public string GenerateVaultKoreId() => Guid.NewGuid().ToString("N");
        public string GenerateSpecialKoreId(string specialType, string suffix) => Guid.NewGuid().ToString("N");
        public string GenerateCertificateKoreId() => Guid.NewGuid().ToString("N");
        public string GenerateDisplayId(string koreId) => koreId;
        public string FormatKoreIdForDisplay(string koreId) => koreId;
        public bool IsValidKoreIdFormat(string koreId) => true;
        public string ExtractTimestampFromKoreId(string koreId) => DateTime.UtcNow.ToString("o");
        public string GenerateKoreIdWithCustomPrefix(string prefix) => $"{prefix}{Guid.NewGuid():N}";
        public bool IsKoreIdExpired(string koreId, TimeSpan maxAge) => false;
        public string GenerateCardKoreId() => Guid.NewGuid().ToString("N");
        public string GeneratePairingKoreId() => Guid.NewGuid().ToString("N");
        public string GenerateSettlementKoreId() => Guid.NewGuid().ToString("N");
        public string GenerateRegistrationKoreId() => Guid.NewGuid().ToString("N");
        public string GenerateSyncKoreId() => Guid.NewGuid().ToString("N");
        public string GenerateBroadcastKoreId() => Guid.NewGuid().ToString("N");
        public bool ValidatePdfSpecificationFormat(string koreId) => true;
        public string GeneratePdfSpecificationKoreId(string idType, string currency) => Guid.NewGuid().ToString("N");
        public string FormatKoreIdForSwiftReference(string koreId) => koreId;
        public KoreIdValidationDetails ValidateWithDetails(string koreId) => new KoreIdValidationDetails { IsValid = true };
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
