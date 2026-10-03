using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using KoreNetMobileApp.Services;

namespace KoreNetMobileApp.ViewModels;

public partial class SettingsViewModel : ObservableObject
{
    private readonly IAuthenticationService _authService;
    private readonly IServiceProvider _services;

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

    public SettingsViewModel(IAuthenticationService authService, IServiceProvider services)
    {
        _authService = authService;
        _services = services;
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
                // Swap the root window back to the login screen.
                if (Application.Current?.Windows.Count > 0)
                    Application.Current.Windows[0].Page = _services.GetRequiredService<Views.LoginPage>();
            }
            else
            {
                await ShowAlert("Logout did not complete — your session may still be active on the server.");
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

    private static Task ShowAlert(string message)
    {
        var page = Application.Current?.Windows.FirstOrDefault()?.Page;
        return page is null ? Task.CompletedTask : page.DisplayAlertAsync("Settings", message, "OK");
    }
}
