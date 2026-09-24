using Grpc.Core;
using KoreSettlement.Proto;
using Microsoft.Extensions.Logging;
using static KoreSettlement.Proto.PostPaymentReportService;

namespace KoreSettlement.Module.Services;

public interface IPostPaymentReportService
{
    Task<GeneratePostPaymentReportResponse> GeneratePostPaymentReportAsync(string uetr, string pid, bool forceComplete);
}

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

    public override async Task<GeneratePostPaymentReportResponse> GeneratePostPaymentReport(
        GeneratePostPaymentReportRequest request,
        ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.Uetr))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "UETR is required."));

        try
        {
            _logger.LogInformation(
                "GeneratePostPaymentReport called for uetr={Uetr}, pid={Pid}, forceComplete={ForceComplete}",
                request.Uetr, request.Pid, request.ForceComplete);

            var result = await _service.GeneratePostPaymentReportAsync(request.Uetr, request.Pid, request.ForceComplete);
            return result;
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GeneratePostPaymentReport failed for UETR {Uetr}", request.Uetr);
            throw new RpcException(new Status(StatusCode.Internal, $"GeneratePostPaymentReport failed: {ex.Message}"));
        }
    }
}
