using System.Runtime.CompilerServices;
using Microsoft.Extensions.Logging;
using OmniView.Core.Models;

namespace OmniView.Core.Services;

/// <summary>
/// In-memory implementation of IKoreTransactionDataSource for testing and local development.
/// Can be seeded with sample transactions for demonstration purposes.
/// </summary>
public sealed class InMemoryKoreTransactionDataSource : IKoreTransactionDataSource
{
    private readonly List<KoreTransaction> _transactions = new();
    private readonly ILogger<InMemoryKoreTransactionDataSource>? _logger;
    private readonly object _lock = new();

    public InMemoryKoreTransactionDataSource(ILogger<InMemoryKoreTransactionDataSource>? logger = null)
    {
        _logger = logger;
        _logger?.LogInformation("InMemoryKoreTransactionDataSource initialized");
    }

    /// <summary>
    /// Seeds the data source with sample transactions for testing.
    /// </summary>
    public void SeedSampleData()
    {
        lock (_lock)
        {
            if (_transactions.Count > 0)
            {
                return; // Already seeded
            }

            var currencies = new[] { "USD", "EUR", "ZAR", "GBP" };
            var banks = new[] { "Investec", "HSBC", "Citibank", "FNB", "ABSA", "Standard Bank" };
            var statuses = new[] { "Completed", "Pending", "Processing", "Settled" };

            for (int i = 0; i < 100; i++)
            {
                var tx = new KoreTransaction
                {
                    Id = Guid.NewGuid(),
                    KoreId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{i:D6}",
                    VaultId = $"VAULT-{(i % 10):D3}",
                    BankAccountNumber = $"{1000000000 + i}",
                    BankName = banks[i % banks.Length],
                    BankSwift = $"SWIFT{i % 100:D3}XX",
                    BeneficiaryName = $"Beneficiary {i}",
                    BeneficiaryAccount = $"{2000000000 + i}",
                    BeneficiaryBank = banks[(i + 1) % banks.Length],
                    BeneficiaryBankSwift = $"SWIFT{(i + 1) % 100:D3}XX",
                    Amount = (i + 1) * 1000m,
                    Currency = currencies[i % currencies.Length],
                    Direction = i % 2 == 0 ? "Out" : "In",
                    Status = statuses[i % statuses.Length],
                    Uetr = Guid.NewGuid().ToString(),
                    PaymentId = $"PAY-{i:D8}",
                    SettlementReference = $"SETTLE-{i:D8}",
                    CreatedAtUtc = DateTime.UtcNow.AddDays(-i),
                    ValueDate = DateTime.UtcNow.AddDays(-i + 1),
                    SourceSystem = "KoreNet",
                    TransactionType = "Settlement",
                    Description = $"Sample transaction {i}",
                    GlPosted = i % 3 == 0
                };

                _transactions.Add(tx);
            }

            _logger?.LogInformation("Seeded {Count} sample transactions", _transactions.Count);
        }
    }

    /// <summary>
    /// Adds a transaction to the data source.
    /// </summary>
    public void AddTransaction(KoreTransaction transaction)
    {
        lock (_lock)
        {
            _transactions.Add(transaction);
        }
    }

    /// <summary>
    /// Adds multiple transactions to the data source.
    /// </summary>
    public void AddTransactions(IEnumerable<KoreTransaction> transactions)
    {
        lock (_lock)
        {
            _transactions.AddRange(transactions);
        }
    }

    public Task<KoreTransaction?> GetByIdAsync(Guid transactionId, CancellationToken ct = default)
    {
        lock (_lock)
        {
            var tx = _transactions.FirstOrDefault(t => t.Id == transactionId);
            return Task.FromResult(tx);
        }
    }

    public Task<IReadOnlyList<KoreTransaction>> GetByIdsAsync(IEnumerable<Guid> transactionIds, CancellationToken ct = default)
    {
        var ids = transactionIds.ToHashSet();
        lock (_lock)
        {
            var txs = _transactions.Where(t => ids.Contains(t.Id)).ToList();
            return Task.FromResult<IReadOnlyList<KoreTransaction>>(txs.AsReadOnly());
        }
    }

    public Task<IReadOnlyList<KoreTransaction>> GetPageAsync(int skip, int take, CancellationToken ct = default)
    {
        lock (_lock)
        {
            var txs = _transactions
                .OrderByDescending(t => t.CreatedAtUtc)
                .Skip(skip)
                .Take(take)
                .ToList();
            return Task.FromResult<IReadOnlyList<KoreTransaction>>(txs.AsReadOnly());
        }
    }

    public Task<int> GetCountAsync(CancellationToken ct = default)
    {
        lock (_lock)
        {
            return Task.FromResult(_transactions.Count);
        }
    }

    public async IAsyncEnumerable<IReadOnlyList<KoreTransaction>> StreamAllAsync(
        int batchSize,
        [EnumeratorCancellation] CancellationToken ct = default)
    {
        var skip = 0;
        var hasMore = true;

        while (hasMore && !ct.IsCancellationRequested)
        {
            var batch = await GetPageAsync(skip, batchSize, ct);

            if (batch.Count == 0)
            {
                hasMore = false;
            }
            else
            {
                yield return batch;
                skip += batch.Count;

                if (batch.Count < batchSize)
                {
                    hasMore = false;
                }
            }
        }
    }
}
