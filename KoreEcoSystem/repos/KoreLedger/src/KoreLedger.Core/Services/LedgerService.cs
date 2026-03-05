using System.Collections.Concurrent;
using KoreLedger.Core.Models;
using Microsoft.Extensions.Logging;

namespace KoreLedger.Core.Services;

/// <summary>Ledger parity, credit line, and exposure management.</summary>
public sealed class LedgerService : IDisposable
{
    private readonly ConcurrentDictionary<string, List<LedgerEntry>> _accounts = new();
    private readonly ConcurrentDictionary<string, SemaphoreSlim> _accountLocks = new();
    private readonly ConcurrentDictionary<string, decimal> _creditLimits = new();
    private readonly ILogger<LedgerService> _logger;

    public LedgerService(ILogger<LedgerService> logger) => _logger = logger;

    public LedgerEntry PostEntry(string accountId, string transactionId, string entryType, decimal amount, string currency, string? narrative = null)
    {
        var sem = _accountLocks.GetOrAdd(accountId, _ => new SemaphoreSlim(1, 1));
        sem.Wait();
        try
        {
            var entries = _accounts.GetOrAdd(accountId, _ => new List<LedgerEntry>());
            var entry = new LedgerEntry
            {
                EntryId = Guid.NewGuid().ToString("N"),
                AccountId = accountId,
                TransactionId = transactionId,
                EntryType = entryType,
                Amount = amount,
                Currency = currency,
                Status = "Posted",
                Narrative = narrative
            };
            entries.Add(entry);
            _logger.LogInformation("Posted {EntryType} entry {EntryId} for account {AccountId}: {Amount} {Currency}",
                entryType, entry.EntryId, accountId, amount, currency);
            return entry;
        }
        finally
        {
            sem.Release();
        }
    }

    public decimal GetAccountBalance(string accountId)
    {
        var sem = _accountLocks.GetOrAdd(accountId, _ => new SemaphoreSlim(1, 1));
        sem.Wait();
        try
        {
            if (!_accounts.TryGetValue(accountId, out var entries)) return 0m;
            return entries.Where(e => e.Status == "Posted").Sum(e => e.Amount);
        }
        finally
        {
            sem.Release();
        }
    }

    public CreditLineResult CheckCreditLine(string institutionId)
    {
        var limit = _creditLimits.GetOrAdd(institutionId, _ => 0m);
        var utilization = GetAccountBalance($"CL-{institutionId}");
        return new CreditLineResult
        {
            InstitutionId = institutionId,
            CreditLimit = limit,
            CurrentUtilization = Math.Abs(utilization),
            Status = limit == 0 ? "NotConfigured" : Math.Abs(utilization) >= limit ? "Exhausted" : "Available"
        };
    }

    public void SetCreditLimit(string institutionId, decimal limit)
    {
        _creditLimits[institutionId] = limit;
        _logger.LogInformation("Credit limit for {Institution} set to {Limit}", institutionId, limit);
    }

    public ExposureResult CalculateExposure(string institutionId, string counterpartyId, decimal collateralHeld)
    {
        var grossExposure = Math.Abs(GetAccountBalance($"EXP-{institutionId}-{counterpartyId}"));
        var netExposure = Math.Max(0, grossExposure - collateralHeld);
        return new ExposureResult
        {
            InstitutionId = institutionId,
            CounterpartyId = counterpartyId,
            GrossExposure = grossExposure,
            NetExposure = netExposure,
            CollateralHeld = collateralHeld,
            RiskRating = netExposure > 10_000_000 ? "High" : netExposure > 1_000_000 ? "Medium" : "Low"
        };
    }

    public IReadOnlyList<LedgerEntry> GetAccountEntries(string accountId)
    {
        var sem = _accountLocks.GetOrAdd(accountId, _ => new SemaphoreSlim(1, 1));
        sem.Wait();
        try
        {
            if (!_accounts.TryGetValue(accountId, out var entries)) return Array.Empty<LedgerEntry>();
            return entries.ToList();
        }
        finally
        {
            sem.Release();
        }
    }

    public void Dispose()
    {
        foreach (var sem in _accountLocks.Values)
            sem.Dispose();
        _accountLocks.Clear();
    }
}
