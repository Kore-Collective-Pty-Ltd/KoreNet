namespace KoreNet.API.Services.Capitec;

/// <summary>
/// Arms / disarms individual Capitec rails. A rail transmits only when it
/// is both configured (credentials captured) and armed. Disarming is always
/// permitted (safe direction). Arming the production and H2H rails is gated by
/// an exact confirmation phrase and fail-closed if credentials are not captured;
/// the sandbox rail may be armed freely.
/// </summary>
public interface ICapitecRailArmingService
{
    Task<CapitecRailArmingStatus> GetStatusAsync(CancellationToken cancellationToken = default);

    Task<CapitecRailArmingResult> SetArmedAsync(
        string rail,
        bool armed,
        string? confirmationPhrase,
        string? operatorEmail,
        string? correlationId,
        CancellationToken cancellationToken = default);
}

public sealed class CapitecRailState
{
    public string Rail { get; init; } = string.Empty;
    public string Host { get; init; } = string.Empty;
    public bool Configured { get; init; }
    public bool Armed { get; init; }
    public bool TransmitReady => Configured && Armed;
}

public sealed class CapitecRailArmingStatus
{
    public string KeyVaultName { get; init; } = "koreconfigsa";
    public CapitecRailState[] Rails { get; init; } = [];
}

public sealed class CapitecRailArmingResult
{
    public bool Success { get; init; }
    public string CorrelationId { get; init; } = string.Empty;
    public string Rail { get; init; } = string.Empty;
    public bool Armed { get; init; }
    public string Message { get; init; } = string.Empty;
    public CapitecRailArmingStatus? Status { get; init; }
}
