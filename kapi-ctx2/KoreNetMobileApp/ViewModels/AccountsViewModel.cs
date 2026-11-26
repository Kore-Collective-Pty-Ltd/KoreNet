using System.Collections.ObjectModel;
using CommunityToolkit.Mvvm.Input;
using KoreNetMobileApp.Models;
using KoreNetMobileApp.Services;

namespace KoreNetMobileApp.ViewModels;

/// <summary>Accounts workspace — balances always carry their provenance label.</summary>
public partial class AccountsViewModel : ViewModelBase
{
    private readonly IKoreNetApiService _api;

    public AccountsViewModel(IKoreNetApiService api)
    {
        _api = api;
    }

    public ObservableCollection<KoreAccount> Accounts { get; } = new();

    [RelayCommand]
    private async Task LoadAsync()
    {
        if (IsBusy) return;
        try
        {
            IsBusy = true;
            ErrorMessage = string.Empty;
            var result = await _api.GetAccountsAsync();
            if (!result.Success || result.Data is null)
            {
                ErrorMessage = (result.Error?.UserMessage ?? "Request failed");
                return;
            }

            Accounts.Clear();
            foreach (var account in result.Data) Accounts.Add(account);
        }
        catch (Exception ex)
        {
            ErrorMessage = $"Could not load accounts: {ex.Message}";
        }
        finally
        {
            IsBusy = false;
        }
    }
}
