using System.Collections.ObjectModel;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using KoreNetMobileApp.Models;
using KoreNetMobileApp.Services;

namespace KoreNetMobileApp.ViewModels;

public partial class DashboardViewModel : ObservableObject
{
    private readonly IVaultService _vaultService;
    private readonly IPaymentService _paymentService;
    private readonly IAuthenticationService _authService;

    [ObservableProperty]
    private bool _isBusy;

    [ObservableProperty]
    private decimal _totalBalance;

    [ObservableProperty]
    private int _vaultCount;

    [ObservableProperty]
    private int _recentPaymentCount;

    [ObservableProperty]
    private bool _isSuperAdmin;

    public ObservableCollection<Vault> RecentVaults { get; } = new();
    public ObservableCollection<Payment> RecentPayments { get; } = new();

    public DashboardViewModel(IVaultService vaultService, IPaymentService paymentService, IAuthenticationService authService)
    {
        _vaultService = vaultService;
        _paymentService = paymentService;
        _authService = authService;
    }

    [RelayCommand]
    private async Task LoadDashboardData()
    {
        if (IsBusy) return;

        IsBusy = true;
        try
        {
            var user = await _authService.GetCurrentUserAsync();
            IsSuperAdmin = user?.IsSuperAdmin ?? false;

            var vaults = await _vaultService.GetAllVaultsAsync();
            VaultCount = vaults.Count;
            TotalBalance = vaults.Sum(v => v.Balance);

            RecentVaults.Clear();
            foreach (var vault in vaults.Take(5))
            {
                RecentVaults.Add(vault);
            }

            var payments = await _paymentService.GetAllPaymentsAsync();
            RecentPaymentCount = payments.Count;

            RecentPayments.Clear();
            foreach (var payment in payments.Take(10))
            {
                RecentPayments.Add(payment);
            }
        }
        catch (Exception ex)
        {
            await ShowAlert($"Error loading dashboard: {ex.Message}");
        }
        finally
        {
            IsBusy = false;
        }
    }

    [RelayCommand]
    private async Task RefreshDashboard()
    {
        await LoadDashboardData();
    }

    private async Task ShowAlert(string message)
    {
        if (Application.Current?.MainPage != null)
        {
            await Application.Current.MainPage.DisplayAlert("Dashboard", message, "OK");
        }
    }
}
