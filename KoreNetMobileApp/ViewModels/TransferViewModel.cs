using System.Collections.ObjectModel;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using KoreNetMobileApp.Models;
using KoreNetMobileApp.Services;

namespace KoreNetMobileApp.ViewModels;

public partial class TransferViewModel : ObservableObject
{
    private readonly IKoreNetApiService _apiService;
    private readonly IVaultService _vaultService;
    private readonly IAuthenticationService _authService;
    private readonly IPdfGenerationService _pdfService;
    private readonly IEscrowService _escrowService;
    private string _draftScope = $"transfer-create:{Guid.NewGuid():N}";

    [ObservableProperty]
    private bool _isBusy;

    [ObservableProperty]
    private Vault? _fromVault;

    [ObservableProperty]
    private Vault? _toVault;

    [ObservableProperty]
    private string _toAddress = string.Empty;

    [ObservableProperty]
    private decimal _amount;

    [ObservableProperty]
    private string _selectedCurrency = "USD";

    [ObservableProperty]
    private string? _selectedNetwork;

    [ObservableProperty]
    private bool _useEscrow = true;

    [ObservableProperty]
    private bool _isSuperAdmin;

    public ObservableCollection<Transfer> Transfers { get; } = new();
    public ObservableCollection<Vault> Vaults { get; } = new();
    public ObservableCollection<string> Currencies { get; } = new() { "EUR", "USD", "ZAR", "USDT", "USDC", "BTC", "ETH", "BNB", "SOL" };
    public ObservableCollection<string> Networks { get; } = new() { "Bitcoin", "Ethereum", "Tron", "Polygon", "BSC", "Solana" };

    public TransferViewModel(IKoreNetApiService apiService, IVaultService vaultService, IAuthenticationService authService, IPdfGenerationService pdfService, IEscrowService escrowService)
    {
        _apiService = apiService;
        _vaultService = vaultService;
        _authService = authService;
        _pdfService = pdfService;
        _escrowService = escrowService;
    }

    [RelayCommand]
    private async Task LoadTransfers()
    {
        if (IsBusy) return;

        IsBusy = true;
        try
        {
            Vaults.Clear();
            FromVault = ToVault = null;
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
            await ShowAlert($"Error loading transfers: {ex.Message}");
        }
        finally
        {
            IsBusy = false;
        }
    }

    [RelayCommand]
    private async Task CreateTransfer()
    {
        if (FromVault is null || Amount <= 0)
        {
            await ShowAlert("Please fill in all required fields");
            return;
        }

        if (ToVault is null && string.IsNullOrWhiteSpace(ToAddress))
        {
            await ShowAlert("Please specify destination vault or address");
            return;
        }

        IsBusy = true;
        try
        {
            var transfer = new Transfer
            {
                FromVaultId = FromVault.VaultId,
                ToVaultId = ToVault?.VaultId,
                ToAddress = ToAddress,
                Amount = Amount,
                Currency = SelectedCurrency,
                Network = SelectedNetwork
            };

            var response = await _apiService.CreateTransferAsync(transfer, _draftScope);

            if (response.Success && response.Data != null)
            {
                Transfers.Insert(0, response.Data);

                if (UseEscrow)
                {
                    await _escrowService.CreateEscrowAsync(response.Data.Id, Amount, SelectedCurrency,
                        $"escrow-create:{response.Data.Id}");
                }

                var pdfPath = await _pdfService.GenerateTransferSummaryPdfAsync(response.Data);
                if (!string.IsNullOrEmpty(pdfPath))
                {
                    await Share.RequestAsync(new ShareFileRequest
                    {
                        Title = "Share transfer record (internal copy)",
                        File = new ShareFile(pdfPath)
                    });
                }

                await ShowAlert("Transfer submitted. Status will update as the backend confirms each stage.");

                _draftScope = $"transfer-create:{Guid.NewGuid():N}";
                ToAddress = string.Empty;
                ToVault = null;
                Amount = 0;
            }
            else
            {
                var error = response.Error;
                await ShowAlert(error is not null
                    ? $"{error.UserMessage}\n\nReference: {error.ReferenceId}"
                    : "Transfer could not be submitted.");
            }
        }
        catch (Exception ex)
        {
            await ShowAlert($"Error creating transfer: {ex.Message}");
        }
        finally
        {
            IsBusy = false;
        }
    }

    [RelayCommand]
    private async Task RefreshTransfers()
    {
        await LoadTransfers();
    }

    private static Task ShowAlert(string message)
    {
        var page = Application.Current?.Windows.FirstOrDefault()?.Page;
        return page is null ? Task.CompletedTask : page.DisplayAlertAsync("Transfers", message, "OK");
    }
}
