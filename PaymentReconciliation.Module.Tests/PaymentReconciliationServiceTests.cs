using Common.Fabric.Logging;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Logging.Abstractions;
using PaymentReconciliation.Module.Services;
using ReconciliationService = PaymentReconciliation.Module.Services.PaymentReconciliationService;

namespace PaymentReconciliation.Module.Tests;

public sealed class PaymentReconciliationServiceTests
{
    private readonly ReconciliationService _service = new(
        NullLogger<ReconciliationService>.Instance,
        new StubStructuredLogger(),
        new StubBackendReadiness());

    [Fact]
    public async Task Health_reflects_backend_unavailability()
    {
        var result = await _service.GetHealthAsync();

        Assert.False(result.IsHealthy);
    }

    [Fact]
    public async Task Reconciliation_results_are_explicitly_unavailable()
    {
        var payment = await _service.ReconcilePaymentAsync(new("payment", "source", "target"));
        var batch = await _service.ReconcileBatchAsync(new(["payment"], "source", "target"));
        var status = await _service.GetReconciliationStatusAsync("reconciliation");
        var account = await _service.ReconcileAccountAsync(new("account", DateTime.UtcNow, "daily"));
        var settlement = await _service.ReconcileSettlementAsync(new("settlement", "rtgs", DateTime.UtcNow));

        Assert.False(payment.Success);
        Assert.Equal("Unavailable", payment.Status);
        Assert.Equal(DateTime.MinValue, payment.CompletedAt);
        Assert.False(batch.Success);
        Assert.Equal("Unavailable", batch.Status);
        Assert.Equal("Unavailable", status.Status);
        Assert.Null(status.CompletedAt);
        Assert.Equal("Unavailable", account.Status);
        Assert.Equal("Unavailable", settlement.Status);
    }

    [Fact]
    public async Task Matching_and_comparison_results_do_not_claim_success()
    {
        var statement = await _service.MatchBankStatementAsync(
            new("account", Array.Empty<byte>(), "camt.053", DateTime.UtcNow));
        var ledger = await _service.MatchLedgerEntriesAsync(
            new("account", DateTime.UtcNow.AddDays(-1), DateTime.UtcNow, "ledger"));
        var balances = await _service.CompareBalancesAsync(
            new("account", DateTime.UtcNow, ["ledger", "bank"]));
        var automatic = await _service.RunAutoReconciliationAsync(
            new("account", DateTime.UtcNow.AddDays(-1), DateTime.UtcNow));

        Assert.False(statement.Success);
        Assert.False(ledger.Success);
        Assert.False(balances.IsReconciled);
        Assert.False(automatic.Success);
    }

    [Fact]
    public async Task Mutation_acknowledgements_return_false()
    {
        Assert.False(await _service.EscalateDiscrepancyAsync("discrepancy", new("reason", "ops", 1)));
        Assert.False(await _service.UpdateDiscrepancyRuleAsync("rule", new()));
        Assert.False(await _service.ManualMatchAsync(new("source", "target", "operator")));
        Assert.False(await _service.ConfirmSettlementAsync("settlement", new("operator")));
        Assert.False(await _service.UpdateScheduleAsync("schedule", new()));
        Assert.False(await _service.TriggerScheduledReconciliationAsync("schedule"));

        var resolution = await _service.ResolveDiscrepancyAsync(
            new("discrepancy", "review", "operator"));
        Assert.False(resolution.Success);
        Assert.Equal("Unavailable", resolution.Status);
    }

    [Fact]
    public async Task Read_contracts_without_failure_fields_throw_unavailable()
    {
        await Assert.ThrowsAsync<PaymentReconciliationUnavailableException>(
            () => _service.GetReconciliationHistoryAsync(new()));
        await Assert.ThrowsAsync<PaymentReconciliationUnavailableException>(
            () => _service.GetDiscrepanciesAsync(new()));
        await Assert.ThrowsAsync<PaymentReconciliationUnavailableException>(
            () => _service.GetDiscrepancyRulesAsync());
        await Assert.ThrowsAsync<PaymentReconciliationUnavailableException>(
            () => _service.GetUnmatchedItemsAsync("account"));
        await Assert.ThrowsAsync<PaymentReconciliationUnavailableException>(
            () => _service.GetAccountBalancesAsync("account"));
        await Assert.ThrowsAsync<PaymentReconciliationUnavailableException>(
            () => _service.GetSettlementDiscrepanciesAsync("settlement"));
        await Assert.ThrowsAsync<PaymentReconciliationUnavailableException>(
            () => _service.GenerateReportAsync(new("summary", DateTime.UtcNow.AddDays(-1), DateTime.UtcNow)));
        await Assert.ThrowsAsync<PaymentReconciliationUnavailableException>(
            () => _service.ExportReconciliationAsync(new("reconciliation", "json")));
        await Assert.ThrowsAsync<PaymentReconciliationUnavailableException>(
            () => _service.GetMetricsAsync(new(DateTime.UtcNow.AddDays(-1), DateTime.UtcNow)));
        await Assert.ThrowsAsync<PaymentReconciliationUnavailableException>(
            () => _service.GetSchedulesAsync());
    }

    private sealed class StubStructuredLogger : IStructuredLogger
    {
        public Task LogAsync(string message, object? data = null, LogLevel logLevel = LogLevel.Information)
            => Task.CompletedTask;

        public Task LogInformationAsync(string message, object? data = null)
            => Task.CompletedTask;

        public Task LogWarningAsync(string message, object? data = null)
            => Task.CompletedTask;

        public Task LogErrorAsync(string message, Exception? exception = null, object? data = null)
            => Task.CompletedTask;

        public Task LogDebugAsync(string message, object? data = null)
            => Task.CompletedTask;

        public Task LogCriticalAsync(string message, Exception? exception = null, object? data = null)
            => Task.CompletedTask;
    }

    private sealed class StubBackendReadiness : IPaymentReconciliationBackendReadiness
    {
        public Task<BackendReadinessResult> CheckAsync(CancellationToken cancellationToken = default)
            => Task.FromResult(new BackendReadinessResult(false, "unavailable"));
    }
}