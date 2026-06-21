using Microsoft.Extensions.Logging;
using Sentinel.Core.Models;

namespace Sentinel.Core.Services;

public interface IPaymentRoutingService
{
    Task<PaymentResult> RoutePayment(MultiDestinationPaymentRequest request);
    Task<PaymentStatus> GetPaymentStatus(string paymentId, string destination);
    Task<List<string>> GetSupportedDestinations();
}

public class PaymentRoutingService : IPaymentRoutingService
{
    private readonly ILogger<PaymentRoutingService> _logger;
    private readonly IBankOfAmericaService _bankOfAmericaService;
    private readonly ICapitecService _capitecService;
    private readonly INowPaymentsService _nowPaymentsService;
    private readonly IBarclaysQuantumService _barclaysService;

    public PaymentRoutingService(
        ILogger<PaymentRoutingService> logger,
        IBankOfAmericaService bankOfAmericaService,
        ICapitecService capitecService,
        INowPaymentsService nowPaymentsService,
        IBarclaysQuantumService barclaysService)
    {
        _logger = logger;
        _bankOfAmericaService = bankOfAmericaService;
        _capitecService = capitecService;
        _nowPaymentsService = nowPaymentsService;
        _barclaysService = barclaysService;
    }

    public async Task<PaymentResult> RoutePayment(MultiDestinationPaymentRequest request)
    {
        try
        {
            _logger.LogInformation("Routing payment of {Amount} to {Destination}", 
                request.Amount, request.Destination);

            if (!await ValidateSignatures(request.Signatures))
                throw new UnauthorizedAccessException("Invalid signatures - requires 2 of 4 approvals from Bryan, GeneralBenjii, Lara, Luke");

            if (!await CheckWeeklyLimits(request.Amount))
                throw new InvalidOperationException("Weekly limit of 500M exceeded"); // Production: operation guard

            return request.Destination.ToLower() switch
            {
                "bank_of_america" or "boa" => await _bankOfAmericaService.ProcessPayment(new BankOfAmericaPaymentRequest
                {
                    Amount = request.Amount,
                    Currency = request.Currency,
                    DestinationAccount = request.DestinationAccount,
                    RoutingNumber = request.RoutingNumber ?? "026009593",
                    Reference = request.Reference
                }),
                "capitec" => await _capitecService.ProcessPayment(new CapitecPaymentRequest
                {
                    Amount = request.Amount,
                    Currency = request.Currency,
                    DestinationAccount = request.DestinationAccount,
                    Reference = request.Reference
                }),
                "crypto" or "cryptocurrency" or "usdt" => await ProcessCryptoPayment(request),
                "barclays" or "barclays_quantum" => await ProcessBarclaysPayment(request),
                _ => throw new NotSupportedException($"Payment destination '{request.Destination}' is not supported")
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error routing payment to {Destination}", request.Destination);
            throw;
        }
    }

    public async Task<PaymentStatus> GetPaymentStatus(string paymentId, string destination)
    {
        return destination.ToLower() switch
        {
            "bank_of_america" or "boa" => await _bankOfAmericaService.GetPaymentStatus(paymentId),
            "capitec" => await _capitecService.GetPaymentStatus(paymentId),
            "crypto" or "cryptocurrency" => await _nowPaymentsService.GetPaymentStatus(paymentId),
            _ => new PaymentStatus { PaymentId = paymentId, Status = "unknown" }
        };
    }

    public async Task<List<string>> GetSupportedDestinations()
    {
        return await Task.FromResult(new List<string>
        {
            "bank_of_america",
            "capitec", 
            "crypto",
            "barclays"
        });
    }

    private async Task<bool> ValidateSignatures(List<Sentinel.Core.Models.QuantumSignature>? signatures)
    {
        if (signatures == null || signatures.Count < 2)
            return false;

        var validSigners = new[] { "Bryan", "GeneralBenjii", "Lara", "Luke" };
        var validSignatureCount = signatures.Count(s => validSigners.Contains(s.Signer));
        
        return validSignatureCount >= 2;
    }

    private async Task<bool> CheckWeeklyLimits(decimal amount)
    {
        const decimal weeklyLimit = 500_000_000m;
        return amount <= weeklyLimit;
    }

    private async Task<PaymentResult> ProcessCryptoPayment(MultiDestinationPaymentRequest request)
    {
        var paymentId = await _nowPaymentsService.CreateUSDTPayment(request.Amount, request.DestinationAccount);
        
        return new PaymentResult
        {
            PaymentId = paymentId,
            Status = "INITIATED",
            Amount = request.Amount,
            Currency = request.Currency,
            ProcessedAt = DateTime.UtcNow
        };
    }

    private async Task<PaymentResult> ProcessBarclaysPayment(MultiDestinationPaymentRequest request)
    {
        var quantumRequest = new QuantumPaymentRequest
        {
            VaultId = request.VaultId ?? "default_vault",
            DestinationAccount = request.DestinationAccount,
            Amount = request.Amount,
            Currency = request.Currency,
            PaymentType = "quantum_transfer",
            Signatures = (request.Signatures ?? new List<Sentinel.Core.Models.QuantumSignature>())
                .Select(s => new QuantumSignature { Signer = s.Signer, Signature = s.Signature, QuantumProof = s.QuantumProof, BiometricHash = s.BiometricHash, Timestamp = s.Timestamp })
                .ToList()
        };
        
        var result = await _barclaysService.ProcessQuantumPayment(quantumRequest);
        
        return new PaymentResult
        {
            PaymentId = result.PaymentReference,
            Status = result.Status,
            Amount = result.Amount,
            Currency = result.Currency,
            ProcessedAt = result.ProcessedAt
        };
    }

}
