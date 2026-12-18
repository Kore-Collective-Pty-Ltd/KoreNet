using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using KoreNetMobileApp.Services;

namespace KoreNetMobileApp.ViewModels;

/// <summary>Authentication screen — Microsoft 365 (Entra) or KoreID sign-in.</summary>
public partial class LoginViewModel : ObservableObject
{
    private readonly IAuthenticationService _auth;
    private readonly IServiceProvider _services;

    public LoginViewModel(IAuthenticationService auth, IServiceProvider services)
    {
        _auth = auth;
        _services = services;
    }

    [ObservableProperty] private string _email = string.Empty;
    [ObservableProperty] private string _password = string.Empty;
    [ObservableProperty] private string _errorMessage = string.Empty;
    [ObservableProperty] private bool _isBusy;

    public bool IsMicrosoftSignInAvailable => _auth.IsMicrosoftSignInAvailable;

    [RelayCommand]
    private async Task LoginWithMicrosoftAsync()
    {
        if (IsBusy) return;
        ErrorMessage = string.Empty;
        try
        {
            IsBusy = true;
            var session = await _auth.LoginWithMicrosoftAsync();
            if (session is null)
            {
                ErrorMessage = "Microsoft 365 sign-in was cancelled or not authorised for KoreNet.";
                return;
            }
            OnSignedIn();
        }
        catch (Exception ex)
        {
            ErrorMessage = $"Microsoft 365 sign-in unavailable: {ex.Message}";
        }
        finally
        {
            IsBusy = false;
        }
    }

    private void OnSignedIn()
    {
        // Device enrolment: exchanges the fresh session for a device-bound
        // LICK key. Best-effort — a failure must not block sign-in; signed
        // operations simply keep failing closed until a successful enrol.
        _ = TryEnrollDeviceAsync();

        // Swap the root window to the authenticated shell.
        if (Application.Current?.Windows.Count > 0)
            Application.Current.Windows[0].Page = _services.GetRequiredService<AppShell>();
    }

    [RelayCommand]
    private async Task LoginAsync()
    {
        if (IsBusy) return;
        ErrorMessage = string.Empty;
        if (string.IsNullOrWhiteSpace(Email) || string.IsNullOrWhiteSpace(Password))
        {
            ErrorMessage = "Enter your KoreID credentials.";
            return;
        }

        try
        {
            IsBusy = true;
            var token = await _auth.LoginAsync(Email.Trim(), Password);
            Password = string.Empty;
            if (token is null)
            {
                ErrorMessage = "Sign-in failed. Check your credentials and try again.";
                return;
            }

            OnSignedIn();
        }
        catch (Exception ex)
        {
            ErrorMessage = $"Sign-in unavailable: {ex.Message}";
        }
        finally
        {
            IsBusy = false;
        }
    }

    /// <summary>
    /// Enrols this device against the identity plane — registers the stable
    /// per-install device id plus integrity signals, and provisions the
    /// returned one-time LICK key into secure storage via
    /// <see cref="IKoreNetApiService.EnrollDeviceAsync"/>. Errors are swallowed:
    /// the worst case is the same fail-closed posture as before enrolment.
    /// </summary>
    private async Task TryEnrollDeviceAsync()
    {
        try
        {
            var deviceId = await Services.Api.DeviceIdentity.GetOrCreateAsync();
            var api = _services.GetRequiredService<IKoreNetApiService>();
            var signals = _services.GetRequiredService<IDeviceIntegrityService>()
                .DetectSignals();
            var integrity = new Dictionary<string, string>
            {
                ["model"] = DeviceInfo.Model,
                ["manufacturer"] = DeviceInfo.Manufacturer,
                ["osVersion"] = DeviceInfo.VersionString,
                ["signals"] = string.Join(",", signals),
            };
            await api.EnrollDeviceAsync(new Models.DeviceEnrolmentRequest
            {
                DeviceId = deviceId,
                Platform = DeviceInfo.Platform.ToString().ToLowerInvariant(),
                IntegritySignals = integrity,
            }, $"device-enroll:{deviceId}");
        }
        catch
        {
            // Enrolment is best-effort at login; signed ops remain fail-closed.
        }
    }
}
