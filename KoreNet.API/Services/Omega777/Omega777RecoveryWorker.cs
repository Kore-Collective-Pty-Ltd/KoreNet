using KoreNet.OmegaEngine.Omega777;
using Microsoft.Extensions.Hosting;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services.Omega777;

/// <summary>
/// Omega777 recovery worker — sweeps the instruction journal for entries whose
/// transmission outcome is unresolved (Dispatching/Unknown) and resolves them
/// through the bank status enquiry. Rails whose recovery profile does not
/// support status enquiry and is not safe to replay are left for operator
/// reconciliation — the worker never retransmits on its own.
/// </summary>
public sealed class Omega777RecoveryWorker : BackgroundService
{
    private static readonly TimeSpan PollInterval = TimeSpan.FromSeconds(30);

    private readonly IInstructionJournal _journal;
    private readonly IBankStatusEnquiry _enquiry;
    private readonly Omega777ExecutionControlsOptions _options;
    private readonly ILogger<Omega777RecoveryWorker> _logger;

    public Omega777RecoveryWorker(
        IInstructionJournal journal,
        IBankStatusEnquiry enquiry,
        Omega777ExecutionControlsOptions options,
        ILogger<Omega777RecoveryWorker> logger)
    {
        _journal = journal;
        _enquiry = enquiry;
        _options = options;
        _logger = logger;
    }

    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        while (!stoppingToken.IsCancellationRequested)
        {
            try
            {
                await SweepAsync(stoppingToken);
            }
            catch (Exception ex) when (ex is not OperationCanceledException)
            {
                _logger.LogError(ex, "Omega777 recovery sweep failed");
            }

            try
            {
                await Task.Delay(PollInterval, stoppingToken);
            }
            catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested)
            {
                break;
            }
        }
    }

    private async Task SweepAsync(CancellationToken ct)
    {
        var ambiguous = await _journal.ListAmbiguousAsync(ct);
        foreach (var entry in ambiguous)
        {
            var profile = _options.RailRecoveryProfiles.FirstOrDefault(
                p => string.Equals(p.Rail, entry.Route, StringComparison.Ordinal)
                     || string.Equals(p.Rail, Omega777BankBoundary.RailFor(entry.Route), StringComparison.Ordinal));

            if (profile is null || !profile.SupportsStatusEnquiry)
            {
                _logger.LogWarning(
                    "Omega777 recovery: no status-enquiry profile for route {Route} (uetr {Uetr}); leaving for operator reconciliation",
                    entry.Route, entry.Uetr);
                continue;
            }

            var result = await _enquiry.EnquireAsync(entry.Route, entry.Uetr, entry.BankReference, ct);
            if (!result.Found || result.State is null)
            {
                continue;
            }

            entry.State = result.State.Value;
            entry.BankReference = result.BankReference ?? entry.BankReference;
            entry.LastError = result.Detail;
            entry.UpdatedAt = DateTimeOffset.UtcNow;
            await _journal.UpsertAsync(entry, ct);
            _logger.LogInformation(
                "Omega777 recovery resolved uetr {Uetr} on route {Route} to {State} via bank status enquiry",
                entry.Uetr, entry.Route, entry.State);
        }
    }
}
