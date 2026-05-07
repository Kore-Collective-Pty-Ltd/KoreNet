using Grpc.Core;
using KoreSettlement.Module.Protos;
using static KoreSettlement.Module.Protos.PostPaymentReportService;

namespace KoreSettlement.Module.Services;

/// <summary>
/// gRPC adapter for PostPaymentReportService.
/// Fail-gated: validates all inputs, delegates to domain service, propagates errors as RpcException.
/// No in-memory storage. No hardcoded values.
/// </summary>
public sealed class PostPaymentReportGrpcService : PostPaymentReportServiceBase
{
    private readonly IPostPaymentReportService _service;
    private readonly ILogger<PostPaymentReportGrpcService> _logger;

    public PostPaymentReportGrpcService(IPostPaymentReportService service, ILogger<PostPaymentReportGrpcService> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<GenerateReportResponse> GenerateReport(GenerateReportRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.PaymentId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "PaymentId is required."));

        try
        {
            var result = await _service.GenerateReportAsync(request.PaymentId, request.ReportType);
            return new GenerateReportResponse
            {
                ReportId = result.ReportId,
                Status = result.Status,
                ReportUrl = result.ReportUrl ?? string.Empty,
                GeneratedAt = result.GeneratedAt.ToString("O")
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GenerateReport failed for payment {PaymentId}", request.PaymentId);
            throw new RpcException(new Status(StatusCode.Internal, $"GenerateReport failed: {ex.Message}"));
        }
    }

    public override async Task<GetReportResponse> GetReport(GetReportRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.ReportId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "ReportId is required."));

        try
        {
            var result = await _service.GetReportAsync(request.ReportId);
            if (result is null)
                throw new RpcException(new Status(StatusCode.NotFound, $"Report '{request.ReportId}' not found."));
            return result;
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GetReport failed for {ReportId}", request.ReportId);
            throw new RpcException(new Status(StatusCode.Internal, $"GetReport failed: {ex.Message}"));
        }
    }
}
