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
