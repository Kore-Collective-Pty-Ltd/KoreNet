using System.Collections.ObjectModel;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using KoreNetMobileApp.Models;
using KoreNetMobileApp.Services;

namespace KoreNetMobileApp.ViewModels;

public partial class BlockchainViewModel : ObservableObject
{
    private readonly IBlockchainService _blockchainService;
    private readonly IAuthenticationService _authService;

    [ObservableProperty]
    private bool _isBusy;

    [ObservableProperty]
    private string _selectedNetwork = "Bitcoin";

    [ObservableProperty]
    private bool _isSuperAdmin;

    public ObservableCollection<BlockchainTransaction> Transactions { get; } = new();
    public ObservableCollection<string> Networks { get; } = new();

    public BlockchainViewModel(IBlockchainService blockchainService, IAuthenticationService authService)
    {
        _blockchainService = blockchainService;
        _authService = authService;
        LoadNetworks();
    }

    private async void LoadNetworks()
    {
        var networks = await _blockchainService.GetSupportedNetworksAsync();
        Networks.Clear();
        foreach (var network in networks)
        {
            Networks.Add(network);
        }
    }

    [RelayCommand]
    private async Task LoadTransactions()
    {
        if (IsBusy) return;

        IsBusy = true;
        try
        {
            var user = await _authService.GetCurrentUserAsync();
            IsSuperAdmin = user?.IsSuperAdmin ?? false;

            var transactions = await _blockchainService.GetTransactionsAsync(SelectedNetwork);

            Transactions.Clear();
            foreach (var tx in transactions)
            {
                Transactions.Add(tx);
            }
        }
        catch (Exception ex)
        {
            await ShowAlert($"Error loading transactions: {ex.Message}");
        }
        finally
        {
            IsBusy = false;
        }
    }

    [RelayCommand]
    private async Task ChangeNetwork(string network)
    {
        SelectedNetwork = network;
        await LoadTransactions();
    }

    [RelayCommand]
    private async Task RefreshTransactions()
    {
        await LoadTransactions();
    }

    private static Task ShowAlert(string message)
    {
        var page = Application.Current?.Windows.FirstOrDefault()?.Page;
        return page is null ? Task.CompletedTask : page.DisplayAlertAsync("Blockchain", message, "OK");
    }
}
