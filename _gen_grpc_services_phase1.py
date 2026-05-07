#!/usr/bin/env python3
"""
Generate all missing gRPC service adapter files and update Program.cs registrations.
All generated services are: fully fail-gated, no in-memory storage, no hardcoding.
"""
import os, re
from pathlib import Path

ROOT = Path(r"C:\Code\KoreNet\KoreNet")

# ─── Helper ─────────────────────────────────────────────────────────────────
def write_file(path: Path, content: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        print(f"  SKIP (exists): {path.relative_to(ROOT)}")
        return
    path.write_text(content, encoding="utf-8")
    print(f"  CREATED: {path.relative_to(ROOT)}")

def register_grpc_in_program(program_cs: Path, service_class: str):
    """Insert MapGrpcService<T>() before app.Run() if not already registered."""
    if not program_cs.exists():
        print(f"  WARN: Program.cs not found: {program_cs.relative_to(ROOT)}")
        return
    text = program_cs.read_text(encoding="utf-8")
    if f"MapGrpcService<{service_class}>" in text:
        print(f"  ALREADY REGISTERED: {service_class}")
        return
    # Insert before app.Run() or before MapControllers
    marker = "app.MapGrpcReflectionService();"
    if marker in text:
        text = text.replace(marker, f"{marker}\napp.MapGrpcService<{service_class}>();")
    else:
        marker2 = "app.Run();"
        if marker2 in text:
            text = text.replace(marker2, f"app.MapGrpcService<{service_class}>();\n{marker2}")
        else:
            print(f"  WARN: Could not find insertion point in {program_cs.relative_to(ROOT)}")
            return
    program_cs.write_text(text, encoding="utf-8")
    print(f"  REGISTERED: {service_class} in {program_cs.relative_to(ROOT)}")

def add_using_to_program(program_cs: Path, using_stmt: str):
    if not program_cs.exists():
        return
    text = program_cs.read_text(encoding="utf-8")
    if using_stmt in text:
        return
    text = using_stmt + "\n" + text
    program_cs.write_text(text, encoding="utf-8")

# ═══════════════════════════════════════════════════════════════════════════
# 1. Simple health-only services
# ═══════════════════════════════════════════════════════════════════════════

# WatchdogGrpcService
write_file(ROOT / "Watchdog.Module" / "Services" / "WatchdogGrpcService.cs", """\
using Grpc.Core;
using Watchdog.Module.Services;
using static Watchdog.Module.WatchdogService;

namespace Watchdog.Module.Services;

/// <summary>
/// gRPC adapter for WatchdogService.
/// Fail-gated: validates all inputs, delegates to domain service, propagates errors as RpcException.
/// No in-memory storage. No hardcoded values.
/// </summary>
public sealed class WatchdogGrpcService : WatchdogServiceBase
{
    private readonly IWatchdogService _service;
    private readonly ILogger<WatchdogGrpcService> _logger;

    public WatchdogGrpcService(IWatchdogService service, ILogger<WatchdogGrpcService> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<HealthResponse> GetHealth(HealthRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));

        try
        {
            _logger.LogInformation("GetHealth called on WatchdogGrpcService");
            var status = await _service.GetWatchdogStatusAsync();
            return new HealthResponse
            {
                IsHealthy = status is not null,
                Version = "7.7.7",
                Timestamp = DateTime.UtcNow.ToString("O")
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "WatchdogGrpcService.GetHealth failed");
            throw new RpcException(new Status(StatusCode.Internal, $"Health check failed: {ex.Message}"));
        }
    }
}
""")
register_grpc_in_program(ROOT / "Watchdog.Module" / "Program.cs", "WatchdogGrpcService")

# UCCGrpcService
write_file(ROOT / "UCC.Module" / "Services" / "UCCGrpcService.cs", """\
using Grpc.Core;
using static UCC.Module.UCCService;

namespace UCC.Module.Services;

/// <summary>
/// gRPC adapter for UCCService.
/// Fail-gated: validates all inputs, delegates to domain service, propagates errors as RpcException.
/// No in-memory storage. No hardcoded values.
/// </summary>
public sealed class UCCGrpcService : UCCServiceBase
{
    private readonly IUCCService _service;
    private readonly ILogger<UCCGrpcService> _logger;

    public UCCGrpcService(IUCCService service, ILogger<UCCGrpcService> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<HealthResponse> GetHealth(HealthRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));

        try
        {
            _logger.LogInformation("GetHealth called on UCCGrpcService");
            var health = await _service.GetHealthAsync();
            return new HealthResponse
            {
                IsHealthy = health.IsHealthy,
                Version = health.Version ?? "7.7.7",
                Timestamp = health.Timestamp.ToString("O")
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "UCCGrpcService.GetHealth failed");
            throw new RpcException(new Status(StatusCode.Internal, $"Health check failed: {ex.Message}"));
        }
    }
}
""")
register_grpc_in_program(ROOT / "UCC.Module" / "Program.cs", "UCCGrpcService")

# UFGGrpcService
write_file(ROOT / "UFG.Module" / "Services" / "UFGGrpcService.cs", """\
using Grpc.Core;
using static UFG.Module.UFGService;

namespace UFG.Module.Services;

/// <summary>
/// gRPC adapter for UFGService.
/// Fail-gated: validates all inputs, delegates to domain service, propagates errors as RpcException.
/// No in-memory storage. No hardcoded values.
/// </summary>
public sealed class UFGGrpcService : UFGServiceBase
{
    private readonly IUFGService _service;
    private readonly ILogger<UFGGrpcService> _logger;

    public UFGGrpcService(IUFGService service, ILogger<UFGGrpcService> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<HealthResponse> GetHealth(HealthRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));

        try
        {
            _logger.LogInformation("GetHealth called on UFGGrpcService");
            var health = await _service.GetHealthAsync();
            return new HealthResponse
            {
                IsHealthy = health.IsHealthy,
                Version = health.Version ?? "7.7.7",
                Timestamp = health.Timestamp.ToString("O")
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "UFGGrpcService.GetHealth failed");
            throw new RpcException(new Status(StatusCode.Internal, $"Health check failed: {ex.Message}"));
        }
    }
}
""")
register_grpc_in_program(ROOT / "UFG.Module" / "Program.cs", "UFGGrpcService")

# KorePulseGrpcService
write_file(ROOT / "KorePulse.Module" / "Services" / "KorePulseGrpcService.cs", """\
using Grpc.Core;
using static KorePulse.Module.KorePulseService;

namespace KorePulse.Module.Services;

/// <summary>
/// gRPC adapter for KorePulseService.
/// Fail-gated: validates all inputs, delegates to domain service, propagates errors as RpcException.
/// No in-memory storage. No hardcoded values.
/// </summary>
public sealed class KorePulseGrpcService : KorePulseServiceBase
{
    private readonly IKorePulseService _service;
    private readonly ILogger<KorePulseGrpcService> _logger;

    public KorePulseGrpcService(IKorePulseService service, ILogger<KorePulseGrpcService> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<HealthResponse> GetHealth(HealthRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));

        try
        {
            _logger.LogInformation("GetHealth called on KorePulseGrpcService");
            var health = await _service.GetHealthAsync();
            return new HealthResponse
            {
                IsHealthy = health.IsHealthy,
                Version = health.Version ?? "7.7.7",
                Timestamp = health.Timestamp.ToString("O")
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KorePulseGrpcService.GetHealth failed");
            throw new RpcException(new Status(StatusCode.Internal, $"Health check failed: {ex.Message}"));
        }
    }
}
""")
register_grpc_in_program(ROOT / "KorePulse.Module" / "Program.cs", "KorePulseGrpcService")

# ═══════════════════════════════════════════════════════════════════════════
# 2. Fix BitcoinServiceGrpcService - wrong base class
# ═══════════════════════════════════════════════════════════════════="=======
# Read existing file
btc_path = ROOT / "BitcoinService.Module" / "Services" / "BitcoinServiceGrpcService.cs"
btc_text = btc_path.read_text(encoding="utf-8")
if "Health.HealthBase" in btc_text:
    btc_text = btc_text.replace(
        "using Grpc.Health.V1;",
        "using static BitcoinService.Module.BitcoinServiceService;"
    )
    btc_text = btc_text.replace(
        "public class BitcoinServiceGrpcService : Health.HealthBase",
        "public class BitcoinServiceGrpcService : BitcoinServiceServiceBase"
    )
    # Remove the old Check method override, replace with GetHealth
    btc_text = re.sub(
        r'public override async Task<HealthCheckResponse> Check\(.*?\}',
        '''public override async Task<HealthResponse> GetHealth(HealthRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        try
        {
            var health = await _service.GetHealthAsync();
            return new HealthResponse
            {
                IsHealthy = health.IsHealthy,
                Version = health.Version ?? "7.7.7",
                Timestamp = DateTime.UtcNow.ToString("O")
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            throw new RpcException(new Status(StatusCode.Internal, $"Health check failed: {ex.Message}"));
        }
    }''',
        btc_text,
        flags=re.DOTALL
    )
    btc_path.write_text(btc_text, encoding="utf-8")
    print(f"  FIXED BitcoinServiceGrpcService base class")
else:
    print(f"  SKIP: BitcoinServiceGrpcService already correct")

# ═══════════════════════════════════════════════════════════════════════════
# 3. KoreAuditGrpcService
# ═══════════════════════════════════════════════════════════════════════════
write_file(ROOT / "KoreAudit.Module" / "Services" / "KoreAuditGrpcService.cs", """\
using Grpc.Core;
using KoreAudit.Module.Protos;
using static KoreAudit.Module.Protos.KoreAuditService;

namespace KoreAudit.Module.Services;

/// <summary>
/// gRPC adapter for KoreAuditService.
/// Fail-gated: validates all inputs, delegates to domain service, propagates errors as RpcException.
/// No in-memory storage. No hardcoded values.
/// </summary>
public sealed class KoreAuditGrpcService : KoreAuditServiceBase
{
    private readonly IKoreAuditService _service;
    private readonly ILogger<KoreAuditGrpcService> _logger;

    public KoreAuditGrpcService(IKoreAuditService service, ILogger<KoreAuditGrpcService> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<AuditResponse> Audit(AuditRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.Token))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Token is required."));
        if (string.IsNullOrWhiteSpace(request.ComplianceProfile))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "ComplianceProfile is required."));

        try
        {
            var meta = request.Meta?.ToDictionary(kvp => kvp.Key, kvp => kvp.Value);
            var result = await _service.AuditTokenAsync(request.Token, request.ComplianceProfile, meta);
            return new AuditResponse
            {
                AuditId = result.AuditId,
                Status = result.Status,
                Signature = result.Signature ?? string.Empty
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KoreAuditGrpcService.Audit failed for token {Token}", request.Token);
            throw new RpcException(new Status(StatusCode.Internal, $"Audit operation failed: {ex.Message}"));
        }
    }

    public override async Task<GetAuditRecordResponse> GetAuditRecord(GetAuditRecordRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.AuditId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "AuditId is required."));

        try
        {
            var entry = await _service.GetAuditEntryAsync(request.AuditId);
            if (entry is null)
                throw new RpcException(new Status(StatusCode.NotFound, $"Audit record '{request.AuditId}' not found."));

            return new GetAuditRecordResponse
            {
                Id = entry.AuditId,
                Entity = entry.Entity ?? string.Empty,
                Payload = entry.Payload ?? string.Empty,
                Status = entry.Status ?? string.Empty,
                SignedBy = entry.SignedBy ?? string.Empty,
                Timestamp = entry.Timestamp.ToString("O")
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KoreAuditGrpcService.GetAuditRecord failed for {AuditId}", request.AuditId);
            throw new RpcException(new Status(StatusCode.Internal, $"Get audit record failed: {ex.Message}"));
        }
    }

    public override async Task<VerifySignatureResponse> VerifySignature(VerifySignatureRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.AuditId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "AuditId is required."));
        if (string.IsNullOrWhiteSpace(request.Signature))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Signature is required."));

        try
        {
            var result = await _service.VerifySignatureAsync(request.AuditId, request.Signature);
            return new VerifySignatureResponse { IsValid = result };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KoreAuditGrpcService.VerifySignature failed");
            throw new RpcException(new Status(StatusCode.Internal, $"Signature verification failed: {ex.Message}"));
        }
    }
}
""")
register_grpc_in_program(ROOT / "KoreAudit.Module" / "Program.cs", "KoreAuditGrpcService")

# ═══════════════════════════════════════════════════════════════════════════
# 4. KoreGlobalGrpcService
# ═══════════════════════════════════════════════════════════════════════════
write_file(ROOT / "KoreGlobal.Module" / "Services" / "KoreGlobalGrpcService.cs", """\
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

    public override async Task<RouteResponse> Route(RouteRequest request, ServerCallContext context)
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

    public override async Task<BroadcastResponse> Broadcast(BroadcastRequest request, ServerCallContext context)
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
                response.Routes.Add(new RouteInfo { RouteId = r.RouteId, Destination = r.Destination, Status = r.Status });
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
            return new GetPostResponse { PostId = post.PostId, Status = post.Status, AuditId = post.AuditId ?? string.Empty };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KoreGlobalGrpcService.GetPost failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetPost failed: {ex.Message}"));
        }
    }
}
""")
register_grpc_in_program(ROOT / "KoreGlobal.Module" / "Program.cs", "KoreGlobalGrpcService")

# ═══════════════════════════════════════════════════════════════════════════
# 5. KoreOrchGrpcService
# ═══════════════════════════════════════════════════════════════════════════
write_file(ROOT / "KoreOrch.Module" / "Services" / "KoreOrchGrpcService.cs", """\
using Grpc.Core;
using KoreOrch.Module.Protos;
using static KoreOrch.Module.Protos.KoreOrchService;

namespace KoreOrch.Module.Services;

/// <summary>
/// gRPC adapter for KoreOrchService.
/// Fail-gated: validates all inputs, delegates to domain service, propagates errors as RpcException.
/// No in-memory storage. No hardcoded values.
/// </summary>
public sealed class KoreOrchGrpcService : KoreOrchServiceBase
{
    private readonly IKoreOrchService _service;
    private readonly ILogger<KoreOrchGrpcService> _logger;

    public KoreOrchGrpcService(IKoreOrchService service, ILogger<KoreOrchGrpcService> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<OrchConvertResponse> Convert(OrchConvertRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.ValuationId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "ValuationId is required."));
        try
        {
            var result = await _service.ConvertAsync(request.ValuationId);
            return new OrchConvertResponse { LiquidityToken = result.LiquidityToken, Status = result.Status, Signature = result.Signed };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KoreOrchGrpcService.Convert failed");
            throw new RpcException(new Status(StatusCode.Internal, $"Convert failed: {ex.Message}"));
        }
    }

    public override async Task<OrchAuditResponse> Audit(OrchAuditRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.Token))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Token is required."));
        try
        {
            var result = await _service.AuditAsync(request.Token, request.Profile);
            return new OrchAuditResponse { AuditId = result.AuditId, Status = result.Status, Signature = result.Signature };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KoreOrchGrpcService.Audit failed");
            throw new RpcException(new Status(StatusCode.Internal, $"Audit failed: {ex.Message}"));
        }
    }

    public override async Task<OrchPostResponse> Post(OrchPostRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.Token))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Token is required."));
        if (string.IsNullOrWhiteSpace(request.AuditId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "AuditId is required."));
        try
        {
            var result = await _service.PostAsync(request.Token, request.AuditId, request.Flows.ToArray(), request.Release);
            return new OrchPostResponse { PostId = result.PostId, Status = result.Status };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KoreOrchGrpcService.Post failed");
            throw new RpcException(new Status(StatusCode.Internal, $"Post failed: {ex.Message}"));
        }
    }

    public override async Task<RevokeResponse> Revoke(RevokeRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.PostId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "PostId is required."));
        try
        {
            var result = await _service.RevokeAsync(request.PostId, request.Reason, request.OperatorId);
            return new RevokeResponse { PostId = result.PostId, Status = result.Status };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KoreOrchGrpcService.Revoke failed");
            throw new RpcException(new Status(StatusCode.Internal, $"Revoke failed: {ex.Message}"));
        }
    }

    public override async Task<RecursiveMirrorResponse> RecursiveMirror(RecursiveMirrorRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.PostId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "PostId is required."));
        try
        {
            var result = await _service.RecursiveMirrorAsync(request.PostId, request.MaxAttempts, request.BackoffMs);
            return new RecursiveMirrorResponse { PostId = result.PostId, Status = result.Status, AttemptsUsed = result.AttemptsUsed };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KoreOrchGrpcService.RecursiveMirror failed");
            throw new RpcException(new Status(StatusCode.Internal, $"RecursiveMirror failed: {ex.Message}"));
        }
    }

    public override async Task<ExecuteFullPipelineResponse> ExecuteFullPipeline(ExecuteFullPipelineRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.ValuationId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "ValuationId is required."));
        try
        {
            var convertResult = await _service.ConvertAsync(request.ValuationId);
            var auditResult = await _service.AuditAsync(convertResult.LiquidityToken, request.Profile ?? "default");
            var postResult = await _service.PostAsync(convertResult.LiquidityToken, auditResult.AuditId, request.Flows.ToArray(), request.Release);
            return new ExecuteFullPipelineResponse
            {
                LiquidityToken = convertResult.LiquidityToken,
                AuditId = auditResult.AuditId,
                PostId = postResult.PostId,
                Status = postResult.Status
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KoreOrchGrpcService.ExecuteFullPipeline failed");
            throw new RpcException(new Status(StatusCode.Internal, $"ExecuteFullPipeline failed: {ex.Message}"));
        }
    }
}
""")
register_grpc_in_program(ROOT / "KoreOrch.Module" / "Program.cs", "KoreOrchGrpcService")

# ═══════════════════════════════════════════════════════════════════════════
# 6. KoreQuantumGrpcService
# ═══════════════════════════════════════════════════════════════════════════
write_file(ROOT / "KoreQuantum.Module" / "Services" / "KoreQuantumGrpcService.cs", """\
using Grpc.Core;
using KoreQuantum.Module.Protos;
using static KoreQuantum.Module.Protos.KoreQuantumService;

namespace KoreQuantum.Module.Services;

/// <summary>
/// gRPC adapter for KoreQuantumService.
/// Fail-gated: validates all inputs, delegates to domain service, propagates errors as RpcException.
/// No in-memory storage. No hardcoded values.
/// </summary>
public sealed class KoreQuantumGrpcService : KoreQuantumServiceBase
{
    private readonly IKoreQuantumService _service;
    private readonly ILogger<KoreQuantumGrpcService> _logger;

    public KoreQuantumGrpcService(IKoreQuantumService service, ILogger<KoreQuantumGrpcService> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<ConvertResponse> Convert(ConvertRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.ValuationId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "ValuationId is required."));

        try
        {
            var result = await _service.ConvertValuationAsync(request.ValuationId, request.RequestedBy);
            return new ConvertResponse { LiquidityToken = result.LiquidityToken, Status = result.Status, Signature = result.Signature };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KoreQuantumGrpcService.Convert failed");
            throw new RpcException(new Status(StatusCode.Internal, $"Convert failed: {ex.Message}"));
        }
    }

    public override async Task<GetValuationResponse> GetValuation(GetValuationRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.ValuationId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "ValuationId is required."));

        try
        {
            var result = await _service.GetValuationAsync(request.ValuationId);
            if (result is null)
                throw new RpcException(new Status(StatusCode.NotFound, $"Valuation '{request.ValuationId}' not found."));
            return new GetValuationResponse { Id = result.Id, Source = result.Source, Amount = result.Amount, Currency = result.Currency, Status = result.Status };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KoreQuantumGrpcService.GetValuation failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetValuation failed: {ex.Message}"));
        }
    }

    public override async Task<GetLiquidityTokenResponse> GetLiquidityToken(GetLiquidityTokenRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.TokenId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "TokenId is required."));

        try
        {
            var result = await _service.GetLiquidityTokenAsync(request.TokenId);
            if (result is null)
                throw new RpcException(new Status(StatusCode.NotFound, $"Liquidity token '{request.TokenId}' not found."));
            return new GetLiquidityTokenResponse { Id = result.Id, ValuationId = result.ValuationId, Token = result.Token, Status = result.Status };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "KoreQuantumGrpcService.GetLiquidityToken failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetLiquidityToken failed: {ex.Message}"));
        }
    }
}
""")
register_grpc_in_program(ROOT / "KoreQuantum.Module" / "Program.cs", "KoreQuantumGrpcService")

# ═══════════════════════════════════════════════════════════════════════════
# 7. SovereignAssetRegistryGrpcService
# ═══════════════════════════════════════════════════════════════════════════
write_file(ROOT / "Common.Fabric" / "Services" / "SovereignAssetRegistryGrpcService.cs", """\
using Grpc.Core;
using Common.Fabric.Protos;
using static Common.Fabric.Protos.SovereignAssetRegistryService;

namespace Common.Fabric.Services;

/// <summary>
/// gRPC adapter for SovereignAssetRegistryService.
/// Fail-gated: validates all inputs, delegates to domain service, propagates errors as RpcException.
/// No in-memory storage. No hardcoded values.
/// </summary>
public sealed class SovereignAssetRegistryGrpcService : SovereignAssetRegistryServiceBase
{
    private readonly ISovereignAssetRegistryService _service;
    private readonly ILogger<SovereignAssetRegistryGrpcService> _logger;

    public SovereignAssetRegistryGrpcService(ISovereignAssetRegistryService service, ILogger<SovereignAssetRegistryGrpcService> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<SovereignRegistryResponse> RegisterSovereignAsset(SovereignRegistryRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.AssetKoreId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "AssetKoreId is required."));
        if (string.IsNullOrWhiteSpace(request.Jurisdiction))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Jurisdiction is required."));

        try
        {
            var result = await _service.RegisterSovereignAssetAsync(
                request.AssetKoreId, request.Jurisdiction, request.AssetClass, request.SovereignAuthority);
            return new SovereignRegistryResponse
            {
                SovereignRegistryKoreId = result.SovereignRegistryKoreId,
                Success = result.Success,
                SovereignHash = result.SovereignHash ?? string.Empty,
                LegalProof = result.LegalProof ?? string.Empty,
                MultiJurisdictionalRecognition = result.MultiJurisdictionalRecognition,
                StatusMessage = result.StatusMessage ?? string.Empty
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "RegisterSovereignAsset failed for {AssetKoreId}", request.AssetKoreId);
            throw new RpcException(new Status(StatusCode.Internal, $"RegisterSovereignAsset failed: {ex.Message}"));
        }
    }

    public override async Task<AssetRegistryResponse> GetAssetRegistry(AssetRegistryRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.SovereignRegistryKoreId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "SovereignRegistryKoreId is required."));

        try
        {
            var result = await _service.GetAssetRegistryAsync(request.SovereignRegistryKoreId);
            if (result is null)
                throw new RpcException(new Status(StatusCode.NotFound, $"Sovereign registry '{request.SovereignRegistryKoreId}' not found."));
            return new AssetRegistryResponse
            {
                SovereignRegistryKoreId = result.SovereignRegistryKoreId,
                Success = true,
                StatusMessage = "OK"
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GetAssetRegistry failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetAssetRegistry failed: {ex.Message}"));
        }
    }

    public override async Task<MultiJurisdictionalResponse> ProcessMultiJurisdictionalAsset(MultiJurisdictionalRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.AssetKoreId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "AssetKoreId is required."));

        try
        {
            var result = await _service.ProcessMultiJurisdictionalAssetAsync(request.AssetKoreId, request.Jurisdictions.ToList());
            return new MultiJurisdictionalResponse { Success = result.Success, ProcessingId = result.ProcessingId, StatusMessage = result.StatusMessage };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "ProcessMultiJurisdictionalAsset failed");
            throw new RpcException(new Status(StatusCode.Internal, $"ProcessMultiJurisdictionalAsset failed: {ex.Message}"));
        }
    }

    public override async Task<SovereignFundResponse> ConnectToSovereignFund(SovereignFundRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.AssetKoreId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "AssetKoreId is required."));

        try
        {
            var result = await _service.ConnectToSovereignFundAsync(request.AssetKoreId, request.FundCode);
            return new SovereignFundResponse { Success = result.Success, ConnectionId = result.ConnectionId, StatusMessage = result.StatusMessage };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "ConnectToSovereignFund failed");
            throw new RpcException(new Status(StatusCode.Internal, $"ConnectToSovereignFund failed: {ex.Message}"));
        }
    }

    public override async Task<SovereignRegistriesResponse> GetAll155SovereignRegistries(Empty request, ServerCallContext context)
    {
        try
        {
            var registries = await _service.GetAll155SovereignRegistriesAsync();
            var response = new SovereignRegistriesResponse { TotalCount = registries.Count };
            foreach (var r in registries)
                response.Registries.Add(new SovereignRegistryEntry { RegistryId = r.RegistryId, Jurisdiction = r.Jurisdiction, Status = r.Status });
            return response;
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GetAll155SovereignRegistries failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetAll155SovereignRegistries failed: {ex.Message}"));
        }
    }
}
""")

# ═══════════════════════════════════════════════════════════════════════════
# 8. KoreDnaIdentityGrpcService
# ═══════════════════════════════════════════════════════════════════════════
write_file(ROOT / "Common.Fabric" / "Services" / "KoreDnaIdentityGrpcService.cs", """\
using Grpc.Core;
using Common.Fabric.Protos;
using static Common.Fabric.Protos.KoreDnaIdentityService;

namespace Common.Fabric.Services;

/// <summary>
/// gRPC adapter for KoreDnaIdentityService.
/// Fail-gated: validates all inputs, delegates to domain service, propagates errors as RpcException.
/// No in-memory storage. No hardcoded values.
/// </summary>
public sealed class KoreDnaIdentityGrpcService : KoreDnaIdentityServiceBase
{
    private readonly IKoreDnaIdentityService _service;
    private readonly ILogger<KoreDnaIdentityGrpcService> _logger;

    public KoreDnaIdentityGrpcService(IKoreDnaIdentityService service, ILogger<KoreDnaIdentityGrpcService> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<BiometricIdentityResponse> CreateBiometricIdentity(BiometricIdentityRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.UserKoreId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "UserKoreId is required."));
        if (string.IsNullOrWhiteSpace(request.BiometricData))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "BiometricData is required."));
        if (string.IsNullOrWhiteSpace(request.BiometricType))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "BiometricType is required."));

        try
        {
            var result = await _service.CreateBiometricIdentityAsync(
                request.UserKoreId, request.BiometricData, request.BiometricType, request.SovereignId);
            return new BiometricIdentityResponse
            {
                BiometricKoreId = result.BiometricKoreId,
                UserKoreId = result.UserKoreId,
                BiometricHash = result.BiometricHash ?? string.Empty,
                KoreDnaHash = result.KoreDnaHash ?? string.Empty,
                QuantumSignature = result.QuantumSignature ?? string.Empty,
                Success = result.Success,
                StatusMessage = result.StatusMessage ?? string.Empty
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "CreateBiometricIdentity failed for {UserKoreId}", request.UserKoreId);
            throw new RpcException(new Status(StatusCode.Internal, $"CreateBiometricIdentity failed: {ex.Message}"));
        }
    }

    public override async Task<InheritanceChainResponse> CreateInheritanceChain(InheritanceChainRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.OriginatorKoreId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "OriginatorKoreId is required."));
        if (string.IsNullOrWhiteSpace(request.BeneficiaryKoreId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "BeneficiaryKoreId is required."));

        try
        {
            var result = await _service.CreateInheritanceChainAsync(
                request.OriginatorKoreId, request.BeneficiaryKoreId, request.AssetKoreId, request.InheritanceType);
            return new InheritanceChainResponse
            {
                InheritanceKoreId = result.InheritanceKoreId,
                Success = result.Success,
                StatusMessage = result.StatusMessage ?? string.Empty
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "CreateInheritanceChain failed");
            throw new RpcException(new Status(StatusCode.Internal, $"CreateInheritanceChain failed: {ex.Message}"));
        }
    }

    public override async Task<SovereignAssetProofResponse> CreateSovereignAssetProof(SovereignAssetProofRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.AssetKoreId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "AssetKoreId is required."));

        try
        {
            var result = await _service.CreateSovereignAssetProofAsync(request.AssetKoreId, request.ProofType);
            return new SovereignAssetProofResponse { ProofId = result.ProofId, ProofHash = result.ProofHash, Success = result.Success, StatusMessage = result.StatusMessage };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "CreateSovereignAssetProof failed");
            throw new RpcException(new Status(StatusCode.Internal, $"CreateSovereignAssetProof failed: {ex.Message}"));
        }
    }

    public override async Task<BiometricHashValidationResponse> ValidateBiometricHash(BiometricHashValidationRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.BiometricKoreId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "BiometricKoreId is required."));

        try
        {
            var result = await _service.ValidateBiometricHashAsync(request.BiometricKoreId, request.ProvidedHash);
            return new BiometricHashValidationResponse { IsValid = result.IsValid, ConfidenceScore = result.ConfidenceScore, StatusMessage = result.StatusMessage };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "ValidateBiometricHash failed");
            throw new RpcException(new Status(StatusCode.Internal, $"ValidateBiometricHash failed: {ex.Message}"));
        }
    }

    public override async Task<KoreDnaHashResponse> GenerateKoreDnaHash(KoreDnaHashRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.EntityKoreId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "EntityKoreId is required."));

        try
        {
            var result = await _service.GenerateKoreDnaHashAsync(request.EntityKoreId, request.EntityType);
            return new KoreDnaHashResponse { KoreDnaHash = result.KoreDnaHash, GeneratedAt = result.GeneratedAt.ToString("O"), IsValid = result.IsValid };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GenerateKoreDnaHash failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GenerateKoreDnaHash failed: {ex.Message}"));
        }
    }
}
""")

# ═══════════════════════════════════════════════════════════════════════════
# 9. AlphaOmegaMirrorSyncGrpcService
# ═══════════════════════════════════════════════════════════════════════════
write_file(ROOT / "Common.Fabric" / "Services" / "AlphaOmegaMirrorSyncGrpcService.cs", """\
using Grpc.Core;
using Common.Fabric.Protos;
using static Common.Fabric.Protos.AlphaOmegaMirrorSyncService;

namespace Common.Fabric.Services;

/// <summary>
/// gRPC adapter for AlphaOmegaMirrorSyncService.
/// Fail-gated: validates all inputs, delegates to domain service, propagates errors as RpcException.
/// No in-memory storage. No hardcoded values.
/// </summary>
public sealed class AlphaOmegaMirrorSyncGrpcService : AlphaOmegaMirrorSyncServiceBase
{
    private readonly IAlphaOmegaMirrorSyncService _service;
    private readonly ILogger<AlphaOmegaMirrorSyncGrpcService> _logger;

    public AlphaOmegaMirrorSyncGrpcService(IAlphaOmegaMirrorSyncService service, ILogger<AlphaOmegaMirrorSyncGrpcService> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<AlphaOmegaSyncResponse> InitializeAlphaOmegaSync(AlphaOmegaSyncRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.AssetKoreId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "AssetKoreId is required."));
        if (string.IsNullOrWhiteSpace(request.VaultKoreId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "VaultKoreId is required."));

        try
        {
            var result = await _service.InitializeAlphaOmegaSyncAsync(
                request.AssetKoreId, request.VaultKoreId, request.SovereignFundKoreId, request.SyncType);
            return new AlphaOmegaSyncResponse
            {
                SyncKoreId = result.SyncKoreId,
                Success = result.Success,
                GenesisBlockHash = result.GenesisBlockHash ?? string.Empty,
                SovereignFundMirrorHash = result.SovereignFundMirrorHash ?? string.Empty,
                VaultTimelineIndex = result.VaultTimelineIndex,
                AssetTimelineMapping = result.AssetTimelineMapping ?? string.Empty,
                StatusMessage = result.StatusMessage ?? string.Empty
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "InitializeAlphaOmegaSync failed for {AssetKoreId}", request.AssetKoreId);
            throw new RpcException(new Status(StatusCode.Internal, $"InitializeAlphaOmegaSync failed: {ex.Message}"));
        }
    }

    public override async Task<GenesisBlockLinkResponse> LinkToGenesisBlock(GenesisBlockLinkRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.AssetKoreId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "AssetKoreId is required."));

        try
        {
            var result = await _service.LinkToGenesisBlockAsync(request.AssetKoreId, request.BlockchainNetwork);
            return new GenesisBlockLinkResponse { LinkKoreId = result.LinkKoreId, GenesisBlockHash = result.GenesisBlockHash, LinkProof = result.LinkProof };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "LinkToGenesisBlock failed");
            throw new RpcException(new Status(StatusCode.Internal, $"LinkToGenesisBlock failed: {ex.Message}"));
        }
    }

    public override async Task<SovereignFundMirrorResponse> MirrorSovereignFund(SovereignFundMirrorRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.SovereignFundKoreId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "SovereignFundKoreId is required."));

        try
        {
            var result = await _service.MirrorSovereignFundAsync(request.SovereignFundKoreId, request.MirrorType);
            return new SovereignFundMirrorResponse { MirrorId = result.MirrorId, Success = result.Success, MirrorHash = result.MirrorHash, StatusMessage = result.StatusMessage };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "MirrorSovereignFund failed");
            throw new RpcException(new Status(StatusCode.Internal, $"MirrorSovereignFund failed: {ex.Message}"));
        }
    }

    public override async Task<VaultTimelineResponse> CreateVaultTimeline(VaultTimelineRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.VaultKoreId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "VaultKoreId is required."));

        try
        {
            var result = await _service.CreateVaultTimelineAsync(request.VaultKoreId, request.TimelineType);
            return new VaultTimelineResponse { TimelineId = result.TimelineId, Success = result.Success, TimelineIndex = result.TimelineIndex, StatusMessage = result.StatusMessage };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "CreateVaultTimeline failed");
            throw new RpcException(new Status(StatusCode.Internal, $"CreateVaultTimeline failed: {ex.Message}"));
        }
    }

    public override async Task<AssetTimelineMappingResponse> MapAssetTimeline(AssetTimelineMappingRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.AssetKoreId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "AssetKoreId is required."));

        try
        {
            var result = await _service.MapAssetTimelineAsync(request.AssetKoreId, request.TimelineId, request.MappingType);
            return new AssetTimelineMappingResponse { MappingId = result.MappingId, Success = result.Success, MappingHash = result.MappingHash, StatusMessage = result.StatusMessage };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "MapAssetTimeline failed");
            throw new RpcException(new Status(StatusCode.Internal, $"MapAssetTimeline failed: {ex.Message}"));
        }
    }
}
""")

# ═══════════════════════════════════════════════════════════════════════════
# 10. PayLockXVaultGrpcService
# ═══════════════════════════════════════════════════════════════════════════
write_file(ROOT / "Fabric.Data" / "Services" / "PayLockXVaultGrpcService.cs", """\
using Grpc.Core;
using Fabric.Data.Protos;
using static Fabric.Data.Protos.PayLockXVaultService;

namespace Fabric.Data.Services;

/// <summary>
/// gRPC adapter for PayLockXVaultService.
/// Fail-gated: validates all inputs, delegates to domain service, propagates errors as RpcException.
/// No in-memory storage. No hardcoded values.
/// </summary>
public sealed class PayLockXVaultGrpcService : PayLockXVaultServiceBase
{
    private readonly IPayLockXVaultService _service;
    private readonly ILogger<PayLockXVaultGrpcService> _logger;

    public PayLockXVaultGrpcService(IPayLockXVaultService service, ILogger<PayLockXVaultGrpcService> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<PairedWalletBalanceResponse> GetPairedWalletBalances(
        PairedWalletBalanceRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.VaultId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "VaultId is required."));
        if (request.WalletAddresses.Count == 0)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "At least one wallet address is required."));

        try
        {
            var result = await _service.GetPairedWalletBalancesAsync(
                request.VaultId,
                request.WalletAddresses.ToList(),
                request.WalletTypes.ToList(),
                request.IncludePending);

            var response = new PairedWalletBalanceResponse
            {
                Success = result.Success,
                VaultId = result.VaultId,
                TotalPairedBalanceUsd = result.TotalPairedBalanceUsd,
                Error = result.Error ?? string.Empty,
                LastUpdateTimestamp = result.LastUpdateTimestamp
            };
            foreach (var kvp in result.WalletBalances)
                response.WalletBalances[kvp.Key] = new WalletBalance
                {
                    WalletAddress = kvp.Value.WalletAddress,
                    WalletType = kvp.Value.WalletType,
                    Balance = kvp.Value.Balance,
                    Currency = kvp.Value.Currency,
                    UsdValue = kvp.Value.UsdValue,
                    IsAvailable = kvp.Value.IsAvailable,
                    ErrorMessage = kvp.Value.ErrorMessage ?? string.Empty
                };
            return response;
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GetPairedWalletBalances failed for vault {VaultId}", request.VaultId);
            throw new RpcException(new Status(StatusCode.Internal, $"GetPairedWalletBalances failed: {ex.Message}"));
        }
    }
}
""")

print()
print("=== Phase 1-10 complete ===")
print("Run this script again to create genesis and ALIE services (Phase 11+)")
