using System.Collections.ObjectModel;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using KoreNetMobileApp.Models;
using KoreNetMobileApp.Services;

namespace KoreNetMobileApp.ViewModels;

/// <summary>
/// Universal settlement status. "Instruction accepted", "ledger posted",
/// "settlement initiated", "settlement completed" and "beneficiary credited"
/// are distinct states — never conflated.
/// </summary>
public partial class SettlementViewModel : ViewModelBase
{
    private readonly IKoreNetApiService _api;

    public SettlementViewModel(IKoreNetApiService api)
    {
        _api = api;
    }

    public ObservableCollection<StatusTransition> Transitions { get; } = new();

    [ObservableProperty] private string _instructionId = string.Empty;
    [ObservableProperty] private SettlementRecord? _record;
    [ObservableProperty] private bool _hasRecord;

    partial void OnRecordChanged(SettlementRecord? value) => HasRecord = value is not null;

    [RelayCommand]
    private async Task LookupAsync()
    {
        if (IsBusy) return;
        if (string.IsNullOrWhiteSpace(InstructionId))
        {
            ErrorMessage = "Enter an instruction or settlement reference.";
            return;
        }

        try
        {
            IsBusy = true;
            ErrorMessage = string.Empty;
            var result = await _api.GetSettlementStatusAsync(InstructionId.Trim());
            if (!result.Success)
            {
                ErrorMessage = (result.Error?.UserMessage ?? "Request failed");
                Record = null;
                Transitions.Clear();
                return;
            }

            Record = result.Data;
            Transitions.Clear();
            foreach (var t in Record?.Transitions ?? Enumerable.Empty<StatusTransition>())
                Transitions.Add(t);
        }
        catch (Exception ex)
        {
            ErrorMessage = $"Settlement lookup failed: {ex.Message}";
            Record = null;
        }
        finally
        {
            IsBusy = false;
        }
    }
}
