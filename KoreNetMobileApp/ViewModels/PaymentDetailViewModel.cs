using System.Collections.ObjectModel;
using CommunityToolkit.Mvvm.ComponentModel;
using CommunityToolkit.Mvvm.Input;
using KoreNetMobileApp.Models;
using KoreNetMobileApp.Services;

namespace KoreNetMobileApp.ViewModels;

/// <summary>
/// Payment detail — lifecycle timeline, canonical status, provenance and the
/// four evidence quadrants (source / destination / settlement / reconciliation).
/// Missing evidence is shown as "not available", never implied.
/// </summary>
[QueryProperty(nameof(PaymentId), "paymentId")]
public partial class PaymentDetailViewModel : ViewModelBase
{
    private readonly IPaymentService _payments;
    private readonly IKoreNetApiService _api;
    private readonly IPdfGenerationService _pdf;

    public PaymentDetailViewModel(IPaymentService payments, IKoreNetApiService api, IPdfGenerationService pdf)
    {
        _payments = payments;
        _api = api;
        _pdf = pdf;
    }

    [ObservableProperty] private string _paymentId = string.Empty;
    [ObservableProperty] private Payment? _payment;
    [ObservableProperty] private PaymentConfirmation? _confirmation;
    [ObservableProperty] private PaymentStatusDescriptor? _status;
    [ObservableProperty] private string _provenanceLabel = string.Empty;
    [ObservableProperty] private bool _hasPayment;

    public ObservableCollection<StatusTransition> Timeline { get; } = new();

    partial void OnPaymentIdChanged(string value)
    {
        if (Guid.TryParse(value, out _)) _ = LoadAsync();
        else ErrorMessage = "Invalid payment reference.";
    }

    partial void OnPaymentChanged(Payment? value)
    {
        HasPayment = value is not null;
        if (value is null) return;
        Status = value.StatusInfo;
        ProvenanceLabel = value.ProvenanceLabel;
        Timeline.Clear();
        foreach (var t in value.Transitions) Timeline.Add(t);
    }

    [RelayCommand]
    private async Task LoadAsync()
    {
        if (IsBusy || !Guid.TryParse(PaymentId, out var id)) return;
        try
        {
            IsBusy = true;
            ErrorMessage = string.Empty;

            var payment = await _payments.GetPaymentByIdAsync(id);
            if (payment is null)
            {
                ErrorMessage = "Payment not found or not accessible.";
                return;
            }
            Payment = payment;

            // Evidence is supplementary — a failure here degrades the quadrant
            // labels, not the payment record itself.
            var confirmation = await _api.GetPaymentConfirmationAsync(payment.KoreId);
            Confirmation = confirmation.Success ? confirmation.Data : null;
        }
        catch (Exception ex)
        {
            ErrorMessage = $"Could not load payment detail: {ex.Message}";
        }
        finally
        {
            IsBusy = false;
        }
    }

    /// <summary>
    /// Downloads the server-issued receipt when one exists. If the backend has
    /// not issued a document, offers a watermarked internal record copy — the
    /// app never generates proof.
    /// </summary>
    [RelayCommand]
    private async Task DownloadReceiptAsync()
    {
        if (Payment is null || IsBusy) return;
        try
        {
            IsBusy = true;
            if (!string.IsNullOrWhiteSpace(Payment.PdfUrl))
            {
                var bytes = await _api.DownloadDocumentAsync(Payment.PdfUrl);
                if (bytes is null)
                {
                    await ShowError("The server-issued receipt could not be retrieved.");
                    return;
                }

                var path = Path.Combine(FileSystem.AppDataDirectory, "documents",
                    $"receipt_{Payment.KoreId ?? Payment.Id.ToString()}.pdf");
                Directory.CreateDirectory(Path.GetDirectoryName(path)!);
                await File.WriteAllBytesAsync(path, bytes);
                await Launcher.Default.OpenAsync(new OpenFileRequest("Payment receipt", new ReadOnlyFile(path)));
                return;
            }

            var page = Application.Current?.Windows.FirstOrDefault()?.Page;
            var useCopy = page is not null && await page.DisplayAlertAsync(
                "No server receipt",
                "No server-issued receipt exists for this payment yet. You can save a watermarked internal record copy — it is NOT a bank confirmation or proof of settlement.",
                "Save internal copy", "Cancel");
            if (!useCopy) return;

            var copy = await _pdf.GeneratePaymentSummaryPdfAsync(Payment);
            if (copy is null)
            {
                await ShowError("Could not create the internal record copy.");
                return;
            }
            await ShowAlert("Internal record copy", $"Saved to {copy}");
        }
        catch (Exception ex)
        {
            await ShowError($"Receipt download failed: {ex.Message}");
        }
        finally
        {
            IsBusy = false;
        }
    }
}
