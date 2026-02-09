using Microsoft.AspNetCore.Builder;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;
using KoreNet.Forensics.Enums;
using KoreNet.Forensics.Models;
using KoreNet.Forensics.Services;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddControllers();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen(c =>
{
    c.SwaggerDoc("v1", new Microsoft.OpenApi.Models.OpenApiInfo
    {
        Title = "KoreNet Forensics API",
        Version = "7.7.7",
        Description = "Phase 4-5: Append-only forensic ledger and evidence bundle generation. Generates forensics-report.pdf, event-timeline.json, and hash-proof.txt."
    });
});

builder.Services.AddGrpc();
builder.Services.AddGrpcReflection();

builder.Services.AddHealthChecks();

builder.Services.AddSingleton<IForensicLedgerRepository, InMemoryForensicLedgerRepository>();
builder.Services.AddSingleton<IEvidenceBundleRepository, InMemoryEvidenceBundleRepository>();

builder.Services.AddSingleton<IMerkleProofService, MerkleProofService>();
builder.Services.AddSingleton<IForensicLedgerService, ForensicLedgerService>();
builder.Services.AddSingleton<IEvidenceBundleGeneratorService, EvidenceBundleGeneratorService>();

builder.Services.AddLogging(logging =>
{
    logging.AddConsole();
    logging.SetMinimumLevel(LogLevel.Information);
});

var app = builder.Build();

if (app.Environment.IsDevelopment())
{
    app.UseSwagger();
    app.UseSwaggerUI();
}

app.UseRouting();
app.UseAuthorization();

app.MapControllers();
app.MapHealthChecks("/health");
app.MapGrpcReflectionService();

app.Logger.LogInformation("KoreNet Forensics v7.7.7 starting...");
app.Logger.LogInformation("Phase 4-5: Append-only forensic ledger and evidence bundle generation");
app.Logger.LogInformation("Outputs: forensics-report.pdf, event-timeline.json, hash-proof.txt");

app.Run();

namespace KoreNet.Forensics.Services
{
    public class InMemoryForensicLedgerRepository : IForensicLedgerRepository
    {
        private readonly List<ForensicLedgerEntry> _entries = new();
        private readonly object _lock = new();

        public Task InsertEntryAsync(ForensicLedgerEntry entry, CancellationToken ct = default)
        {
            lock (_lock)
            {
                entry.Id = _entries.Count + 1;
                _entries.Add(entry);
            }
            return Task.CompletedTask;
        }

        public Task<ForensicLedgerEntry?> GetEntryByIdAsync(string entryId, CancellationToken ct = default)
        {
            lock (_lock)
            {
                return Task.FromResult(_entries.FirstOrDefault(e => e.EntryId == entryId));
            }
        }

        public Task<List<ForensicLedgerEntry>> GetEntriesForTransactionAsync(string transactionId, CancellationToken ct = default)
        {
            lock (_lock)
            {
                return Task.FromResult(_entries.Where(e => e.TransactionId == transactionId).ToList());
            }
        }

        public Task<List<ForensicLedgerEntry>> GetEntriesForVaultAsync(string vaultId, CancellationToken ct = default)
        {
            lock (_lock)
            {
                return Task.FromResult(_entries.Where(e => e.VaultId == vaultId).ToList());
            }
        }

        public Task<List<ForensicLedgerEntry>> GetEntriesForAnomalyAsync(string anomalyId, CancellationToken ct = default)
        {
            lock (_lock)
            {
                return Task.FromResult(_entries.Where(e => e.AnomalyId == anomalyId).ToList());
            }
        }

        public Task<List<ForensicLedgerEntry>> GetEntriesByTimeRangeAsync(DateTime startUtc, DateTime endUtc, CancellationToken ct = default)
        {
            lock (_lock)
            {
                return Task.FromResult(_entries.Where(e => 
                    e.RecordedAtUtc >= startUtc && e.RecordedAtUtc <= endUtc).ToList());
            }
        }

        public Task<ForensicLedgerEntry?> GetLatestEntryAsync(CancellationToken ct = default)
        {
            lock (_lock)
            {
                return Task.FromResult(_entries.OrderByDescending(e => e.RecordedAtUtc).FirstOrDefault());
            }
        }

        public Task<List<ForensicLedgerEntry>> GetAllEntriesAsync(CancellationToken ct = default)
        {
            lock (_lock)
            {
                return Task.FromResult(_entries.ToList());
            }
        }
    }

    public class InMemoryEvidenceBundleRepository : IEvidenceBundleRepository
    {
        private readonly List<EvidenceBundle> _bundles = new();
        private readonly object _lock = new();

        public Task InsertBundleAsync(EvidenceBundle bundle, CancellationToken ct = default)
        {
            lock (_lock)
            {
                bundle.Id = _bundles.Count + 1;
                _bundles.Add(bundle);
            }
            return Task.CompletedTask;
        }

        public Task UpdateBundleAsync(EvidenceBundle bundle, CancellationToken ct = default)
        {
            lock (_lock)
            {
                var index = _bundles.FindIndex(b => b.BundleId == bundle.BundleId);
                if (index >= 0)
                {
                    _bundles[index] = bundle;
                }
            }
            return Task.CompletedTask;
        }

        public Task<EvidenceBundle?> GetBundleByIdAsync(string bundleId, CancellationToken ct = default)
        {
            lock (_lock)
            {
                return Task.FromResult(_bundles.FirstOrDefault(b => b.BundleId == bundleId));
            }
        }

        public Task<List<EvidenceBundle>> GetBundlesForCaseAsync(string caseId, CancellationToken ct = default)
        {
            lock (_lock)
            {
                return Task.FromResult(_bundles.Where(b => b.CaseId == caseId).ToList());
            }
        }

        public Task<List<EvidenceBundle>> GetBundlesForAnomalyAsync(string anomalyId, CancellationToken ct = default)
        {
            lock (_lock)
            {
                return Task.FromResult(_bundles.Where(b => b.AnomalyId == anomalyId).ToList());
            }
        }
    }
}
