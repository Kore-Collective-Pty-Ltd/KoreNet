#if !ANDROID
namespace KoreNetMobileApp.Services;

/// <summary>
/// Fallback for non-Android builds: biometrics unavailable rather than
/// silently succeeding. A platform that can't prove presence must not
/// report success.
/// </summary>
public sealed class BiometricService : IBiometricService
{
    public Task<bool> IsAvailableAsync() => Task.FromResult(false);
    public Task<BiometricResult> AuthenticateAsync(string reason, CancellationToken cancellationToken = default) =>
        Task.FromResult(BiometricResult.Unavailable);
}
#endif
