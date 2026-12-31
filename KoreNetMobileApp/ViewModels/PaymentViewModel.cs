using System.Collections.ObjectModel;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using KoreNetMobileApp.Models;
using KoreNetMobileApp.Services;
using KoreNetMobileApp.Services.Api;

namespace KoreNetMobileApp.ViewModels;

public partial class PaymentViewModel : ObservableObject
{
    private readonly IPaymentService _paymentService;
    private readonly IVaultService _vaultService;
    private readonly IAuthenticationService _authService;
    private readonly IPdfGenerationService _pdfService;

    // Stable per composer session: the idempotency scope derives from it, so a
    // retry, double-tap or process restart cannot duplicate the instruction.
    private PaymentDraft _draft = new();

    [ObservableProperty]
    private bool _isBusy;

    [ObservableProperty]
    private Vault? _selectedVault;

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

    public PaymentViewModel(IPaymentService paymentService, IVaultService vaultService,
        IAuthenticationService authService, IPdfGenerationService pdfService)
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
            Vaults.Clear();
            SelectedVault = null;
            Payments.Clear();
            var user = await _authService.GetCurrentUserAsync();
            IsSuperAdmin = user?.IsSuperAdmin ?? false;

            var errors = new List<string>();
            try
            {
                foreach (var payment in await _paymentService.GetAllPaymentsAsync()) Payments.Add(payment);
            }
            catch (InvalidOperationException ex) { errors.Add($"Payments: {ex.Message}"); }
            try
            {
                foreach (var vault in await _vaultService.GetAllVaultsAsync()) Vaults.Add(vault);
            }
            catch (InvalidOperationException ex) { errors.Add($"Vaults: {ex.Message}"); }
            if (errors.Count > 0) await ShowAlert(string.Join(Environment.NewLine, errors));
        }
        catch (Exception ex)
        {
            await ShowAlert($"Could not load payments: {ex.Message}");
        }
        finally
        {
            IsBusy = false;
        }
    }

    [RelayCommand]
    private async Task CreatePayment()
    {
        if (SelectedVault is null || string.IsNullOrWhiteSpace(ToAddress) || Amount <= 0)
        {
            await ShowAlert("Please fill in all required fields");
            return;
        }

        // Review-before-submit: show exactly what will be sent before signing.
        var vaultName = SelectedVault.Name;
        var page = Application.Current?.Windows.FirstOrDefault()?.Page;
        if (page is null) return;
        var confirmed = await page.DisplayAlertAsync(
            "Review payment",
            $"From: {vaultName}\nTo: {ToAddress}\nAmount: {Amount:N2} {SelectedCurrency}\nType: {PaymentType}\n\nSubmitting creates an instruction the backend will process. Approvals may still be required.",
            "Submit", "Cancel");
        if (!confirmed) return;

        IsBusy = true;
        try
        {
            _draft = _draft with
            {
                FromVaultId = SelectedVault.VaultId,
                ToAddress = ToAddress,
                Amount = Amount,
                Currency = SelectedCurrency,
                PaymentType = PaymentType
            };

            var result = await _paymentService.CreatePaymentAsync(_draft);

            if (result.Success && result.Data != null)
            {
                Payments.Insert(0, result.Data);
                await ShowAlert("Payment submitted. Status will update as the backend confirms each stage.");

                // Fresh draft identity for the next payment — previous scope is done.
                _draft = new PaymentDraft();
                ToAddress = string.Empty;
                Amount = 0;
            }
            else if (result.Error?.Kind == ApiErrorKind.Indeterminate)
            {
                // The instruction may already exist server-side. Resubmitting
                // the same draft scope is safe; a NEW scope would duplicate it.
                await ShowAlert(result.Error.UserMessage + $"\n\nReference: {result.Error.ReferenceId}");
            }
            else
            {
                await ShowAlert(result.Error?.UserMessage ?? "Payment could not be submitted.");
            }
        }
        finally
        {
            IsBusy = false;
        }
    }

    [RelayCommand]
    private async Task DownloadPaymentRecord(Payment payment)
    {
        IsBusy = true;
        try
        {
            var pdfPath = await _pdfService.GeneratePaymentSummaryPdfAsync(payment);
            if (!string.IsNullOrEmpty(pdfPath))
            {
                await Share.RequestAsync(new ShareFileRequest
                {
                    Title = "Share payment record (internal copy)",
                    File = new ShareFile(pdfPath)
                });
            }
            else
            {
                await ShowAlert("Record could not be generated.");
            }
        }
        finally
        {
            IsBusy = false;
        }
    }

    [RelayCommand]
    private async Task RefreshPayments() => await LoadPayments();

    [RelayCommand]
    private async Task ViewDetails(Payment payment)
    {
        if (payment is null) return;
        await Shell.Current.GoToAsync($"paymentdetail?paymentId={payment.Id}");
    }

    private static Task ShowAlert(string message)
    {
        var page = Application.Current?.Windows.FirstOrDefault()?.Page;
        return page is null ? Task.CompletedTask : page.DisplayAlertAsync("Payments", message, "OK");
    }
}
