using Microsoft.Extensions.Logging;

namespace KoreLedger.Core;

public sealed class ParityEngine
{
    private readonly ILogger<ParityEngine> _logger;
    public ParityEngine(ILogger<ParityEngine> logger) => _logger = logger;

    public ParityResult CheckCoreLedgerParity(decimal coreBalance, decimal glBalance) => new()
    {
        CheckType = "Core_vs_GL", CoreValue = coreBalance, CompareValue = glBalance,
        Drift = Math.Abs(coreBalance - glBalance), InParity = coreBalance == glBalance
    };

    public ParityResult CheckGLNostroParity(decimal glBalance, decimal nostroBalance) => new()
    {
        CheckType = "GL_vs_Nostro", CoreValue = glBalance, CompareValue = nostroBalance,
        Drift = Math.Abs(glBalance - nostroBalance), InParity = glBalance == nostroBalance
    };

    public SuspenseResult DetectSuspense(decimal suspenseBalance) => new()
    {
        SuspenseBalance = suspenseBalance, HasSuspense = suspenseBalance != 0,
        Severity = Math.Abs(suspenseBalance) > 1_000_000 ? "Critical" : suspenseBalance != 0 ? "Warning" : "Clear"
    };
}

public sealed record ParityResult
{
    public required string CheckType { get; init; }
    public decimal CoreValue { get; init; }
    public decimal CompareValue { get; init; }
    public decimal Drift { get; init; }
    public bool InParity { get; init; }
}

public sealed record SuspenseResult
{
    public decimal SuspenseBalance { get; init; }
    public bool HasSuspense { get; init; }
    public required string Severity { get; init; }
}
