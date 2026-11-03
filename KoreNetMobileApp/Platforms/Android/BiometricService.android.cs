#if ANDROID
using Android.App;
using AndroidX.Biometric;
using AndroidX.Core.Content;
using KoreNetMobileApp.Services;
using Java.Lang;
using Exception = System.Exception;

namespace KoreNetMobileApp.Platforms.Android;

/// <summary>
/// Android BiometricPrompt-backed step-up authentication. Accepts biometrics
/// or device credential (Class 3 biometric OR device credential where the
/// prompt allows). Never substitutes for backend authorisation.
/// </summary>
public sealed class BiometricService : IBiometricService
{
    public Task<bool> IsAvailableAsync()
    {
        var activity = Platform.CurrentActivity;
        if (activity is null) return Task.FromResult(false);

        var manager = BiometricManager.From(activity);
        var canAuth = manager.CanAuthenticate(
            BiometricManager.Authenticators.BiometricStrong
            | BiometricManager.Authenticators.DeviceCredential);
        return Task.FromResult(canAuth == BiometricManager.BiometricSuccess);
    }

    public Task<BiometricResult> AuthenticateAsync(string reason, CancellationToken cancellationToken = default)
    {
        var activity = Platform.CurrentActivity as AndroidX.Fragment.App.FragmentActivity;
        if (activity is null)
            return Task.FromResult(BiometricResult.Failure("No foreground activity"));

        var tcs = new TaskCompletionSource<BiometricResult>(TaskCreationOptions.RunContinuationsAsynchronously);
        using var registration = cancellationToken.Register(() => tcs.TrySetResult(BiometricResult.Cancelled));

        activity.RunOnUiThread(() =>
        {
            try
            {
                var executor = ContextCompat.GetMainExecutor(activity);
                var prompt = new BiometricPrompt(activity, executor!, new AuthCallback(tcs));
                var info = new BiometricPrompt.PromptInfo.Builder()
                    .SetTitle("KoreNet authorisation")!
                    .SetSubtitle(reason)!
                    .SetAllowedAuthenticators(
                        BiometricManager.Authenticators.BiometricStrong
                        | BiometricManager.Authenticators.DeviceCredential)!
                    .Build();
                prompt.Authenticate(info);
            }
            catch (Exception ex)
            {
                tcs.TrySetResult(BiometricResult.Failure(ex.Message));
            }
        });

        return tcs.Task;
    }

    private sealed class AuthCallback : BiometricPrompt.AuthenticationCallback
    {
        private readonly TaskCompletionSource<BiometricResult> _tcs;
        public AuthCallback(TaskCompletionSource<BiometricResult> tcs) => _tcs = tcs;

        public override void OnAuthenticationSucceeded(BiometricPrompt.AuthenticationResult result) =>
            _tcs.TrySetResult(BiometricResult.Success);

        public override void OnAuthenticationError(int errorCode, ICharSequence errString)
        {
            var message = errString?.ToString() ?? $"error {errorCode}";
            // USER_CANCELLATION / NEGATIVE_BUTTON map to Cancelled.
            var kind = errorCode is BiometricPrompt.ErrorUserCanceled
                or BiometricPrompt.ErrorNegativeButton
                ? BiometricResult.Cancelled
                : BiometricResult.Failure(message);
            _tcs.TrySetResult(kind);
        }

        public override void OnAuthenticationFailed() { /* prompt stays open */ }
    }
}
#endif
