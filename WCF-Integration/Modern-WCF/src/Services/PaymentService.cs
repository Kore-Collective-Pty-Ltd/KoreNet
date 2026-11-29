using CoreWCF;
using KoreNet.WCF.Infrastructure;
using Microsoft.Extensions.Logging;

namespace KoreNet.WCF.Services;

[ServiceBehavior(IncludeExceptionDetailInFaults = true)]
public class PaymentService : IPaymentService
{
    private readonly ILogger<PaymentService> _logger;
    private readonly IPaymentProcessingService _paymentProcessing;
    
    public PaymentService(
        ILogger<PaymentService> logger,
        IPaymentProcessingService paymentProcessing)
    {
        _logger = logger;
        _paymentProcessing = paymentProcessing;
    }
    
    public async Task<PaymentExecutionResponse> ExecutePaymentAsync(PaymentExecutionRequest request)
    {
        try
        {
            _logger.LogInformation("Executing {Type} payment: {Amount} {Currency}",
                request.PaymentType, request.Amount, request.Currency);
            
            var paymentRequest = new PaymentRequest
            {
                FromVaultId = request.FromVaultId,
                ToAccountNumber = request.ToAccountNumber,
                Amount = request.Amount,
                Currency = request.Currency,
                Reference = request.Reference,
                PaymentType = request.PaymentType,
                GeneratePDF = request.GenerateDocuments,
                SwiftFields = request.SwiftFields
            };
            
            var result = await _paymentProcessing.ProcessPaymentAsync(paymentRequest);
            
            return new PaymentExecutionResponse
            {
                Success = result.Success,
                PaymentId = result.PaymentId,
                Status = result.Status,
                TransactionReference = result.TransactionReference,
                SwiftMT103 = result.SwiftMT103,
                PaymentPDF = result.PaymentPDF,
                ProcessedAt = result.ProcessedAt,
                Message = result.Success ? "Payment processed successfully" : result.Status
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error executing payment");
            throw;
        }
    }
    
    public async Task<PaymentStatusResponse> GetPaymentStatusAsync(GetPaymentStatusRequest request)
    {
        try
        {
            return new PaymentStatusResponse
            {
                Success = true,
                PaymentId = request.PaymentId,
                // TRUTH-ADOPT: this endpoint has no settlement-evidence lookup —
                // it previously fabricated "Completed". Report the truthful
                // unknown status until an evidence-backed status source exists.
                Status = "Unknown",
                CompletedAt = null,
                Message = "Status lookup is not backed by settlement evidence; outcome is unknown."
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error getting payment status");
            throw;
        }
    }
    
    public async Task<PaymentDocumentResponse> GetPaymentDocumentAsync(GetPaymentDocumentRequest request)
    {
        try
        {
            var documentData = await _paymentProcessing.GeneratePaymentPDFAsync(request.PaymentId ?? "");
            
            return new PaymentDocumentResponse
            {
                Success = true,
                DocumentType = request.DocumentType,
                DocumentData = documentData,
                Message = "Document generated successfully"
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error generating payment document");
            throw;
        }
    }
}
