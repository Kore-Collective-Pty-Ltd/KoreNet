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
    private readonly IActingEntityService _entity;
    private readonly IAuthenticationService _authService;
    private readonly IKoreNetApiService _api;

    [ObservableProperty] private bool _isBusy;
    [ObservableProperty] private decimal? _totalBalance;
    [ObservableProperty] private int? _vaultCount;
    [ObservableProperty] private int? _recentPaymentCount;
    [ObservableProperty] private bool _isSuperAdmin;

    // Operational overview — counts, not invented statuses.
    [ObservableProperty] private int? _pendingApprovalCount;
    [ObservableProperty] private int? _reconExceptionCount;
    [ObservableProperty] private string _opsNote = string.Empty;

    public ObservableCollection<Vault> RecentVaults { get; } = new();
    public ObservableCollection<Payment> RecentPayments { get; } = new();

    public DashboardViewModel(IActingEntityService entity,
        IAuthenticationService authService, IKoreNetApiService api)
    {
        _entity = entity;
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
            RecentVaults.Clear();
            RecentPayments.Clear();
            TotalBalance = null;
            VaultCount = RecentPaymentCount = PendingApprovalCount = ReconExceptionCount = null;
            OpsNote = string.Empty;
            var notes = new List<string>();
            var user = await _authService.GetCurrentUserAsync();
            IsSuperAdmin = user?.IsSuperAdmin ?? false;
            if (user is null) notes.Add("Profile unavailable.");

            // Restore only a selection verified against this session's organisation list.
            if (_entity.CurrentEntityId is null)
            {
                var error = await _entity.LoadOrganisationsAsync();
                if (error is not null) notes.Add($"Organisation: {error}");
                else if (_entity.CurrentEntityId is null && _entity.Organisations.Count > 1)
                {
                    OpsNote = "Select an organisation in Settings, then refresh.";
                    return;
                }
            }

            var vaults = await _api.GetVaultsAsync();
            if (vaults.Success && vaults.Data?.Vaults is { } rows)
            {
                VaultCount = vaults.Data.TotalCount;
                foreach (var vault in rows.Take(5)) RecentVaults.Add(vault);
                if (rows.Count == VaultCount && rows.Select(v => v.Currency).Distinct().Count() <= 1)
                    TotalBalance = rows.Sum(v => v.Balance);
                else notes.Add("View individual vaults for balances by currency or page.");
            }
            else notes.Add($"Vaults: {vaults.Error?.UserMessage ?? "Unavailable"}");

            var payments = await _api.GetPaymentsAsync();
            if (payments.Success && payments.Data is { } history)
            {
                RecentPaymentCount = history.Count;
                foreach (var payment in history.Take(10)) RecentPayments.Add(payment);
            }
            else notes.Add($"Payments: {payments.Error?.UserMessage ?? "Unavailable"}");

            var approvals = await _api.GetPendingApprovalsAsync();
            PendingApprovalCount = approvals.Success ? approvals.Data?.Count : null;
            if (PendingApprovalCount is null) notes.Add($"Approvals: {approvals.Error?.UserMessage ?? "Unavailable"}");

            var exceptions = await _api.GetReconciliationExceptionsAsync();
            ReconExceptionCount = exceptions.Success ? exceptions.Data?.Count : null;
            if (ReconExceptionCount is null) notes.Add($"Reconciliation: {exceptions.Error?.UserMessage ?? "Unavailable"}");
            OpsNote = string.Join(Environment.NewLine, notes);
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
