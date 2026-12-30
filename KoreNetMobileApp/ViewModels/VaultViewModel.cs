using System.Collections.ObjectModel;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using KoreNetMobileApp.Models;
using KoreNetMobileApp.Services;

namespace KoreNetMobileApp.ViewModels;

public partial class VaultViewModel : ObservableObject
{
    private readonly IVaultService _vaultService;
    private readonly IAuthenticationService _authService;
    private readonly IPdfGenerationService _pdfService;

    [ObservableProperty]
    private bool _isBusy;

    [ObservableProperty]
    private Vault? _selectedVault;

    [ObservableProperty]
    private bool _isSuperAdmin;

    public ObservableCollection<Vault> Vaults { get; } = new();

    public VaultViewModel(IVaultService vaultService, IAuthenticationService authService, IPdfGenerationService pdfService)
    {
        _vaultService = vaultService;
        _authService = authService;
        _pdfService = pdfService;
    }

    [RelayCommand]
    private async Task LoadVaults()
    {
        if (IsBusy) return;

        IsBusy = true;
        try
        {
            Vaults.Clear();
            SelectedVault = null;
            var user = await _authService.GetCurrentUserAsync();
            IsSuperAdmin = user?.IsSuperAdmin ?? false;

            var vaults = await _vaultService.GetAllVaultsAsync();
            foreach (var vault in vaults)
            {
                Vaults.Add(vault);
            }
        }
        catch (Exception ex)
        {
            await ShowAlert($"Error loading vaults: {ex.Message}");
        }
        finally
        {
            IsBusy = false;
        }
    }

    [RelayCommand]
    private async Task SelectVault(Vault vault)
    {
        SelectedVault = vault;
    }

    [RelayCommand]
    private async Task GenerateVaultStatement()
    {
        if (SelectedVault == null) return;

        IsBusy = true;
        try
        {
            var startDate = DateTime.UtcNow.AddMonths(-1);
            var endDate = DateTime.UtcNow;

            var pdfPath = await _pdfService.GenerateVaultSummaryPdfAsync(SelectedVault, startDate, endDate);
            
            if (!string.IsNullOrEmpty(pdfPath))
            {
                await ShowAlert($"Vault statement generated: {Path.GetFileName(pdfPath)}");
                await Share.RequestAsync(new ShareFileRequest
                {
                    Title = "Share Vault Statement",
                    File = new ShareFile(pdfPath)
                });
            }
        }
        catch (Exception ex)
        {
            await ShowAlert($"Error generating statement: {ex.Message}");
        }
        finally
        {
            IsBusy = false;
        }
    }

    [RelayCommand]
    private async Task RefreshVaults()
    {
        await LoadVaults();
    }

    private static Task ShowAlert(string message)
    {
        var page = Application.Current?.Windows.FirstOrDefault()?.Page;
        return page is null ? Task.CompletedTask : page.DisplayAlertAsync("Vaults", message, "OK");
    }
}
