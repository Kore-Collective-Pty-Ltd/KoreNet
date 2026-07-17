using Grpc.Core;
using KoreGlobal.Module.Protos;
using static KoreGlobal.Module.Protos.KoreGlobalService;

namespace KoreGlobal.Module.Services;

/// <summary>
/// gRPC adapter for KoreGlobalService.
/// Fail-gated: validates all inputs, delegates to domain service, propagates errors as RpcException.
/// No in-memory storage. No hardcoded values.
/// </summary>
public sealed class KoreGlobalGrpcService : KoreGlobalServiceBase
{
    private readonly IKoreGlobalService _service;
    private readonly ILogger<KoreGlobalGrpcService> _logger;

    public KoreGlobalGrpcService(IKoreGlobalService service, ILogger<KoreGlobalGrpcService> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<RouteResponse> Route(Protos.RouteRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.Token))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Token is required."));
        if (string.IsNullOrWhiteSpace(request.AuditId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "AuditId is required."));

        try
        {
            var result = await _service.RouteAndBroadcastAsync(
                request.Token, request.AuditId, request.Flows.ToArray());
            return new RouteResponse { PostId = result.PostId, Status = result.Status };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KoreGlobalGrpcService.Route failed");
            throw new RpcException(new Status(StatusCode.Internal, $"Route failed: {ex.Message}"));
        }
    }

    public override async Task<BroadcastResponse> Broadcast(Protos.BroadcastRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.Token))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Token is required."));

        try
        {
            var result = await _service.BroadcastAsync(
                request.Token, request.AuditSignature,
                request.Flows.ToArray(), request.Priority, request.MirrorRetry);
            return new BroadcastResponse { PostId = result.PostId, Status = result.Status };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KoreGlobalGrpcService.Broadcast failed");
            throw new RpcException(new Status(StatusCode.Internal, $"Broadcast failed: {ex.Message}"));
        }
    }

    public override async Task<GetRoutesResponse> GetRoutes(GetRoutesRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        try
        {
            var routes = await _service.GetRoutesAsync();
            var response = new GetRoutesResponse();
            foreach (var r in routes)
                response.Routes.Add(new Protos.RouteInfo { RouteId = r.RouteId, Type = r.Type, Destination = r.Destination, Enabled = r.Enabled });
            return response;
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KoreGlobalGrpcService.GetRoutes failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetRoutes failed: {ex.Message}"));
        }
    }

    public override async Task<GetPostResponse> GetPost(GetPostRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.PostId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "PostId is required."));
        try
        {
            var post = await _service.GetPostAsync(request.PostId);
            if (post is null)
                throw new RpcException(new Status(StatusCode.NotFound, $"Post '{request.PostId}' not found."));
            return new GetPostResponse { Id = post.PostId, Status = post.Status, TokenId = post.TokenId ?? string.Empty, Route = post.Route ?? string.Empty };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KoreGlobalGrpcService.GetPost failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetPost failed: {ex.Message}"));
        }
    }
}
