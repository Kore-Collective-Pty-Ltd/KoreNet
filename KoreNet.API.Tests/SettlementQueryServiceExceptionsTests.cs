using System;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using KoreNet.API.Services.Settlement;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.API.Tests;

/// <summary>
/// Regression tests for the settlement exceptions metric: rows with
/// reconciled_at set are resolved and must not keep counting as exceptions
/// even when last_error / retry_count residue remains.
/// </summary>
public sealed class SettlementQueryServiceExceptionsTests : IDisposable
{
    private readonly FabricDbContext _context;
    private readonly SettlementQueryService _sut;

    public SettlementQueryServiceExceptionsTests()
    {
        var options = new DbContextOptionsBuilder<FabricDbContext>()
            .UseInMemoryDatabase(Guid.NewGuid().ToString("N"))
            .Options;

        _context = new FabricDbContext(options);
        _sut = new SettlementQueryService(_context, NullLogger<SettlementQueryService>.Instance);
    }

    public void Dispose() => _context.Dispose();

    private SettlementTransactionEntity AddRow(
        string paymentId,
        string? lastError = null,
        int retryCount = 0,
        DateTime? reconciledAt = null)
    {
        var row = new SettlementTransactionEntity
        {
            Id = Guid.NewGuid(),
            PaymentId = paymentId,
            Status = "SETTLED_CONFIRMED",
            GlPosted = true,
            Amount = 100m,
            Currency = "USD",
            CreatedAt = DateTime.UtcNow.AddHours(-1),
            LastError = lastError,
            RetryCount = retryCount,
            ReconciledAt = reconciledAt
        };
        _context.SettlementTransactions.Add(row);
        _context.SaveChanges();
        return row;
    }

    private static async Task<int> TotalExceptionsAsync(SettlementQueryService sut)
    {
        var result = await sut.GetExceptionsAsync("all");
        return (int)result.GetType().GetProperty("totalExceptions")!.GetValue(result)!;
    }

    [Fact]
    public async Task GetExceptionsAsync_UnreconciledErrorRows_CountAsExceptions()
    {
        AddRow("pay-open-error", lastError: "pacs.002 RJCT");
        AddRow("pay-open-retry", retryCount: 3);
        AddRow("pay-clean");

        Assert.Equal(2, await TotalExceptionsAsync(_sut));
    }

    [Fact]
    public async Task GetExceptionsAsync_ReconciledRows_WithErrorResidue_AreExcluded()
    {
        AddRow("pay-reconciled-error", lastError: "CORRECTING-ENTRY mismatch", reconciledAt: DateTime.UtcNow);
        AddRow("pay-reconciled-retry", retryCount: 2, reconciledAt: DateTime.UtcNow);
        AddRow("pay-open-error", lastError: "still failing");

        Assert.Equal(1, await TotalExceptionsAsync(_sut));
    }

    [Fact]
    public async Task GetExceptionsAsync_AllReconciledErrors_ReturnsZero()
    {
        AddRow("pay-1", lastError: "resolved error A", reconciledAt: DateTime.UtcNow);
        AddRow("pay-2", lastError: "resolved error B", reconciledAt: DateTime.UtcNow);

        Assert.Equal(0, await TotalExceptionsAsync(_sut));
    }
}
