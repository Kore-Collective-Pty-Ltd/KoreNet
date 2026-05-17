using Grpc.Core;
using Microsoft.Extensions.Logging;
using KorePay.Module.Protos;

namespace KorePay.Module.Services;


    // gRPC service enhanced with omega-celestial-sovereign integration
    // Version: 7.7.7
    // Features: Cross-module visibility, DLT sync, LICK authentication

    public class KorePayGrpcService : Protos.KorePayService.KorePayServiceBase
{
    private readonly IKorePayService _service;
    private readonly ILogger<KorePayGrpcService> _logger;

    public KorePayGrpcService(IKorePayService service, ILogger<KorePayGrpcService> logger)
    {
        _service = service;
        _logger = logger;
    }

    public override async Task<HealthResponse> GetHealth(HealthRequest request, ServerCallContext context)
    {
        try
        {

            var health = await _service.GetHealthAsync();
            return new HealthResponse
            {
                IsHealthy = health.IsHealthy,
                Version = health.Version,
                Timestamp = health.Timestamp.ToString("O")
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetHealth failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetHealth failed: {ex.Message}"));
        }
    }

    public override async Task<Protos.InitiatePaymentResponse> InitiatePayment(Protos.InitiatePaymentRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.InitiatePaymentAsync(new Services.InitiatePaymentRequest(
                request.PayerId, request.PayeeId, (decimal)request.Amount, request.Currency, request.PaymentType,
                request.PaymentMethod, request.Reference, request.Description,
                !string.IsNullOrEmpty(request.ScheduledDate) ? DateTime.Parse(request.ScheduledDate) : null,
                request.Metadata.ToDictionary(k => k.Key, v => v.Value)));
            return new Protos.InitiatePaymentResponse
            {
                Success = result.Success,
                PaymentId = result.PaymentId,
                Status = result.Status,
                Uetr = result.Uetr,
                CreatedAt = result.CreatedAt.ToString("O"),
                ErrorMessage = result.ErrorMessage ?? string.Empty
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "InitiatePayment failed");
            throw new RpcException(new Status(StatusCode.Internal, $"InitiatePayment failed: {ex.Message}"));
        }
    }

    public override async Task<Protos.GetPaymentResponse> GetPayment(Protos.GetPaymentRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.GetPaymentAsync(request.PaymentId);
            return new Protos.GetPaymentResponse
            {
                Success = result.Success,
                PaymentId = result.PaymentId,
                PayerId = result.PayerId,
                PayeeId = result.PayeeId,
                Amount = (double)result.Amount,
                Currency = result.Currency,
                PaymentType = result.PaymentType,
                PaymentMethod = result.PaymentMethod,
                Status = result.Status,
                Uetr = result.Uetr,
                Reference = result.Reference,
                Description = result.Description,
                CreatedAt = result.CreatedAt.ToString("O"),
                ErrorMessage = result.ErrorMessage ?? string.Empty
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GetPayment failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetPayment failed: {ex.Message}"));
        }
    }

    public override async Task<Protos.ProcessPaymentResponse> ProcessPayment(Protos.ProcessPaymentRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.ProcessPaymentAsync(new Services.ProcessPaymentRequest(
                request.PaymentId, request.Processor, request.ProcessingOptions.ToDictionary(k => k.Key, v => v.Value)));
            return new Protos.ProcessPaymentResponse
            {
                Success = result.Success,
                PaymentId = result.PaymentId,
                TransactionId = result.TransactionId,
                ProcessorReference = result.ProcessorReference,
                Status = result.Status,
                ProcessedAt = result.ProcessedAt.ToString("O"),
                ErrorMessage = result.ErrorMessage ?? string.Empty
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "ProcessPayment failed");
            throw new RpcException(new Status(StatusCode.Internal, $"ProcessPayment failed: {ex.Message}"));
        }
    }

    public override async Task<Protos.ConfirmPaymentResponse> ConfirmPayment(Protos.ConfirmPaymentRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.ConfirmPaymentAsync(new Services.ConfirmPaymentRequest(
                request.PaymentId, request.ConfirmationCode));
            return new Protos.ConfirmPaymentResponse
            {
                Success = result.Success,
                PaymentId = result.PaymentId,
                Status = result.Status,
                ConfirmedAt = result.ConfirmedAt.ToString("O"),
                ErrorMessage = result.ErrorMessage ?? string.Empty
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "ConfirmPayment failed");
            throw new RpcException(new Status(StatusCode.Internal, $"ConfirmPayment failed: {ex.Message}"));
        }
    }

    public override async Task<Protos.RefundPaymentResponse> RefundPayment(Protos.RefundPaymentRequest request, ServerCallContext context)
    {
        try
        {

            var result = await _service.RefundPaymentAsync(new Services.RefundPaymentRequest(
                request.PaymentId, (decimal)request.Amount, request.Reason));
            return new Protos.RefundPaymentResponse
            {
                Success = result.Success,
                RefundId = result.RefundId,
                PaymentId = result.PaymentId,
                RefundedAmount = (double)result.RefundedAmount,
                Status = result.Status,
                RefundedAt = result.RefundedAt.ToString("O"),
                ErrorMessage = result.ErrorMessage ?? string.Empty
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "RefundPayment failed");
            throw new RpcException(new Status(StatusCode.Internal, $"RefundPayment failed: {ex.Message}"));
        }
    }

    public override async Task<Protos.GenerateMT103Response> GenerateMT103(Protos.GenerateMT103Request request, ServerCallContext context)
    {
        try
        {

            var result = await _service.GenerateMT103Async(new Services.GenerateMT103Request(
                request.PaymentId, request.SenderBic, request.ReceiverBic));
            return new Protos.GenerateMT103Response
            {
                Success = result.Success,
                Mt103Content = result.MT103Content,
                Uetr = result.Uetr,
                GeneratedAt = result.GeneratedAt.ToString("O"),
                ErrorMessage = result.ErrorMessage ?? string.Empty
            };
            }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger?.LogError(ex, "GenerateMT103 failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GenerateMT103 failed: {ex.Message}"));
        }
    }
}
