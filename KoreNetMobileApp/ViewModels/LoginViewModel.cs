using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using KoreNetMobileApp.Services;

namespace KoreNetMobileApp.ViewModels;

/// <summary>Authentication screen — KoreID sign-in against the backend token endpoint.</summary>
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

            // Swap the root window to the authenticated shell.
            if (Application.Current?.Windows.Count > 0)
                Application.Current.Windows[0].Page = _services.GetRequiredService<AppShell>();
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
}
