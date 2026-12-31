using System.Collections.ObjectModel;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using KoreNetMobileApp.Services;

namespace KoreNetMobileApp.ViewModels;

public partial class SettingsViewModel : ObservableObject
{
    private readonly IAuthenticationService _authService;
    private readonly IServiceProvider _services;
    private readonly IActingEntityService _entity;
    private readonly IDeviceIntegrityService _deviceIntegrity;
    private readonly Configuration.MobileEnvironmentConfig _env;

    [ObservableProperty]
    private bool _isBusy;

    [ObservableProperty]
    private string _userName = string.Empty;

    [ObservableProperty]
    private string _userEmail = string.Empty;

    [ObservableProperty]
    private string _userRole = string.Empty;

    [ObservableProperty]
    private string _appVersion = AppInfo.VersionString;

    [ObservableProperty]
    private string _buildVariant = "Release";

    public string BuildCodename => Configuration.BuildIdentity.Codename;

    [ObservableProperty]
    private string _environment = string.Empty;

    [ObservableProperty]
    private string _activeEntity = "Loading organisations…";

    [ObservableProperty]
    private bool _canSelectEntity;

    public ObservableCollection<Models.OrganisationContext> Organisations { get; } = new();

    [ObservableProperty]
    private Models.OrganisationContext? _selectedOrganisation;

    [ObservableProperty]
    private string _deviceIntegrityText = "Checking…";

    public SettingsViewModel(IAuthenticationService authService, IServiceProvider services,
        IActingEntityService entity, IDeviceIntegrityService deviceIntegrity,
        Configuration.MobileEnvironmentConfig env)
    {
        _authService = authService;
        _services = services;
        _entity = entity;
        _deviceIntegrity = deviceIntegrity;
        _env = env;
        _environment = env.Environment.ToString();
        var signals = _deviceIntegrity.DetectSignals();
        DeviceIntegrityText = signals.Count == 0
            ? "No risk signals detected"
            : $"Risk signals: {string.Join(", ", signals)}";
        _entity.EntityChanged += (_, _) => RefreshEntityState();
        LoadUserInfo();
        LoadBuildVariant();
        LoadOrganisationsCommand.Execute(null);
    }

    private void RefreshEntityState()
    {
        Organisations.Clear();
        foreach (var o in _entity.Organisations) Organisations.Add(o);
        CanSelectEntity = Organisations.Count > 0;
        ActiveEntity = _entity.LoadError ?? _entity.Current?.LegalName ??
            (CanSelectEntity ? "Choose an organisation below." : "No organisation selected.");
        SelectedOrganisation = _entity.Current;
    }

    [RelayCommand]
    private async Task LoadOrganisationsAsync()
    {
        CanSelectEntity = false;
        ActiveEntity = "Loading organisations…";
        await _entity.LoadOrganisationsAsync();
        RefreshEntityState();
    }

    partial void OnSelectedOrganisationChanged(Models.OrganisationContext? value)
    {
        if (value is null || value.Id == _entity.CurrentEntityId) return;
        _ = SwitchEntityAsync(value);
    }

    private async Task SwitchEntityAsync(Models.OrganisationContext org)
    {
        var ok = await _entity.SelectAsync(org.Id);
        if (!ok) await ShowAlert($"You are not entitled to act as {org.LegalName}.");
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
                await _entity.ClearAsync();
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
