using KoreNet.API.Models;
using KoreNet.OmegaEngine.Omega777;

namespace KoreNet.API.Services.Omega777;

/// <summary>
/// OmegaEternal status enquiry for the H2H/ISO 20022 routes, using each bank's
/// authenticated status-polling API (pain.002 / pacs.002). Classification is
/// conservative: a rejection anywhere is Rejected; any acceptance code proves
/// the bank holds the instruction; no status at all is Unavailable — silence is
/// never treated as "not received", so it can never license a retransmission.
/// </summary>
public sealed class H2HBankStatusEnquiry(
    IFnbApiService fnb,
    ICapitecH2HApiService capitec,
    IStandardBankApiService standardBank) : IBankStatusEnquiry
{
    private static readonly HashSet<string> AcceptanceCodes =
        new(StringComparer.OrdinalIgnoreCase) { "ACTC", "ACCP", "ACSP", "ACSC", "ACCC", "ACWC" };

    public async Task<BankStatusEnquiryResult> EnquireAsync(InstructionJournalEntry entry, CancellationToken ct = default)
    {
        var uetr = entry.Instruction.Uetr ?? entry.InstructionId;
        IEnumerable<(string MessageType, string? Group, string? Transaction)> statuses = entry.Instruction.RouteId switch
        {
            Omega777BankBoundary.FnbRoute =>
                (await fnb.PollCrossBorderStatusesAsync(uetr, entry.BankReference, ct))
                    .Select(a => (a.MessageType, a.GroupStatus, a.TransactionStatus)),
            Omega777BankBoundary.CapitecRoute =>
                (await capitec.PollH2HStatusesAsync(uetr, entry.BankReference, CapitecRail.H2H, ct))
                    .Select(a => (a.MessageType, a.GroupStatus, a.TransactionStatus)),
            Omega777BankBoundary.StandardBankRoute =>
                (await standardBank.PollH2HStatusesAsync(uetr, entry.BankReference, StandardBankRail.H2H, ct))
                    .Select(a => (a.MessageType, a.GroupStatus, a.TransactionStatus)),
            _ => [],
        };
        return Classify(statuses.ToList(), entry.BankReference, $"status-poll:{entry.Instruction.RouteId}:{uetr}");
    }

    public static BankStatusEnquiryResult Classify(
        IReadOnlyList<(string MessageType, string? Group, string? Transaction)> statuses,
        string? bankReference,
        string evidenceRef)
    {
        bool Has(Func<string?, bool> match) => statuses.Any(s => match(s.Group) || match(s.Transaction));

        if (Has(code => string.Equals(code, "RJCT", StringComparison.OrdinalIgnoreCase)))
            return new BankStatusEnquiryResult(BankStatusEnquiryOutcome.Rejected, bankReference, true, evidenceRef);
        if (Has(code => code is not null && AcceptanceCodes.Contains(code)))
            return new BankStatusEnquiryResult(BankStatusEnquiryOutcome.Accepted, bankReference, true, evidenceRef);
        return new BankStatusEnquiryResult(BankStatusEnquiryOutcome.Unavailable, bankReference, false, evidenceRef);
    }
}

/// <summary>
/// Singleton-safe adapter: the bank API services are scoped, while the
/// dispatcher is a singleton, so each enquiry resolves them in its own scope.
/// </summary>
public sealed class ScopedBankStatusEnquiry(IServiceScopeFactory scopes) : IBankStatusEnquiry
{
    public async Task<BankStatusEnquiryResult> EnquireAsync(InstructionJournalEntry entry, CancellationToken ct = default)
    {
        await using var scope = scopes.CreateAsyncScope();
        return await scope.ServiceProvider.GetRequiredService<H2HBankStatusEnquiry>().EnquireAsync(entry, ct);
    }
}

/// <summary>
/// Runs OmegaEternal recovery on an interval: instructions interrupted
/// mid-dispatch become PendingReconciliation and are resolved only from bank
/// evidence. Failures are logged with the payment error topic and retried on
/// the next cycle; the worker never retransmits by itself.
/// </summary>
public sealed class Omega777RecoveryWorker(
    RecoverableInstructionDispatcher dispatcher,
    IConfiguration configuration,
    ILogger<Omega777RecoveryWorker> logger) : BackgroundService
{
    protected override async Task ExecuteAsync(CancellationToken stoppingToken)
    {
        var seconds = int.TryParse(configuration["Omega777:RecoveryIntervalSeconds"], out var s) && s > 0 ? s : 300;
        using var timer = new PeriodicTimer(TimeSpan.FromSeconds(seconds));
        do
        {
            try
            {
                var results = await dispatcher.RecoverAsync(stoppingToken);
                foreach (var r in results)
                {
                    logger.LogInformation(
                        "omega777.recovery instructionId={InstructionId} outcome={Outcome} state={State}",
                        r.Entry.InstructionId, r.Outcome, r.Entry.State);
                }
            }
            catch (OperationCanceledException) when (stoppingToken.IsCancellationRequested)
            {
                return;
            }
            catch (Exception ex)
            {
                logger.LogError(ex, "HIGH omega777.recovery cycle failed errorTopic={ErrorTopic}", "korenet-payment-errors");
            }
        }
        while (await timer.WaitForNextTickAsync(stoppingToken));
    }
}
