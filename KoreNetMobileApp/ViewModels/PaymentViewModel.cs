using System.Collections.ObjectModel;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using KoreNetMobileApp.Models;
using KoreNetMobileApp.Services;

namespace KoreNetMobileApp.ViewModels;

public partial class PaymentViewModel : ObservableObject
{
    private readonly IPaymentService _paymentService;
    private readonly IVaultService _vaultService;
    private readonly IAuthenticationService _authService;
    private readonly IPdfGenerationService _pdfService;

    [ObservableProperty]
    private bool _isBusy;

    [ObservableProperty]
    private Guid _selectedVaultId;

    [ObservableProperty]
    private string _toAddress = string.Empty;

    [ObservableProperty]
    private decimal _amount;

    [ObservableProperty]
    private string _selectedCurrency = "USD";

    [ObservableProperty]
    private string _paymentType = "Transfer";

    [ObservableProperty]
    private bool _isSuperAdmin;

    public ObservableCollection<Payment> Payments { get; } = new();
    public ObservableCollection<Vault> Vaults { get; } = new();
    public ObservableCollection<string> Currencies { get; } = new() { "EUR", "USD", "ZAR", "USDT", "USDC", "BTC", "ETH", "BNB", "SOL" };
    public ObservableCollection<string> PaymentTypes { get; } = new() { "Transfer", "Payment", "Withdrawal", "Deposit" };

    public PaymentViewModel(IPaymentService paymentService, IVaultService vaultService, IAuthenticationService authService, IPdfGenerationService pdfService)
    {
        _paymentService = paymentService;
        _vaultService = vaultService;
        _authService = authService;
        _pdfService = pdfService;
    }

    [RelayCommand]
    private async Task LoadPayments()
    {
        if (IsBusy) return;

        IsBusy = true;
        try
        {
            var user = await _authService.GetCurrentUserAsync();
            IsSuperAdmin = user?.IsSuperAdmin ?? false;

            var payments = await _paymentService.GetAllPaymentsAsync();

            Payments.Clear();
            foreach (var payment in payments)
            {
                Payments.Add(payment);
            }

            var vaults = await _vaultService.GetAllVaultsAsync();
            Vaults.Clear();
            foreach (var vault in vaults)
            {
                Vaults.Add(vault);
            }
        }
        catch (Exception ex)
        {
            await ShowAlert($"Error loading payments: {ex.Message}");
        }
        finally
        {
            IsBusy = false;
        }
    }

    [RelayCommand]
    private async Task CreatePayment()
    {
        if (SelectedVaultId == Guid.Empty || string.IsNullOrWhiteSpace(ToAddress) || Amount <= 0)
        {
            await ShowAlert("Please fill in all required fields");
            return;
        }

        IsBusy = true;
        try
        {
            var payment = await _paymentService.CreatePaymentAsync(
                SelectedVaultId,
                ToAddress,
                Amount,
                SelectedCurrency,
                PaymentType
            );

            if (payment != null)
            {
                Payments.Insert(0, payment);

                var kipPath = await _pdfService.GenerateComprehensiveKipPackAsync(payment);
                if (!string.IsNullOrEmpty(kipPath))
                {
                    await ShowAlert($"Payment created with KIP pack: {Path.GetFileName(kipPath)}");
                    await Share.RequestAsync(new ShareFileRequest
                    {
                        Title = "Share KIP Pack",
                        File = new ShareFile(kipPath)
                    });
                }
                else
                {
                    await ShowAlert("Payment created successfully");
                }

                ToAddress = string.Empty;
                Amount = 0;
            }
            else
            {
                await ShowAlert("Failed to create payment");
            }
        }
        catch (Exception ex)
        {
            await ShowAlert($"Error creating payment: {ex.Message}");
        }
        finally
        {
            IsBusy = false;
        }
    }

    [RelayCommand]
    private async Task DownloadPaymentPdf(Payment payment)
    {
        if (string.IsNullOrEmpty(payment.PdfUrl)) return;

        IsBusy = true;
        try
        {
            var pdfPath = await _pdfService.GeneratePaymentProofPdfAsync(payment);
            if (!string.IsNullOrEmpty(pdfPath))
            {
                await Share.RequestAsync(new ShareFileRequest
                {
                    Title = "Share Payment Proof",
                    File = new ShareFile(pdfPath)
                });
            }
        }
        catch (Exception ex)
        {
            await ShowAlert($"Error downloading PDF: {ex.Message}");
        }
        finally
        {
            IsBusy = false;
        }
    }

    [RelayCommand]
    private async Task RefreshPayments()
    {
        await LoadPayments();
    }

    private async Task ShowAlert(string message)
    {
        if (Application.Current?.MainPage != null)
        {
            await Application.Current.MainPage.DisplayAlert("Payments", message, "OK");
        }
    }
}
