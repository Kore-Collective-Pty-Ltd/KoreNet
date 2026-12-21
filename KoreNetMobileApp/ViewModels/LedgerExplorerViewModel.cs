using System.Collections.ObjectModel;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using KoreNetMobileApp.Models;
using KoreNetMobileApp.Services;

namespace KoreNetMobileApp.ViewModels;

/// <summary>Ledger explorer — common/shadow/settlement/reconciliation entries with reference filters.</summary>
public partial class LedgerExplorerViewModel : ViewModelBase
{
    private readonly IKoreNetApiService _api;

    public LedgerExplorerViewModel(IKoreNetApiService api)
    {
        _api = api;
    }

    public ObservableCollection<LedgerEntry> Entries { get; } = new();

    public List<string> Ledgers { get; } = new()
    {
        "All",
        nameof(LedgerKind.CommonLedger),
        nameof(LedgerKind.ShadowLedger),
        nameof(LedgerKind.SettlementLedger),
        nameof(LedgerKind.ReconciliationLedger)
    };

    [ObservableProperty] private string _selectedLedger = "All";
    [ObservableProperty] private string _correlationFilter = string.Empty;
    [ObservableProperty] private string _uetrFilter = string.Empty;

    [RelayCommand]
    private async Task SearchAsync()
    {
        if (IsBusy) return;
        try
        {
            IsBusy = true;
            ErrorMessage = string.Empty;

            LedgerKind? ledger = SelectedLedger == "All" ? null
                : Enum.TryParse<LedgerKind>(SelectedLedger, out var kind) ? kind : null;

            var result = await _api.GetLedgerEntriesAsync(
                ledger,
                string.IsNullOrWhiteSpace(CorrelationFilter) ? null : CorrelationFilter.Trim(),
                string.IsNullOrWhiteSpace(UetrFilter) ? null : UetrFilter.Trim());

            if (!result.Success || result.Data is null)
            {
                ErrorMessage = (result.Error?.UserMessage ?? "Request failed");
                return;
            }

            Entries.Clear();
            foreach (var entry in result.Data) Entries.Add(entry);
        }
        catch (Exception ex)
        {
            ErrorMessage = $"Ledger query failed: {ex.Message}";
        }
        finally
        {
            IsBusy = false;
        }
    }
}
