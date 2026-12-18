namespace KoreNetMobileApp.Services;

public enum BiometricResultKind
{
    /// <summary>User authenticated.</summary>
    Success,
    /// <summary>User cancelled — not an error, just no auth.</summary>
    Cancelled,
    /// <summary>No biometric hardware/enrolment on this device.</summary>
    Unavailable,
    /// <summary>Hardware/system error.</summary>
    Error
}

public sealed record BiometricResult(BiometricResultKind Kind, string? Error = null)
{
    public bool Succeeded => Kind == BiometricResultKind.Success;
    public static readonly BiometricResult Success = new(BiometricResultKind.Success);
    public static readonly BiometricResult Cancelled = new(BiometricResultKind.Cancelled);
    public static readonly BiometricResult Unavailable = new(BiometricResultKind.Unavailable);
    public static BiometricResult Failure(string error) => new(BiometricResultKind.Error, error);
}

/// <summary>
/// Biometric/device-credential authentication. Used as a step-up before
/// material approvals and high-risk submissions. Device biometric success is
/// NEVER sufficient authorisation on its own — the backend still enforces
/// policy; this only unlocks the action locally.
/// </summary>
public interface IBiometricService
{
    Task<bool> IsAvailableAsync();
    Task<BiometricResult> AuthenticateAsync(string reason, CancellationToken cancellationToken = default);
}
