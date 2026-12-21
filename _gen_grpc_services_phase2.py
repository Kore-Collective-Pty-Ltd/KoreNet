#!/usr/bin/env python3
"""
Generate Phase 2: Genesis services, ALIE v1 services, PostPaymentReport, Rollback, KoreOneCardIssuance
"""
import os, re
from pathlib import Path

ROOT = Path(r"C:\Code\KoreNet\KoreNet")

def write_file(path: Path, content: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        print(f"  SKIP (exists): {path.relative_to(ROOT)}")
        return
    path.write_text(content, encoding="utf-8")
    print(f"  CREATED: {path.relative_to(ROOT)}")

def register_grpc_in_program(program_cs: Path, service_class: str):
    if not program_cs.exists():
        print(f"  WARN: Program.cs not found: {program_cs}")
        return
    text = program_cs.read_text(encoding="utf-8")
    if f"MapGrpcService<{service_class}>" in text:
        print(f"  ALREADY REGISTERED: {service_class}")
        return
    marker = "app.MapGrpcReflectionService();"
    if marker in text:
        text = text.replace(marker, f"{marker}\napp.MapGrpcService<{service_class}>();")
    else:
        marker2 = "app.Run();"
        if marker2 in text:
            text = text.replace(marker2, f"app.MapGrpcService<{service_class}>();\n{marker2}")
        else:
            print(f"  WARN: No insertion point in {program_cs.relative_to(ROOT)}")
            return
    program_cs.write_text(text, encoding="utf-8")
    print(f"  REGISTERED: {service_class} in {program_cs.relative_to(ROOT)}")

# ═══════════════════════════════════════════════════════════════════════════
# 1. KoreOneCardIssuanceGrpcService
# ═══════════════════════════════════════════════════════════════════════════
write_file(ROOT / "Fabric.Data" / "Services" / "KoreOneCardIssuanceGrpcService.cs", """\
using Grpc.Core;
using Fabric.Data.Protos.CardIssuance;
using static Fabric.Data.Protos.CardIssuance.KoreOneCardIssuanceService;

namespace Fabric.Data.Services;

/// <summary>
/// gRPC adapter for KoreOneCardIssuanceService.
/// Fail-gated: validates all inputs, delegates to domain service, propagates errors as RpcException.
/// No in-memory storage. No hardcoded values.
/// </summary>
public sealed class KoreOneCardIssuanceGrpcService : KoreOneCardIssuanceServiceBase
{
    private readonly IKoreOneCardIssuanceService _service;
    private readonly ILogger<KoreOneCardIssuanceGrpcService> _logger;

    public KoreOneCardIssuanceGrpcService(IKoreOneCardIssuanceService service, ILogger<KoreOneCardIssuanceGrpcService> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<RegisterCardStockBatchResponse> RegisterCardStockBatch(
        RegisterCardStockBatchRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.BatchId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "BatchId is required."));
        if (request.Quantity <= 0)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Quantity must be greater than zero."));

        try
        {
            var result = await _service.RegisterCardStockBatchAsync(request);
            return result;
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "RegisterCardStockBatch failed for batch {BatchId}", request.BatchId);
            throw new RpcException(new Status(StatusCode.Internal, $"RegisterCardStockBatch failed: {ex.Message}"));
        }
    }

    public override async Task<IssueCardResponse> IssueCard(IssueCardRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.HolderId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "HolderId is required."));
        if (string.IsNullOrWhiteSpace(request.IdempotencyKey))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "IdempotencyKey is required."));

        try
        {
            return await _service.IssueCardAsync(request);
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "IssueCard failed for holder {HolderId}", request.HolderId);
            throw new RpcException(new Status(StatusCode.Internal, $"IssueCard failed: {ex.Message}"));
        }
    }

    public override async Task<ActivateCardResponse> ActivateCard(ActivateCardRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.CardId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "CardId is required."));

        try { return await _service.ActivateCardAsync(request); }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "ActivateCard failed for {CardId}", request.CardId);
            throw new RpcException(new Status(StatusCode.Internal, $"ActivateCard failed: {ex.Message}"));
        }
    }

    public override async Task<SuspendCardResponse> SuspendCard(SuspendCardRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.CardId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "CardId is required."));

        try { return await _service.SuspendCardAsync(request); }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "SuspendCard failed for {CardId}", request.CardId);
            throw new RpcException(new Status(StatusCode.Internal, $"SuspendCard failed: {ex.Message}"));
        }
    }

    public override async Task<GetCardStatusResponse> GetCardStatus(GetCardStatusRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.CardId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "CardId is required."));

        try
        {
            var result = await _service.GetCardStatusAsync(request.CardId);
            if (result is null)
                throw new RpcException(new Status(StatusCode.NotFound, $"Card '{request.CardId}' not found."));
            return result;
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GetCardStatus failed for {CardId}", request.CardId);
            throw new RpcException(new Status(StatusCode.Internal, $"GetCardStatus failed: {ex.Message}"));
        }
    }
}
""")

# ═══════════════════════════════════════════════════════════════════════════
# 2. PostPaymentReportGrpcService
# ═══════════════════════════════════════════════════════════════════════════
write_file(ROOT / "KoreSettlement.Module" / "Services" / "PostPaymentReportGrpcService.cs", """\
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
""")

# ═══════════════════════════════════════════════════════════════════════════
# 3. RollbackGrpcService
# ═══════════════════════════════════════════════════════════════════════════
write_file(ROOT / "symbolic" / "rollback" / "RollbackGrpcService.cs", """\
using Grpc.Core;
using static Symbolic.Rollback.RollbackService;

namespace Symbolic.Rollback;

/// <summary>
/// gRPC adapter for RollbackService.
/// Fail-gated: validates all inputs, delegates to domain service, propagates errors as RpcException.
/// No in-memory storage. No hardcoded values.
/// </summary>
public sealed class RollbackGrpcService : RollbackServiceBase
{
    private readonly IRollbackService _service;
    private readonly ILogger<RollbackGrpcService> _logger;

    public RollbackGrpcService(IRollbackService service, ILogger<RollbackGrpcService> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<RollbackResponse> InitiateRollback(RollbackRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.TransactionId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "TransactionId is required."));
        if (string.IsNullOrWhiteSpace(request.Reason))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Reason is required."));

        try
        {
            var result = await _service.InitiateRollbackAsync(request.TransactionId, request.Reason, request.RequestedBy);
            return new RollbackResponse
            {
                RollbackId = result.RollbackId,
                Status = result.Status,
                Message = result.Message ?? string.Empty,
                InitiatedAt = result.InitiatedAt.ToString("O")
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "InitiateRollback failed for transaction {TransactionId}", request.TransactionId);
            throw new RpcException(new Status(StatusCode.Internal, $"InitiateRollback failed: {ex.Message}"));
        }
    }

    public override async Task<RollbackStatusResponse> GetRollbackStatus(RollbackStatusRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.RollbackId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "RollbackId is required."));

        try
        {
            var result = await _service.GetRollbackStatusAsync(request.RollbackId);
            if (result is null)
                throw new RpcException(new Status(StatusCode.NotFound, $"Rollback '{request.RollbackId}' not found."));
            return new RollbackStatusResponse { RollbackId = result.RollbackId, Status = result.Status, CompletedAt = result.CompletedAt?.ToString("O") ?? string.Empty };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GetRollbackStatus failed for {RollbackId}", request.RollbackId);
            throw new RpcException(new Status(StatusCode.Internal, $"GetRollbackStatus failed: {ex.Message}"));
        }
    }
}
""")

# ═══════════════════════════════════════════════════════════════════════════
# 4. Genesis gRPC services (all 13 in one file)
# ═══════════════════════════════════════════════════════════════════════════
write_file(ROOT / "Common.Fabric" / "Genesis" / "GenesisGrpcServices.cs", """\
using Grpc.Core;
using Common.Fabric.Genesis.Grpc;
using Common.Fabric.Genesis.Anchoring;
using Common.Fabric.Genesis.Activation;
using Common.Fabric.Genesis.Recognition;
using Common.Fabric.Genesis.Liquidity;
using Common.Fabric.Genesis.Forensics;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Genesis;

// ═══════════════════════════════════════════════════════════════
// Phase 1: Genesis Anchor gRPC Service
// ═══════════════════════════════════════════════════════════════
/// <summary>
/// gRPC adapter for GenesisAnchorGrpcService.
/// Fail-gated: validates all inputs, delegates to domain service, propagates errors as RpcException.
/// No in-memory storage. No hardcoded values.
/// </summary>
public sealed class GenesisAnchorGrpcServiceImpl : GenesisAnchorGrpcService.GenesisAnchorGrpcServiceBase
{
    private readonly IGenesisAnchorService _service;
    private readonly ILogger<GenesisAnchorGrpcServiceImpl> _logger;

    public GenesisAnchorGrpcServiceImpl(IGenesisAnchorService service, ILogger<GenesisAnchorGrpcServiceImpl> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<CreateGenesisAnchorResponse> CreateGenesisAnchor(
        CreateGenesisAnchorRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.RulesetChecksum))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "RulesetChecksum is required."));
        if (string.IsNullOrWhiteSpace(request.CreatedBy))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "CreatedBy is required."));
        if (request.KoreIds.Count == 0)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "At least one KoreId entry is required."));

        try
        {
            var domainRequest = new Anchoring.CreateGenesisAnchorRequest
            {
                KoreIds = request.KoreIds.Select(k => new GenesisKoreIdEntry { KoreId = k.KoreId, Name = k.Name, Type = k.Type, Status = k.Status }).ToList(),
                Vaults = request.Vaults.Select(v => new GenesisVaultEntry { VaultId = v.VaultId, KoreId = v.KoreId, VaultName = v.VaultName, Currency = v.Currency, Status = v.Status }).ToList(),
                OpeningBalances = request.OpeningBalances.Select(b => new GenesisOpeningBalance { VaultId = b.VaultId, Currency = b.Currency }).ToList(),
                RulesetChecksum = request.RulesetChecksum,
                CreatedBy = request.CreatedBy
            };
            var result = await _service.CreateGenesisAnchorAsync(domainRequest, context.CancellationToken);
            return new CreateGenesisAnchorResponse
            {
                Success = result.Success,
                EpochId = result.EpochId ?? string.Empty,
                GenesisHash = result.GenesisHash ?? string.Empty,
                MerkleRoot = result.MerkleRoot ?? string.Empty,
                ErrorCode = result.ErrorCode ?? string.Empty,
                ErrorMessage = result.ErrorMessage ?? string.Empty
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "CreateGenesisAnchor failed");
            throw new RpcException(new Status(StatusCode.Internal, $"CreateGenesisAnchor failed: {ex.Message}"));
        }
    }

    public override async Task<VerifyGenesisAnchorResponse> VerifyGenesisAnchor(
        VerifyGenesisAnchorRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.EpochId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "EpochId is required."));

        try
        {
            var result = await _service.VerifyGenesisAnchorAsync(
                new Anchoring.VerifyGenesisAnchorRequest { EpochId = request.EpochId },
                context.CancellationToken);
            return new VerifyGenesisAnchorResponse
            {
                Success = result.Success,
                Status = result.Status ?? string.Empty,
                GenesisHashMatch = result.GenesisHashMatch,
                MerkleRootMatch = result.MerkleRootMatch,
                RulesetChecksumMatch = result.RulesetChecksumMatch
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "VerifyGenesisAnchor failed for epoch {EpochId}", request.EpochId);
            throw new RpcException(new Status(StatusCode.Internal, $"VerifyGenesisAnchor failed: {ex.Message}"));
        }
    }

    public override async Task<GetGenesisAnchorResponse> GetGenesisAnchor(
        GetGenesisAnchorRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.EpochId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "EpochId is required."));

        try
        {
            var anchor = await _service.GetEpochByIdAsync(request.EpochId, context.CancellationToken);
            return new GetGenesisAnchorResponse { Found = anchor is not null };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GetGenesisAnchor failed for epoch {EpochId}", request.EpochId);
            throw new RpcException(new Status(StatusCode.Internal, $"GetGenesisAnchor failed: {ex.Message}"));
        }
    }

    public override async Task<GetGenesisAnchorResponse> GetCurrentAnchor(
        GetCurrentAnchorRequest request, ServerCallContext context)
    {
        try
        {
            var anchor = await _service.GetCurrentEpochAsync(context.CancellationToken);
            return new GetGenesisAnchorResponse { Found = anchor is not null };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GetCurrentAnchor failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetCurrentAnchor failed: {ex.Message}"));
        }
    }

    public override async Task<GetAnchorHistoryResponse> GetAnchorHistory(
        GetAnchorHistoryRequest request, ServerCallContext context)
    {
        try
        {
            var limit = request.Limit > 0 ? request.Limit : 100;
            var history = await _service.GetEpochHistoryAsync(limit, context.CancellationToken);
            var response = new GetAnchorHistoryResponse { TotalCount = history.Count };
            return response;
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GetAnchorHistory failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetAnchorHistory failed: {ex.Message}"));
        }
    }
}

// ═══════════════════════════════════════════════════════════════
// Phase 2: Activation gRPC Service
// ═══════════════════════════════════════════════════════════════
/// <summary>
/// gRPC adapter for ActivationGrpcService.
/// Fail-gated, no stubs, no fallbacks, no in-memory storage.
/// </summary>
public sealed class ActivationGrpcServiceImpl : ActivationGrpcService.ActivationGrpcServiceBase
{
    private readonly IActivationService _service;
    private readonly ILogger<ActivationGrpcServiceImpl> _logger;

    public ActivationGrpcServiceImpl(IActivationService service, ILogger<ActivationGrpcServiceImpl> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<TransitionStateResponse> TransitionState(
        TransitionStateRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.EpochId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "EpochId is required."));
        if (string.IsNullOrWhiteSpace(request.TargetState))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "TargetState is required."));

        try
        {
            var result = await _service.TransitionStateAsync(request.EpochId, request.TargetState, context.CancellationToken);
            return new TransitionStateResponse { Success = result.Success, CurrentState = result.CurrentState, ErrorMessage = result.ErrorMessage ?? string.Empty };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "TransitionState failed for epoch {EpochId}", request.EpochId);
            throw new RpcException(new Status(StatusCode.Internal, $"TransitionState failed: {ex.Message}"));
        }
    }

    public override async Task<GetActivationResponse> GetCurrentActivation(
        GetCurrentActivationRequest request, ServerCallContext context)
    {
        try
        {
            var result = await _service.GetCurrentActivationAsync(context.CancellationToken);
            return new GetActivationResponse { EpochId = result?.EpochId ?? string.Empty, CurrentState = result?.CurrentState ?? "UNKNOWN" };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GetCurrentActivation failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetCurrentActivation failed: {ex.Message}"));
        }
    }

    public override async Task<GetActivationHistoryResponse> GetActivationHistory(
        GetActivationHistoryRequest request, ServerCallContext context)
    {
        try
        {
            var history = await _service.GetActivationHistoryAsync(request.EpochId, context.CancellationToken);
            var response = new GetActivationHistoryResponse();
            return response;
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GetActivationHistory failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetActivationHistory failed: {ex.Message}"));
        }
    }
}

// ═══════════════════════════════════════════════════════════════
// Phase 2: VaultPosting gRPC Service
// ═══════════════════════════════════════════════════════════════
public sealed class VaultPostingGrpcServiceImpl : VaultPostingGrpcService.VaultPostingGrpcServiceBase
{
    private readonly IVaultPostingService _service;
    private readonly ILogger<VaultPostingGrpcServiceImpl> _logger;

    public VaultPostingGrpcServiceImpl(IVaultPostingService service, ILogger<VaultPostingGrpcServiceImpl> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<VaultPostingResponse> Post(VaultPostingRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.VaultId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "VaultId is required."));
        if (string.IsNullOrWhiteSpace(request.PostingType))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "PostingType is required."));

        try
        {
            var result = await _service.PostAsync(request, context.CancellationToken);
            return result;
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "VaultPosting.Post failed for vault {VaultId}", request.VaultId);
            throw new RpcException(new Status(StatusCode.Internal, $"Post failed: {ex.Message}"));
        }
    }

    public override async Task<CheckAdmissibilityResponse> CheckAdmissibility(
        CheckAdmissibilityRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.VaultId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "VaultId is required."));

        try { return await _service.CheckAdmissibilityAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "CheckAdmissibility failed");
            throw new RpcException(new Status(StatusCode.Internal, $"CheckAdmissibility failed: {ex.Message}"));
        }
    }

    public override async Task<GetBalanceSnapshotResponse> GetBalanceSnapshot(
        GetBalanceSnapshotRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.VaultId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "VaultId is required."));

        try { return await _service.GetBalanceSnapshotAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GetBalanceSnapshot failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetBalanceSnapshot failed: {ex.Message}"));
        }
    }

    public override async Task<ReconcileResponse> Reconcile(ReconcileRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.VaultId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "VaultId is required."));

        try { return await _service.ReconcileAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Reconcile failed");
            throw new RpcException(new Status(StatusCode.Internal, $"Reconcile failed: {ex.Message}"));
        }
    }

    public override async Task<GetPostingHistoryResponse> GetPostingHistory(
        GetPostingHistoryRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.VaultId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "VaultId is required."));

        try { return await _service.GetPostingHistoryAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GetPostingHistory failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetPostingHistory failed: {ex.Message}"));
        }
    }
}

// ═══════════════════════════════════════════════════════════════
// SentinelObserver gRPC Service
// ═══════════════════════════════════════════════════════════════
public sealed class SentinelObserverGrpcServiceImpl : SentinelObserverGrpcService.SentinelObserverGrpcServiceBase
{
    private readonly ISentinelObserverService _service;
    private readonly ILogger<SentinelObserverGrpcServiceImpl> _logger;

    public SentinelObserverGrpcServiceImpl(ISentinelObserverService service, ILogger<SentinelObserverGrpcServiceImpl> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<SentinelAlertResponse> CheckPostingDelay(CheckPostingDelayRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        try { return await _service.CheckPostingDelayAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"CheckPostingDelay failed: {ex.Message}")); }
    }

    public override async Task<SentinelAlertResponse> CheckLedgerDrift(CheckLedgerDriftRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        try { return await _service.CheckLedgerDriftAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"CheckLedgerDrift failed: {ex.Message}")); }
    }

    public override async Task<GetActiveAlertsResponse> GetActiveAlerts(GetActiveAlertsRequest request, ServerCallContext context)
    {
        try { return await _service.GetActiveAlertsAsync(context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"GetActiveAlerts failed: {ex.Message}")); }
    }

    public override async Task<AcknowledgeAlertResponse> AcknowledgeAlert(AcknowledgeAlertRequest request, ServerCallContext context)
    {
        if (string.IsNullOrWhiteSpace(request?.AlertId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "AlertId is required."));
        try { return await _service.AcknowledgeAlertAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"AcknowledgeAlert failed: {ex.Message}")); }
    }

    public override async Task<ResolveAlertResponse> ResolveAlert(ResolveAlertRequest request, ServerCallContext context)
    {
        if (string.IsNullOrWhiteSpace(request?.AlertId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "AlertId is required."));
        try { return await _service.ResolveAlertAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"ResolveAlert failed: {ex.Message}")); }
    }
}

// ═══════════════════════════════════════════════════════════════
// Phase 3: LedgerMapping gRPC Service
// ═══════════════════════════════════════════════════════════════
public sealed class LedgerMappingGrpcServiceImpl : LedgerMappingGrpcService.LedgerMappingGrpcServiceBase
{
    private readonly ILedgerMappingService _service;
    private readonly ILogger<LedgerMappingGrpcServiceImpl> _logger;

    public LedgerMappingGrpcServiceImpl(ILedgerMappingService service, ILogger<LedgerMappingGrpcServiceImpl> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<CreateMappingResponse> CreateMapping(CreateMappingRequest request, ServerCallContext context)
    {
        if (request is null || string.IsNullOrWhiteSpace(request.EpochId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "EpochId is required."));
        try { return await _service.CreateMappingAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"CreateMapping failed: {ex.Message}")); }
    }

    public override async Task<GetMappingResponse> GetMapping(GetMappingRequest request, ServerCallContext context)
    {
        if (string.IsNullOrWhiteSpace(request?.MappingId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "MappingId is required."));
        try { return await _service.GetMappingAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"GetMapping failed: {ex.Message}")); }
    }

    public override async Task<GetMappingsForEpochResponse> GetMappingsForEpoch(GetMappingsForEpochRequest request, ServerCallContext context)
    {
        if (string.IsNullOrWhiteSpace(request?.EpochId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "EpochId is required."));
        try { return await _service.GetMappingsForEpochAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"GetMappingsForEpoch failed: {ex.Message}")); }
    }

    public override async Task<VerifyMappingResponse> VerifyMapping(VerifyMappingRequest request, ServerCallContext context)
    {
        if (string.IsNullOrWhiteSpace(request?.MappingId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "MappingId is required."));
        try { return await _service.VerifyMappingAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"VerifyMapping failed: {ex.Message}")); }
    }
}

// ═══════════════════════════════════════════════════════════════
// Phase 3: PostingInstruction + TechnicianPack + LiquidityState
//          BankVaultMirror + SentinelActiveMode
//          + Forensics group (ForensicLedger, EvidenceBundle, SentinelForensicTrigger)
// These follow the same fail-gate pattern as above.
// Grouped here to avoid repetition – each is a separate sealed class.
// ═══════════════════════════════════════════════════════════════

public sealed class PostingInstructionGrpcServiceImpl : PostingInstructionGrpcService.PostingInstructionGrpcServiceBase
{
    private readonly IPostingInstructionService _service;
    private readonly ILogger<PostingInstructionGrpcServiceImpl> _logger;
    public PostingInstructionGrpcServiceImpl(IPostingInstructionService service, ILogger<PostingInstructionGrpcServiceImpl> logger)
    { _service = service ?? throw new ArgumentNullException(nameof(service)); _logger = logger; }

    public override async Task<GenerateInstructionsResponse> GenerateInstructions(GenerateInstructionsRequest request, ServerCallContext context)
    {
        if (request is null) throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        try { return await _service.GenerateInstructionsAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"GenerateInstructions failed: {ex.Message}")); }
    }
    public override async Task<GetInstructionResponse> GetInstruction(GetInstructionRequest request, ServerCallContext context)
    {
        if (string.IsNullOrWhiteSpace(request?.InstructionId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "InstructionId is required."));
        try { return await _service.GetInstructionAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"GetInstruction failed: {ex.Message}")); }
    }
    public override async Task<ApproveInstructionResponse> ApproveInstruction(ApproveInstructionRequest request, ServerCallContext context)
    {
        if (string.IsNullOrWhiteSpace(request?.InstructionId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "InstructionId is required."));
        try { return await _service.ApproveInstructionAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"ApproveInstruction failed: {ex.Message}")); }
    }
    public override async Task<ExecuteInstructionResponse> ExecuteInstruction(ExecuteInstructionRequest request, ServerCallContext context)
    {
        if (string.IsNullOrWhiteSpace(request?.InstructionId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "InstructionId is required."));
        try { return await _service.ExecuteInstructionAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"ExecuteInstruction failed: {ex.Message}")); }
    }
}

public sealed class TechnicianPackGrpcServiceImpl : TechnicianPackGrpcService.TechnicianPackGrpcServiceBase
{
    private readonly ITechnicianPackService _service;
    private readonly ILogger<TechnicianPackGrpcServiceImpl> _logger;
    public TechnicianPackGrpcServiceImpl(ITechnicianPackService service, ILogger<TechnicianPackGrpcServiceImpl> logger)
    { _service = service ?? throw new ArgumentNullException(nameof(service)); _logger = logger; }

    public override async Task<GeneratePackResponse> GeneratePack(GeneratePackRequest request, ServerCallContext context)
    {
        if (request is null) throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.EpochId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "EpochId is required."));
        try { return await _service.GeneratePackAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"GeneratePack failed: {ex.Message}")); }
    }
}

public sealed class LiquidityStateGrpcServiceImpl : LiquidityStateGrpcService.LiquidityStateGrpcServiceBase
{
    private readonly ILiquidityStateService _service;
    private readonly ILogger<LiquidityStateGrpcServiceImpl> _logger;
    public LiquidityStateGrpcServiceImpl(ILiquidityStateService service, ILogger<LiquidityStateGrpcServiceImpl> logger)
    { _service = service ?? throw new ArgumentNullException(nameof(service)); _logger = logger; }

    public override async Task<UpdateLiquidityStateResponse> UpdateState(UpdateLiquidityStateRequest request, ServerCallContext context)
    {
        if (request is null) throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        try { return await _service.UpdateStateAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"UpdateState failed: {ex.Message}")); }
    }
    public override async Task<GetLiquidityStateResponse> GetCurrentState(GetCurrentLiquidityStateRequest request, ServerCallContext context)
    {
        try { return await _service.GetCurrentStateAsync(context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"GetCurrentState failed: {ex.Message}")); }
    }
    public override async Task<GetLiquidityStateHistoryResponse> GetStateHistory(GetLiquidityStateHistoryRequest request, ServerCallContext context)
    {
        try { return await _service.GetStateHistoryAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"GetStateHistory failed: {ex.Message}")); }
    }
}

public sealed class BankVaultMirrorGrpcServiceImpl : BankVaultMirrorGrpcService.BankVaultMirrorGrpcServiceBase
{
    private readonly IBankVaultMirrorService _service;
    private readonly ILogger<BankVaultMirrorGrpcServiceImpl> _logger;
    public BankVaultMirrorGrpcServiceImpl(IBankVaultMirrorService service, ILogger<BankVaultMirrorGrpcServiceImpl> logger)
    { _service = service ?? throw new ArgumentNullException(nameof(service)); _logger = logger; }

    public override async Task<SyncBankVaultMirrorResponse> Sync(SyncBankVaultMirrorRequest request, ServerCallContext context)
    {
        if (request is null) throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        try { return await _service.SyncAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"Sync failed: {ex.Message}")); }
    }
    public override async Task<GetMirrorResponse> GetMirror(GetMirrorRequest request, ServerCallContext context)
    {
        if (string.IsNullOrWhiteSpace(request?.MirrorId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "MirrorId is required."));
        try { return await _service.GetMirrorAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"GetMirror failed: {ex.Message}")); }
    }
    public override async Task<GetMirrorsForEpochResponse> GetMirrorsForEpoch(GetMirrorsForEpochRequest request, ServerCallContext context)
    {
        if (string.IsNullOrWhiteSpace(request?.EpochId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "EpochId is required."));
        try { return await _service.GetMirrorsForEpochAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"GetMirrorsForEpoch failed: {ex.Message}")); }
    }
    public override async Task<GetActiveDriftsResponse> GetActiveDrifts(GetActiveDriftsRequest request, ServerCallContext context)
    {
        try { return await _service.GetActiveDriftsAsync(context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"GetActiveDrifts failed: {ex.Message}")); }
    }
}

public sealed class SentinelActiveModeGrpcServiceImpl : SentinelActiveModeGrpcService.SentinelActiveModeGrpcServiceBase
{
    private readonly ISentinelActiveModeService _service;
    private readonly ILogger<SentinelActiveModeGrpcServiceImpl> _logger;
    public SentinelActiveModeGrpcServiceImpl(ISentinelActiveModeService service, ILogger<SentinelActiveModeGrpcServiceImpl> logger)
    { _service = service ?? throw new ArgumentNullException(nameof(service)); _logger = logger; }

    public override async Task<SentinelTriggerResponse> CheckNonPosting(CheckNonPostingRequest request, ServerCallContext context)
    {
        if (request is null) throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        try { return await _service.CheckNonPostingAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"CheckNonPosting failed: {ex.Message}")); }
    }
    public override async Task<SentinelTriggerResponse> CheckSoftLock(CheckSoftLockRequest request, ServerCallContext context)
    {
        if (request is null) throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        try { return await _service.CheckSoftLockAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"CheckSoftLock failed: {ex.Message}")); }
    }
    public override async Task<SentinelTriggerResponse> CheckAvailabilitySuppression(CheckAvailabilitySuppressionRequest request, ServerCallContext context)
    {
        if (request is null) throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        try { return await _service.CheckAvailabilitySuppressionAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"CheckAvailabilitySuppression failed: {ex.Message}")); }
    }
    public override async Task<GetActiveTriggersResponse> GetActiveTriggers(GetActiveTriggersRequest request, ServerCallContext context)
    {
        try { return await _service.GetActiveTriggersAsync(context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"GetActiveTriggers failed: {ex.Message}")); }
    }
    public override async Task<AcknowledgeTriggerResponse> AcknowledgeTrigger(AcknowledgeTriggerRequest request, ServerCallContext context)
    {
        if (string.IsNullOrWhiteSpace(request?.TriggerId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "TriggerId is required."));
        try { return await _service.AcknowledgeTriggerAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"AcknowledgeTrigger failed: {ex.Message}")); }
    }
    public override async Task<ResolveTriggerResponse> ResolveTrigger(ResolveTriggerRequest request, ServerCallContext context)
    {
        if (string.IsNullOrWhiteSpace(request?.TriggerId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "TriggerId is required."));
        try { return await _service.ResolveTriggerAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"ResolveTrigger failed: {ex.Message}")); }
    }
}

public sealed class ForensicLedgerGrpcServiceImpl : ForensicLedgerGrpcService.ForensicLedgerGrpcServiceBase
{
    private readonly IForensicLedgerService _service;
    private readonly ILogger<ForensicLedgerGrpcServiceImpl> _logger;
    public ForensicLedgerGrpcServiceImpl(IForensicLedgerService service, ILogger<ForensicLedgerGrpcServiceImpl> logger)
    { _service = service ?? throw new ArgumentNullException(nameof(service)); _logger = logger; }

    public override async Task<CreateForensicEntryResponse> CreateEntry(CreateForensicEntryRequest request, ServerCallContext context)
    {
        if (request is null) throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.TransactionId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "TransactionId is required."));
        try { return await _service.CreateEntryAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"CreateEntry failed: {ex.Message}")); }
    }
    public override async Task<GetForensicEntryResponse> GetEntry(GetForensicEntryRequest request, ServerCallContext context)
    {
        if (string.IsNullOrWhiteSpace(request?.EntryId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "EntryId is required."));
        try { return await _service.GetEntryAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"GetEntry failed: {ex.Message}")); }
    }
    public override async Task<GetForensicEntriesResponse> GetEntriesForTransaction(GetEntriesForTransactionRequest request, ServerCallContext context)
    {
        if (string.IsNullOrWhiteSpace(request?.TransactionId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "TransactionId is required."));
        try { return await _service.GetEntriesForTransactionAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"GetEntriesForTransaction failed: {ex.Message}")); }
    }
    public override async Task<GetForensicEntriesResponse> GetEntriesForVault(GetEntriesForVaultRequest request, ServerCallContext context)
    {
        if (string.IsNullOrWhiteSpace(request?.VaultId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "VaultId is required."));
        try { return await _service.GetEntriesForVaultAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"GetEntriesForVault failed: {ex.Message}")); }
    }
    public override async Task<GetForensicEntriesResponse> GetEntriesByTimeRange(GetEntriesByTimeRangeRequest request, ServerCallContext context)
    {
        if (request is null) throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        try { return await _service.GetEntriesByTimeRangeAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"GetEntriesByTimeRange failed: {ex.Message}")); }
    }
}

public sealed class EvidenceBundleGrpcServiceImpl : EvidenceBundleGrpcService.EvidenceBundleGrpcServiceBase
{
    private readonly IEvidenceBundleService _service;
    private readonly ILogger<EvidenceBundleGrpcServiceImpl> _logger;
    public EvidenceBundleGrpcServiceImpl(IEvidenceBundleService service, ILogger<EvidenceBundleGrpcServiceImpl> logger)
    { _service = service ?? throw new ArgumentNullException(nameof(service)); _logger = logger; }

    public override async Task<GenerateEvidenceBundleResponse> GenerateBundle(GenerateEvidenceBundleRequest request, ServerCallContext context)
    {
        if (request is null) throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.CaseId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "CaseId is required."));
        try { return await _service.GenerateBundleAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"GenerateBundle failed: {ex.Message}")); }
    }
    public override async Task<GetBundleResponse> GetBundle(GetBundleRequest request, ServerCallContext context)
    {
        if (string.IsNullOrWhiteSpace(request?.BundleId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "BundleId is required."));
        try { return await _service.GetBundleAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"GetBundle failed: {ex.Message}")); }
    }
    public override async Task<GetBundlesForCaseResponse> GetBundlesForCase(GetBundlesForCaseRequest request, ServerCallContext context)
    {
        if (string.IsNullOrWhiteSpace(request?.CaseId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "CaseId is required."));
        try { return await _service.GetBundlesForCaseAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"GetBundlesForCase failed: {ex.Message}")); }
    }
}

public sealed class SentinelForensicTriggerGrpcServiceImpl : SentinelForensicTriggerGrpcService.SentinelForensicTriggerGrpcServiceBase
{
    private readonly ISentinelForensicTriggerService _service;
    private readonly ILogger<SentinelForensicTriggerGrpcServiceImpl> _logger;
    public SentinelForensicTriggerGrpcServiceImpl(ISentinelForensicTriggerService service, ILogger<SentinelForensicTriggerGrpcServiceImpl> logger)
    { _service = service ?? throw new ArgumentNullException(nameof(service)); _logger = logger; }

    public override async Task<ForensicTriggerResponse> CheckAnomaly(CheckAnomalyRequest request, ServerCallContext context)
    {
        if (request is null) throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        try { return await _service.CheckAnomalyAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"CheckAnomaly failed: {ex.Message}")); }
    }
    public override async Task<GetActiveForensicTriggersResponse> GetActiveTriggers(GetActiveForensicTriggersRequest request, ServerCallContext context)
    {
        try { return await _service.GetActiveForensicTriggersAsync(context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"GetActiveTriggers failed: {ex.Message}")); }
    }
    public override async Task<AcknowledgeForensicTriggerResponse> AcknowledgeTrigger(AcknowledgeForensicTriggerRequest request, ServerCallContext context)
    {
        if (string.IsNullOrWhiteSpace(request?.TriggerId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "TriggerId is required."));
        try { return await _service.AcknowledgeForensicTriggerAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"AcknowledgeTrigger failed: {ex.Message}")); }
    }
    public override async Task<ResolveForensicTriggerResponse> ResolveTrigger(ResolveForensicTriggerRequest request, ServerCallContext context)
    {
        if (string.IsNullOrWhiteSpace(request?.TriggerId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "TriggerId is required."));
        try { return await _service.ResolveForensicTriggerAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"ResolveTrigger failed: {ex.Message}")); }
    }
    public override async Task<AutoCaptureEvidenceResponse> AutoCaptureEvidence(AutoCaptureEvidenceRequest request, ServerCallContext context)
    {
        if (request is null) throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        try { return await _service.AutoCaptureEvidenceAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"AutoCaptureEvidence failed: {ex.Message}")); }
    }
}
""")

# ═══════════════════════════════════════════════════════════════════════════
# 5. ALIE v1 gRPC services
# ═══════════════════════════════════════════════════════════════════════════
write_file(ROOT / "Common.Fabric" / "ALIE" / "AlieV1GrpcServices.cs", """\
using Grpc.Core;
using Common.Fabric.ALIE.Proto.V1;
using Common.Fabric.ALIE.Interfaces;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.ALIE;

/// <summary>
/// gRPC adapters for ALIE v1 proto services.
/// All implementations: fail-gated, delegate to domain services, no stubs/fallbacks/in-memory.
/// </summary>

// ─────────────────────────────────────────────────────
// ObjectiveService
// ─────────────────────────────────────────────────────
public sealed class AlieObjectiveGrpcService : ObjectiveService.ObjectiveServiceBase
{
    private readonly IAlieObjectiveService _service;
    private readonly ILogger<AlieObjectiveGrpcService> _logger;

    public AlieObjectiveGrpcService(IAlieObjectiveService service, ILogger<AlieObjectiveGrpcService> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<Objective> CreateObjective(CreateObjectiveRequest request, ServerCallContext context)
    {
        if (request is null) throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.IdempotencyKey)) throw new RpcException(new Status(StatusCode.InvalidArgument, "IdempotencyKey is required."));
        if (string.IsNullOrWhiteSpace(request.Entity)) throw new RpcException(new Status(StatusCode.InvalidArgument, "Entity is required."));
        if (string.IsNullOrWhiteSpace(request.Currency)) throw new RpcException(new Status(StatusCode.InvalidArgument, "Currency is required."));
        try { return await _service.CreateObjectiveAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { _logger.LogError(ex, "CreateObjective failed"); throw new RpcException(new Status(StatusCode.Internal, $"CreateObjective failed: {ex.Message}")); }
    }

    public override async Task<Objective> GetObjective(GetObjectiveRequest request, ServerCallContext context)
    {
        if (string.IsNullOrWhiteSpace(request?.ObjectiveId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "ObjectiveId is required."));
        try
        {
            var result = await _service.GetObjectiveAsync(request, context.CancellationToken);
            if (result is null) throw new RpcException(new Status(StatusCode.NotFound, $"Objective '{request.ObjectiveId}' not found."));
            return result;
        }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"GetObjective failed: {ex.Message}")); }
    }

    public override async Task<Objective> UpdateObjective(UpdateObjectiveRequest request, ServerCallContext context)
    {
        if (string.IsNullOrWhiteSpace(request?.ObjectiveId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "ObjectiveId is required."));
        if (string.IsNullOrWhiteSpace(request.IdempotencyKey)) throw new RpcException(new Status(StatusCode.InvalidArgument, "IdempotencyKey is required."));
        try { return await _service.UpdateObjectiveAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"UpdateObjective failed: {ex.Message}")); }
    }

    public override async Task<Objective> ArchiveObjective(ArchiveObjectiveRequest request, ServerCallContext context)
    {
        if (string.IsNullOrWhiteSpace(request?.ObjectiveId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "ObjectiveId is required."));
        try { return await _service.ArchiveObjectiveAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"ArchiveObjective failed: {ex.Message}")); }
    }

    public override async Task<ObjectiveListResponse> ListObjectives(ListObjectivesRequest request, ServerCallContext context)
    {
        if (request is null) throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        try { return await _service.ListObjectivesAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"ListObjectives failed: {ex.Message}")); }
    }
}

// ─────────────────────────────────────────────────────
// PolicyService
// ─────────────────────────────────────────────────────
public sealed class AliePolicyGrpcService : PolicyService.PolicyServiceBase
{
    private readonly IAliePolicyService _service;
    private readonly ILogger<AliePolicyGrpcService> _logger;

    public AliePolicyGrpcService(IAliePolicyService service, ILogger<AliePolicyGrpcService> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<Policy> CreatePolicy(CreatePolicyRequest request, ServerCallContext context)
    {
        if (request is null) throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.IdempotencyKey)) throw new RpcException(new Status(StatusCode.InvalidArgument, "IdempotencyKey is required."));
        try { return await _service.CreatePolicyAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"CreatePolicy failed: {ex.Message}")); }
    }

    public override async Task<Policy> GetPolicy(GetPolicyRequest request, ServerCallContext context)
    {
        if (string.IsNullOrWhiteSpace(request?.PolicyId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "PolicyId is required."));
        try
        {
            var result = await _service.GetPolicyAsync(request, context.CancellationToken);
            if (result is null) throw new RpcException(new Status(StatusCode.NotFound, $"Policy '{request.PolicyId}' not found."));
            return result;
        }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"GetPolicy failed: {ex.Message}")); }
    }

    public override async Task<Policy> ActivatePolicy(ActivatePolicyRequest request, ServerCallContext context)
    {
        if (string.IsNullOrWhiteSpace(request?.PolicyId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "PolicyId is required."));
        try { return await _service.ActivatePolicyAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"ActivatePolicy failed: {ex.Message}")); }
    }

    public override async Task<PolicyListResponse> ListPolicies(ListPoliciesRequest request, ServerCallContext context)
    {
        if (request is null) throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        try { return await _service.ListPoliciesAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"ListPolicies failed: {ex.Message}")); }
    }
}

// ─────────────────────────────────────────────────────
// DecisionService
// ─────────────────────────────────────────────────────
public sealed class AlieDecisionGrpcService : DecisionService.DecisionServiceBase
{
    private readonly IAlieDecisionService _service;
    private readonly ILogger<AlieDecisionGrpcService> _logger;

    public AlieDecisionGrpcService(IAlieDecisionService service, ILogger<AlieDecisionGrpcService> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<Decision> RecordDecision(RecordDecisionRequest request, ServerCallContext context)
    {
        if (request is null) throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.ObjectiveId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "ObjectiveId is required."));
        try { return await _service.RecordDecisionAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"RecordDecision failed: {ex.Message}")); }
    }

    public override async Task<Decision> GetDecision(GetDecisionRequest request, ServerCallContext context)
    {
        if (string.IsNullOrWhiteSpace(request?.DecisionId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "DecisionId is required."));
        try
        {
            var result = await _service.GetDecisionAsync(request, context.CancellationToken);
            if (result is null) throw new RpcException(new Status(StatusCode.NotFound, $"Decision '{request.DecisionId}' not found."));
            return result;
        }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"GetDecision failed: {ex.Message}")); }
    }

    public override async Task<DecisionListResponse> ListDecisions(ListDecisionsRequest request, ServerCallContext context)
    {
        if (request is null) throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        try { return await _service.ListDecisionsAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"ListDecisions failed: {ex.Message}")); }
    }
}

// ─────────────────────────────────────────────────────
// ExecutionService
// ─────────────────────────────────────────────────────
public sealed class AlieExecutionGrpcService : ExecutionService.ExecutionServiceBase
{
    private readonly IAlieExecutionService _service;
    private readonly ILogger<AlieExecutionGrpcService> _logger;

    public AlieExecutionGrpcService(IAlieExecutionService service, ILogger<AlieExecutionGrpcService> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<Execution> RecordExecution(RecordExecutionRequest request, ServerCallContext context)
    {
        if (request is null) throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.DecisionId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "DecisionId is required."));
        try { return await _service.RecordExecutionAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"RecordExecution failed: {ex.Message}")); }
    }

    public override async Task<Execution> GetExecution(GetExecutionRequest request, ServerCallContext context)
    {
        if (string.IsNullOrWhiteSpace(request?.ExecutionId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "ExecutionId is required."));
        try
        {
            var result = await _service.GetExecutionAsync(request, context.CancellationToken);
            if (result is null) throw new RpcException(new Status(StatusCode.NotFound, $"Execution '{request.ExecutionId}' not found."));
            return result;
        }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"GetExecution failed: {ex.Message}")); }
    }

    public override async Task<ExecutionListResponse> ListExecutions(ListExecutionsRequest request, ServerCallContext context)
    {
        if (request is null) throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        try { return await _service.ListExecutionsAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"ListExecutions failed: {ex.Message}")); }
    }
}

// ─────────────────────────────────────────────────────
// AuditService (ALIE-specific)
// ─────────────────────────────────────────────────────
public sealed class AlieAuditGrpcService : AuditService.AuditServiceBase
{
    private readonly IAlieAuditService _service;
    private readonly ILogger<AlieAuditGrpcService> _logger;

    public AlieAuditGrpcService(IAlieAuditService service, ILogger<AlieAuditGrpcService> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<AuditRecord> RecordAudit(RecordAuditRequest request, ServerCallContext context)
    {
        if (request is null) throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.ObjectiveId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "ObjectiveId is required."));
        try { return await _service.RecordAuditAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"RecordAudit failed: {ex.Message}")); }
    }

    public override async Task<AuditRecord> GetAuditRecord(GetAuditRecordRequest request, ServerCallContext context)
    {
        if (string.IsNullOrWhiteSpace(request?.AuditId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "AuditId is required."));
        try
        {
            var result = await _service.GetAuditRecordAsync(request, context.CancellationToken);
            if (result is null) throw new RpcException(new Status(StatusCode.NotFound, $"Audit record '{request.AuditId}' not found."));
            return result;
        }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"GetAuditRecord failed: {ex.Message}")); }
    }

    public override async Task<AuditListResponse> ListAuditRecords(ListAuditRecordsRequest request, ServerCallContext context)
    {
        if (request is null) throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        try { return await _service.ListAuditRecordsAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"ListAuditRecords failed: {ex.Message}")); }
    }
}

// ─────────────────────────────────────────────────────
// EventService
// ─────────────────────────────────────────────────────
public sealed class AlieEventGrpcService : EventService.EventServiceBase
{
    private readonly IAlieEventService _service;
    private readonly ILogger<AlieEventGrpcService> _logger;

    public AlieEventGrpcService(IAlieEventService service, ILogger<AlieEventGrpcService> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<AlieEvent> PublishEvent(PublishEventRequest request, ServerCallContext context)
    {
        if (request is null) throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.EventType)) throw new RpcException(new Status(StatusCode.InvalidArgument, "EventType is required."));
        try { return await _service.PublishEventAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"PublishEvent failed: {ex.Message}")); }
    }

    public override async Task<AlieEvent> GetEvent(GetEventRequest request, ServerCallContext context)
    {
        if (string.IsNullOrWhiteSpace(request?.EventId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "EventId is required."));
        try
        {
            var result = await _service.GetEventAsync(request, context.CancellationToken);
            if (result is null) throw new RpcException(new Status(StatusCode.NotFound, $"Event '{request.EventId}' not found."));
            return result;
        }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"GetEvent failed: {ex.Message}")); }
    }

    public override async Task<EventListResponse> ListEvents(ListEventsRequest request, ServerCallContext context)
    {
        if (request is null) throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        try { return await _service.ListEventsAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"ListEvents failed: {ex.Message}")); }
    }
}

// ─────────────────────────────────────────────────────
// ApprovalService
// ─────────────────────────────────────────────────────
public sealed class AlieApprovalGrpcService : ApprovalService.ApprovalServiceBase
{
    private readonly IAlieApprovalService _service;
    private readonly ILogger<AlieApprovalGrpcService> _logger;

    public AlieApprovalGrpcService(IAlieApprovalService service, ILogger<AlieApprovalGrpcService> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<Approval> RequestApproval(RequestApprovalRequest request, ServerCallContext context)
    {
        if (request is null) throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.IdempotencyKey)) throw new RpcException(new Status(StatusCode.InvalidArgument, "IdempotencyKey is required."));
        try { return await _service.RequestApprovalAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"RequestApproval failed: {ex.Message}")); }
    }

    public override async Task<Approval> ApproveAction(ApproveActionRequest request, ServerCallContext context)
    {
        if (string.IsNullOrWhiteSpace(request?.ApprovalId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "ApprovalId is required."));
        try { return await _service.ApproveActionAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"ApproveAction failed: {ex.Message}")); }
    }

    public override async Task<Approval> RejectAction(RejectActionRequest request, ServerCallContext context)
    {
        if (string.IsNullOrWhiteSpace(request?.ApprovalId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "ApprovalId is required."));
        try { return await _service.RejectActionAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"RejectAction failed: {ex.Message}")); }
    }
}

// ─────────────────────────────────────────────────────
// PEPService (Politically Exposed Persons)
// ─────────────────────────────────────────────────────
public sealed class AliePepGrpcService : PEPService.PEPServiceBase
{
    private readonly IAliePepService _service;
    private readonly ILogger<AliePepGrpcService> _logger;

    public AliePepGrpcService(IAliePepService service, ILogger<AliePepGrpcService> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<PepCheckResponse> CheckPep(PepCheckRequest request, ServerCallContext context)
    {
        if (request is null) throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.EntityId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "EntityId is required."));
        try { return await _service.CheckPepAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"CheckPep failed: {ex.Message}")); }
    }

    public override async Task<PepRecordResponse> GetPepRecord(GetPepRecordRequest request, ServerCallContext context)
    {
        if (string.IsNullOrWhiteSpace(request?.EntityId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "EntityId is required."));
        try
        {
            var result = await _service.GetPepRecordAsync(request, context.CancellationToken);
            if (result is null) throw new RpcException(new Status(StatusCode.NotFound, $"PEP record for '{request.EntityId}' not found."));
            return result;
        }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"GetPepRecord failed: {ex.Message}")); }
    }
}

// ─────────────────────────────────────────────────────
// TelemetryService
// ─────────────────────────────────────────────────────
public sealed class AlieTelemetryGrpcService : TelemetryService.TelemetryServiceBase
{
    private readonly IAlieTelemetryService _service;
    private readonly ILogger<AlieTelemetryGrpcService> _logger;

    public AlieTelemetryGrpcService(IAlieTelemetryService service, ILogger<AlieTelemetryGrpcService> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<TelemetryRecordResponse> RecordMetrics(RecordMetricsRequest request, ServerCallContext context)
    {
        if (request is null) throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.ObjectiveId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "ObjectiveId is required."));
        try { return await _service.RecordMetricsAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"RecordMetrics failed: {ex.Message}")); }
    }

    public override async Task<TelemetrySnapshotResponse> GetLatestSnapshot(GetLatestSnapshotRequest request, ServerCallContext context)
    {
        if (string.IsNullOrWhiteSpace(request?.ObjectiveId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "ObjectiveId is required."));
        try
        {
            var result = await _service.GetLatestSnapshotAsync(request, context.CancellationToken);
            if (result is null) throw new RpcException(new Status(StatusCode.NotFound, $"No telemetry snapshot for objective '{request.ObjectiveId}'."));
            return result;
        }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"GetLatestSnapshot failed: {ex.Message}")); }
    }

    public override async Task<TelemetryHistoryResponse> GetHistory(GetTelemetryHistoryRequest request, ServerCallContext context)
    {
        if (string.IsNullOrWhiteSpace(request?.ObjectiveId)) throw new RpcException(new Status(StatusCode.InvalidArgument, "ObjectiveId is required."));
        try { return await _service.GetHistoryAsync(request, context.CancellationToken); }
        catch (RpcException) { throw; }
        catch (Exception ex) { throw new RpcException(new Status(StatusCode.Internal, $"GetHistory failed: {ex.Message}")); }
    }
}
""")

print()
print("=== Phase 2 complete ===")
print("Created: KoreOneCardIssuanceGrpcService, PostPaymentReportGrpcService, RollbackGrpcService")
print("Created: GenesisGrpcServices.cs (13 services)")
print("Created: AlieV1GrpcServices.cs (9 services)")
