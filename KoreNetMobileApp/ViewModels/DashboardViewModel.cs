using System.Collections.ObjectModel;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using KoreNetMobileApp.Models;
using KoreNetMobileApp.Services;

namespace KoreNetMobileApp.ViewModels;

/// <summary>
/// Command centre — financial overview plus operational attention items
/// (pending approvals, reconciliation exceptions) and quick actions.
/// Every figure is backend-derived; an unavailable figure shows as such.
/// </summary>
public partial class DashboardViewModel : ObservableObject
{
    private readonly IVaultService _vaultService;
    private readonly IPaymentService _paymentService;
    private readonly IAuthenticationService _authService;
    private readonly IKoreNetApiService _api;

    [ObservableProperty] private bool _isBusy;
    [ObservableProperty] private decimal _totalBalance;
    [ObservableProperty] private int _vaultCount;
    [ObservableProperty] private int _recentPaymentCount;
    [ObservableProperty] private bool _isSuperAdmin;

    // Operational overview — counts, not invented statuses.
    [ObservableProperty] private int? _pendingApprovalCount;
    [ObservableProperty] private int? _reconExceptionCount;
    [ObservableProperty] private string _opsNote = string.Empty;

    public ObservableCollection<Vault> RecentVaults { get; } = new();
    public ObservableCollection<Payment> RecentPayments { get; } = new();

    public DashboardViewModel(IVaultService vaultService, IPaymentService paymentService,
        IAuthenticationService authService, IKoreNetApiService api)
    {
        _vaultService = vaultService;
        _paymentService = paymentService;
        _authService = authService;
        _api = api;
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
                RecentVaults.Add(vault);

            var payments = await _paymentService.GetAllPaymentsAsync();
            RecentPaymentCount = payments.Count;

            RecentPayments.Clear();
            foreach (var payment in payments.Take(10))
                RecentPayments.Add(payment);

            // Operational counts — degrade independently so one failing
            // endpoint can't blank the whole dashboard.
            var approvals = await _api.GetPendingApprovalsAsync();
            PendingApprovalCount = approvals.Success && approvals.Data is not null
                ? approvals.Data.Count : null; // null = unavailable, rendered as "—"

            var exceptions = await _api.GetReconciliationExceptionsAsync();
            ReconExceptionCount = exceptions.Success && exceptions.Data is not null
                ? exceptions.Data.Count : null;

            OpsNote = PendingApprovalCount is null || ReconExceptionCount is null
                ? "Some operational data is unavailable."
                : string.Empty;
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
    private async Task RefreshDashboard() => await LoadDashboardData();

    [RelayCommand]
    private static async Task Navigate(string route)
    {
        if (!string.IsNullOrWhiteSpace(route))
            await Shell.Current.GoToAsync($"//{route}");
    }

    private static Task ShowAlert(string message)
    {
        var page = Application.Current?.Windows.FirstOrDefault()?.Page;
        return page is null ? Task.CompletedTask : page.DisplayAlertAsync("Dashboard", message, "OK");
    }
}
