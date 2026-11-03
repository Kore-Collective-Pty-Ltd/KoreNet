using System.Collections.ObjectModel;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using KoreNetMobileApp.Models;
using KoreNetMobileApp.Services;

namespace KoreNetMobileApp.ViewModels;

/// <summary>Beneficiary management — new beneficiaries may carry a server-enforced cooling-off period.</summary>
public partial class BeneficiariesViewModel : ViewModelBase
{
    private readonly IKoreNetApiService _api;

    public BeneficiariesViewModel(IKoreNetApiService api)
    {
        _api = api;
    }

    public ObservableCollection<Beneficiary> Items { get; } = new();

    [ObservableProperty] private string _newName = string.Empty;
    [ObservableProperty] private string _newAccount = string.Empty;
    [ObservableProperty] private string _newBank = string.Empty;
    [ObservableProperty] private bool _showForm;

    // Stable per form-session draft id — retries of the same creation collapse
    // into one backend beneficiary instead of duplicating on double-tap.
    private string _draftId = Guid.NewGuid().ToString("N");

    [RelayCommand]
    private async Task LoadAsync()
    {
        if (IsBusy) return;
        try
        {
            IsBusy = true;
            ErrorMessage = string.Empty;
            var result = await _api.GetBeneficiariesAsync();
            if (!result.Success || result.Data is null)
            {
                ErrorMessage = (result.Error?.UserMessage ?? "Request failed");
                return;
            }

            Items.Clear();
            foreach (var item in result.Data) Items.Add(item);
        }
        catch (Exception ex)
        {
            ErrorMessage = $"Could not load beneficiaries: {ex.Message}";
        }
        finally
        {
            IsBusy = false;
        }
    }

    [RelayCommand]
    private void ToggleForm()
    {
        ShowForm = !ShowForm;
        if (ShowForm) _draftId = Guid.NewGuid().ToString("N");
    }

    [RelayCommand]
    private async Task CreateAsync()
    {
        if (IsBusy) return;
        if (string.IsNullOrWhiteSpace(NewName) || string.IsNullOrWhiteSpace(NewAccount))
        {
            await ShowError("Beneficiary name and account identifier are required.");
            return;
        }

        try
        {
            IsBusy = true;
            var result = await _api.CreateBeneficiaryAsync(new Beneficiary
            {
                DisplayName = NewName.Trim(),
                AccountIdentifier = NewAccount.Trim(),
                BankIdentifier = string.IsNullOrWhiteSpace(NewBank) ? null : NewBank.Trim()
            }, $"beneficiary-create:{_draftId}");

            if (!result.Success || result.Data is null)
            {
                await ShowError($"Beneficiary could not be created: {(result.Error?.UserMessage ?? "Request failed")}");
                return;
            }

            var created = result.Data;
            Items.Insert(0, created);
            NewName = NewAccount = NewBank = string.Empty;
            ShowForm = false;

            if (created.CoolingOffUntil is { } until && until > DateTimeOffset.UtcNow)
                await ShowAlert("Cooling-off", $"This beneficiary cannot be used until {until:yyyy-MM-dd HH:mm} UTC.");
        }
        catch (Exception ex)
        {
            await ShowError($"Beneficiary could not be created: {ex.Message}");
        }
        finally
        {
            IsBusy = false;
        }
    }
}
