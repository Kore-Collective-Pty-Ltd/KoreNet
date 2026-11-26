using System.Collections.ObjectModel;
using CommunityToolkit.Mvvm.Input;
using KoreNetMobileApp.Models;
using KoreNetMobileApp.Services;

namespace KoreNetMobileApp.ViewModels;

/// <summary>
/// Reconciliation centre — exceptions only. Conflicting states surface as
/// exceptions; the app never adjudicates ledger-vs-bank correctness itself.
/// </summary>
public partial class ReconciliationViewModel : ViewModelBase
{
    private readonly IKoreNetApiService _api;

    public ReconciliationViewModel(IKoreNetApiService api)
    {
        _api = api;
    }

    public ObservableCollection<ReconciliationRecord> Exceptions { get; } = new();

    [RelayCommand]
    private async Task LoadAsync()
    {
        if (IsBusy) return;
        try
        {
            IsBusy = true;
            ErrorMessage = string.Empty;
            var result = await _api.GetReconciliationExceptionsAsync();
            if (!result.Success || result.Data is null)
            {
                ErrorMessage = (result.Error?.UserMessage ?? "Request failed");
                return;
            }

            Exceptions.Clear();
            foreach (var item in result.Data) Exceptions.Add(item);
        }
        catch (Exception ex)
        {
            ErrorMessage = $"Could not load reconciliation exceptions: {ex.Message}";
        }
        finally
        {
            IsBusy = false;
        }
    }
}
