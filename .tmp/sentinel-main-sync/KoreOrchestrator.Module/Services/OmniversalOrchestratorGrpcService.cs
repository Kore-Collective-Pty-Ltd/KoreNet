using Fabric.Data.Protos.Omniversal;
using Grpc.Core;
using Microsoft.Extensions.Logging;

namespace KoreOrchestrator.Module.Services;


    // gRPC service enhanced with omega-celestial-sovereign integration
    // Version: 7.7.7
    // Features: Cross-module visibility, DLT sync, LICK authentication

    public class OmniversalOrchestratorGrpcService : OmniversalOrchestrator.OmniversalOrchestratorBase
{
    private readonly IOmniversalOrchestrationService _orchestrationService;
    private readonly ILogger<OmniversalOrchestratorGrpcService> _logger;

    public OmniversalOrchestratorGrpcService(
        IOmniversalOrchestrationService orchestrationService,
        ILogger<OmniversalOrchestratorGrpcService> logger)
    {
        _orchestrationService = orchestrationService;
        _logger = logger;
    }

    public override async Task<E2EPaymentResponse> ExecuteE2EPayment(E2EPaymentRequest request, ServerCallContext context)
    {
        if (request is null) throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.KoreId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "KoreId is required."));
        try
        {
            _logger.LogInformation("gRPC: ExecuteE2EPayment called for KoreId: {KoreId}", request.KoreId);
            return await _orchestrationService.ExecuteE2EPaymentAsync(request, context.CancellationToken);
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "gRPC: ExecuteE2EPayment failed for KoreId: {KoreId}", request.KoreId);
            throw new RpcException(new Status(StatusCode.Internal, $"E2E payment execution failed: {ex.Message}"));
        }
    }

    public override async Task<PaymentStatusResponse> GetPaymentStatus(PaymentStatusRequest request, ServerCallContext context)
    {
        if (request is null) throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.KoreId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "KoreId is required."));
        try
        {
            _logger.LogInformation("gRPC: GetPaymentStatus called for KoreId: {KoreId}", request.KoreId);
            return await _orchestrationService.GetPaymentStatusAsync(request, context.CancellationToken);
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "gRPC: GetPaymentStatus failed for KoreId: {KoreId}", request.KoreId);
            throw new RpcException(new Status(StatusCode.Internal, $"Payment status retrieval failed: {ex.Message}"));
        }
    }

    public override async Task<KIPResyncResponse> ExecuteKIPResync(KIPResyncRequest request, ServerCallContext context)
    {
        if (request is null) throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.KoreId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "KoreId is required."));
        try
        {
            _logger.LogInformation("gRPC: ExecuteKIPResync called for KoreId: {KoreId}", request.KoreId);
            return await _orchestrationService.ExecuteKIPResyncAsync(request, context.CancellationToken);
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "gRPC: ExecuteKIPResync failed for KoreId: {KoreId}", request.KoreId);
            throw new RpcException(new Status(StatusCode.Internal, $"KIP resync failed: {ex.Message}"));
        }
    }

    public override async Task<ReportPackResponse> GenerateComprehensiveReportPack(ReportPackRequest request, ServerCallContext context)
    {
        if (request is null) throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.KoreId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "KoreId is required."));
        try
        {
            _logger.LogInformation("gRPC: GenerateComprehensiveReportPack called for KoreId: {KoreId}", request.KoreId);
            return await _orchestrationService.GenerateComprehensiveReportPackAsync(request, context.CancellationToken);
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "gRPC: GenerateComprehensiveReportPack failed for KoreId: {KoreId}", request.KoreId);
            throw new RpcException(new Status(StatusCode.Internal, $"Report pack generation failed: {ex.Message}"));
        }
    }

    public override async Task<PersonaValidationResponse> ValidatePersonaAccess(PersonaValidationRequest request, ServerCallContext context)
    {
        if (request is null) throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.KoreId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "KoreId is required."));
        try
        {
            _logger.LogInformation("gRPC: ValidatePersonaAccess called for KoreId: {KoreId}", request.KoreId);
            return await _orchestrationService.ValidatePersonaAccessAsync(request, context.CancellationToken);
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "gRPC: ValidatePersonaAccess failed for KoreId: {KoreId}", request.KoreId);
            throw new RpcException(new Status(StatusCode.Internal, $"Persona validation failed: {ex.Message}"));
        }
    }
}
