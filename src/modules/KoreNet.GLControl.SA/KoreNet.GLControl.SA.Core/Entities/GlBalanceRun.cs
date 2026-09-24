using KoreNet.GLControl.SA.Core.Enums;
using KoreNet.Persistence.Postgres.Abstractions;

namespace KoreNet.GLControl.SA.Core.Entities;

public sealed class GlBalanceRun : AppendOnlyEntity
{
    public string TotalsJson { get; private set; } = "{}";
    public string ExceptionsJson { get; private set; } = "{}";
    public BalanceRunOutcome Outcome { get; private set; }
    public int ExceptionCount { get; private set; }

    private GlBalanceRun() { }

    public static GlBalanceRun Create(
        Guid tenantId, string totalsJson, string exceptionsJson,
        BalanceRunOutcome outcome, int exceptionCount, string actor = "system")
    {
        var run = new GlBalanceRun
        {
            TotalsJson = totalsJson,
            ExceptionsJson = exceptionsJson,
            Outcome = outcome,
            ExceptionCount = exceptionCount
        };
        run.SetTenant(tenantId);
        run.SetCreatedBy(actor);
        return run;
    }
}
