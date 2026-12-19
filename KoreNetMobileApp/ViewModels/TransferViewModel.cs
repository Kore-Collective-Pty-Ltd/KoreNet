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

    [ObservableProperty]
    private bool _isBusy;

    [ObservableProperty]
    private Guid _fromVaultId;

    [ObservableProperty]
    private Guid? _toVaultId;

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
            var user = await _authService.GetCurrentUserAsync();
            IsSuperAdmin = user?.IsSuperAdmin ?? false;

            var vaults = await _vaultService.GetAllVaultsAsync();
            Vaults.Clear();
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
        if (FromVaultId == Guid.Empty || Amount <= 0)
        {
            await ShowAlert("Please fill in all required fields");
            return;
        }

        if (ToVaultId == null && string.IsNullOrWhiteSpace(ToAddress))
        {
            await ShowAlert("Please specify destination vault or address");
            return;
        }

        IsBusy = true;
        try
        {
            var transfer = new Transfer
            {
                FromVaultId = FromVaultId,
                ToVaultId = ToVaultId,
                ToAddress = ToAddress,
                Amount = Amount,
                Currency = SelectedCurrency,
                Network = SelectedNetwork,
                Status = "Pending",
                CreatedAt = DateTime.UtcNow
            };

            var response = await _apiService.CreateTransferAsync(transfer);

            if (response.Success && response.Data != null)
            {
                Transfers.Insert(0, response.Data);

                if (UseEscrow)
                {
                    await _escrowService.CreateEscrowAsync(response.Data.Id, Amount, SelectedCurrency);
                }

                var pdfPath = await _pdfService.GenerateTransferProofPdfAsync(response.Data);
                if (!string.IsNullOrEmpty(pdfPath))
                {
                    await ShowAlert($"Transfer created with proof: {Path.GetFileName(pdfPath)}");
                    await Share.RequestAsync(new ShareFileRequest
                    {
                        Title = "Share Transfer Proof",
                        File = new ShareFile(pdfPath)
                    });
                }
                else
                {
                    await ShowAlert("Transfer created successfully");
                }

                ToAddress = string.Empty;
                ToVaultId = null;
                Amount = 0;
            }
            else
            {
                await ShowAlert($"Failed to create transfer: {response.Message}");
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

    private async Task ShowAlert(string message)
    {
        if (Application.Current?.MainPage != null)
        {
            await Application.Current.MainPage.DisplayAlert("Transfers", message, "OK");
        }
    }
}
