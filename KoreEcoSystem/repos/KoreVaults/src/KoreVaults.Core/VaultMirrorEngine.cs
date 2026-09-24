using Microsoft.Extensions.Logging;

namespace KoreVaults.Core;

public sealed class VaultMirrorEngine
{
    private readonly ILogger<VaultMirrorEngine> _logger;
    public VaultMirrorEngine(ILogger<VaultMirrorEngine> logger) => _logger = logger;

    public VaultParityResult CheckParity(string vaultId, decimal sourceBalance, decimal mirrorBalance)
    {
        var drift = Math.Abs(sourceBalance - mirrorBalance);
        return new VaultParityResult
        {
            VaultId = vaultId, SourceBalance = sourceBalance, MirrorBalance = mirrorBalance,
            Drift = drift, InParity = drift == 0,
            Severity = drift > 100_000 ? "Critical" : drift > 0 ? "Warning" : "Healthy"
        };
    }
}

public sealed record VaultParityResult
{
    public required string VaultId { get; init; }
    public decimal SourceBalance { get; init; }
    public decimal MirrorBalance { get; init; }
    public decimal Drift { get; init; }
    public bool InParity { get; init; }
    public required string Severity { get; init; }
}
