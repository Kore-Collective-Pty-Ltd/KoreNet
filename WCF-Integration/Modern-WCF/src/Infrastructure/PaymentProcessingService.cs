using KoreNet.WCF.Services;
using Microsoft.Extensions.Logging;
using System.Text;

namespace KoreNet.WCF.Infrastructure;

public class PaymentProcessingService : IPaymentProcessingService
{
    private readonly ILogger<PaymentProcessingService> _logger;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly ILickAuthenticationService _lickAuth;
    private readonly IRabbitMQService _rabbitMQ;
    
    public PaymentProcessingService(
        ILogger<PaymentProcessingService> logger,
        IHttpClientFactory httpClientFactory,
        ILickAuthenticationService lickAuth,
        IRabbitMQService rabbitMQ)
    {
        _logger = logger;
        _httpClientFactory = httpClientFactory;
        _lickAuth = lickAuth;
        _rabbitMQ = rabbitMQ;
    }
    
    public async Task<PaymentResponse> ProcessPaymentAsync(PaymentRequest request)
    {
        string? truthExecutionId = null;
        try
        {
            _logger.LogInformation("Processing {Type} payment: {Amount} {Currency}",
                request.PaymentType, request.Amount, request.Currency);
            
            var transactionId = $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid().ToString("N")[..12].ToUpperInvariant()}";

            // TRUTH-ADOPT: durable internal-outcome decision + payment-identity
            // dedupe before the KoreNetAPI submission. Fail closed on denial.
            var instructionHash = WcfTruthGuards.InstructionHash(request);
            var paymentKey = string.IsNullOrWhiteSpace(request.Reference)
                ? $"WCF-{instructionHash[..16]}"
                : $"WCF-REF-{request.Reference}";
            var truthGate = await WcfTruthGuards.GateAsync(
                paymentKey, instructionHash, request.Amount, request.Currency ?? string.Empty, CancellationToken.None);
            if (!truthGate.Granted)
            {
                return new PaymentResponse
                {
                    Success = false,
                    Status = $"Failed: settlement-truth gate denied — {truthGate.Detail}",
                    ProcessedAt = DateTime.UtcNow
                };
            }
            truthExecutionId = truthGate.ExecutionId;

            string? mt103 = null;
            if (request.PaymentType?.ToUpperInvariant() == "SWIFT")
            {
                mt103 = await GenerateSWIFTMT103Async(request, transactionId);
            }
            
            var client = _httpClientFactory.CreateClient("KoreNetAPI");
            
            var requestPayload = new
            {
                fromVaultId = request.FromVaultId,
                toAccountNumber = request.ToAccountNumber,
                amount = request.Amount,
                currency = request.Currency,
                reference = request.Reference ?? $"WCF-Payment-{transactionId}",
                paymentType = request.PaymentType,
                swiftFields = request.SwiftFields
            };
            
            var json = System.Text.Json.JsonSerializer.Serialize(requestPayload);
            var (signature, timestamp) = await _lickAuth.GenerateSignatureAsync(json);
            
            var requestMessage = new HttpRequestMessage(HttpMethod.Post, "/api/v1/payments/process");
            requestMessage.Headers.Add("x-lick-sig", signature);
            requestMessage.Headers.Add("x-lick-ts", timestamp);
            requestMessage.Content = new StringContent(json, Encoding.UTF8, "application/json");
            
            var response = await client.SendAsync(requestMessage);

            byte[]? pdfData = null;
            if (request.GeneratePDF)
            {
                pdfData = await GeneratePaymentPDFAsync(transactionId);
            }

            if (response.IsSuccessStatusCode)
            {
                // TRUTH-ADOPT: KoreNetAPI 2xx is a submission acknowledgement
                // (TransportAck) at most — never beneficiary credit. The
                // truthful status is "Submitted"; "Completed" requires
                // authenticated end-to-end settlement evidence this path
                // does not have.
                await WcfTruthGuards.RecordTransportAckAsync(
                    paymentKey, request.Amount, request.Currency ?? string.Empty, instructionHash, CancellationToken.None);
                await WcfTruthGuards.CompleteAsync(truthExecutionId, instructionHash, CancellationToken.None);

                // TRUTH-ADOPT: "payments.completed" may only be published on a
                // successful submission — previously it fired unconditionally,
                // including on API failure.
                await _rabbitMQ.PublishAsync("payments.completed", new
                {
                    TransactionId = transactionId,
                    Amount = request.Amount,
                    Currency = request.Currency,
                    PaymentType = request.PaymentType,
                    Status = "Submitted",
                    Timestamp = DateTime.UtcNow
                });

                return new PaymentResponse
                {
                    Success = true,
                    PaymentId = transactionId,
                    TransactionReference = request.Reference,
                    Status = "Submitted",
                    SwiftMT103 = mt103,
                    PaymentPDF = pdfData,
                    ProcessedAt = DateTime.UtcNow
                };
            }
            else
            {
                // Definitive API rejection — release the dedupe slot.
                await WcfTruthGuards.MarkFailedAsync(truthExecutionId, CancellationToken.None);
                return new PaymentResponse
                {
                    Success = false,
                    Status = $"Failed: {response.StatusCode}",
                    ProcessedAt = DateTime.UtcNow
                };
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing payment");
            // TRUTH-ADOPT: ambiguous submission outcome — mark indeterminate so
            // re-submission stays blocked until resolved with evidence.
            if (truthExecutionId is not null)
            {
                await WcfTruthGuards.DuplicateExecutions.MarkIndeterminateAsync(truthExecutionId, CancellationToken.None);
            }
            throw;
        }
    }
    
    public async Task<byte[]> GeneratePaymentPDFAsync(string paymentId)
    {
        _logger.LogInformation("Generating PDF for payment {PaymentId}", paymentId);
        
        
        var pdfContent = $"Payment Receipt\nTransaction ID: {paymentId}\nDate: {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss UTC}";
        return Encoding.UTF8.GetBytes(pdfContent);
    }
    
    public async Task<string> GenerateSWIFTMT103Async(PaymentRequest request, string transactionId)
    {
        // TRUTH-ADOPT: this method only renders the MT103 instruction document.
        // It is not evidence of submission or settlement — the dedupe gate,
        // evidence record and outcome decision all live in
        // ProcessPaymentAsync, the sole caller on the money path.
        var mt103 = new StringBuilder();
        mt103.AppendLine("{1:F01KORENETZAXXX0000000000}");
        mt103.AppendLine("{2:O1031234567890KORENETZAXXX0000000000}");
        mt103.AppendLine("{3:{108:MT103}}");
        mt103.AppendLine("{4:");
        mt103.AppendLine($":20:{transactionId}");
        mt103.AppendLine($":23B:CRED");
        mt103.AppendLine($":32A:{DateTime.UtcNow:yyMMdd}{request.Currency}{request.Amount:F2}");
        mt103.AppendLine($":50K:/{request.FromVaultId}");
        mt103.AppendLine($"KoreNet Vault");
        mt103.AppendLine($":59:/{request.ToAccountNumber}");
        mt103.AppendLine($"Beneficiary");
        mt103.AppendLine($":70:{request.Reference ?? "Payment via WCF"}");
        mt103.AppendLine($":71A:SHA");
        mt103.AppendLine("-}");
        
        return mt103.ToString();
    }
}
