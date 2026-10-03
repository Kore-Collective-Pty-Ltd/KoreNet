using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using KoreNetMobileApp.Services;

namespace KoreNetMobileApp.ViewModels;

public partial class SettingsViewModel : ObservableObject
{
    private readonly IAuthenticationService _authService;

    [ObservableProperty]
    private bool _isBusy;

    [ObservableProperty]
    private string _userName = string.Empty;

    [ObservableProperty]
    private string _userEmail = string.Empty;

    [ObservableProperty]
    private string _userRole = string.Empty;

    [ObservableProperty]
    private string _appVersion = "7.7.7";

    [ObservableProperty]
    private string _buildVariant = "Release";

    public SettingsViewModel(IAuthenticationService authService)
    {
        _authService = authService;
        LoadUserInfo();
        LoadBuildVariant();
    }

    private async void LoadUserInfo()
    {
        var user = await _authService.GetCurrentUserAsync();
        if (user != null)
        {
            UserName = user.Name;
            UserEmail = user.Email;
            UserRole = user.Role;
        }
    }

    private void LoadBuildVariant()
    {
#if SUPER_ADMIN_BUILD
        BuildVariant = "SuperAdmin";
#elif FULL_BUILD
        BuildVariant = "FullBuild";
#elif INSPECTOR_GADGET_BUILD
        BuildVariant = "Inspector Gadget";
#else
        BuildVariant = "Release";
#endif
    }

    [RelayCommand]
    private async Task Logout()
    {
        IsBusy = true;
        try
        {
            var success = await _authService.LogoutAsync();
            if (success)
            {
                await ShowAlert("Logged out successfully");
                try
                {
                    await Shell.Current.GoToAsync("//login");
                }
                catch (Exception)
                {
                    // No login route exists yet (enrolment/login UI is
                    // outstanding work — see readiness report). Fall back to
                    // the shell root so logout can't strand the user.
                    await Shell.Current.GoToAsync("//dashboard");
                }
            }
        }
        catch (Exception ex)
        {
            await ShowAlert($"Error logging out: {ex.Message}");
        }
        finally
        {
            IsBusy = false;
        }
    }

    [RelayCommand]
    private async Task ClearCache()
    {
        IsBusy = true;
        try
        {
            var cacheDir = FileSystem.CacheDirectory;
            if (Directory.Exists(cacheDir))
            {
                var files = Directory.GetFiles(cacheDir);
                foreach (var file in files)
                {
                    try
                    {
                        File.Delete(file);
                    }
                    catch { }
                }
            }

            await ShowAlert("Cache cleared successfully");
        }
        catch (Exception ex)
        {
            await ShowAlert($"Error clearing cache: {ex.Message}");
        }
        finally
        {
            IsBusy = false;
        }
    }

    private async Task ShowAlert(string message)
    {
        if (Application.Current?.MainPage != null)
        {
            await Application.Current.MainPage.DisplayAlert("Settings", message, "OK");
        }
    }
}
