using Grpc.Core;
using Microsoft.Extensions.Logging;
using Common.Fabric.Genesis.Grpc;
using Anchoring = Common.Fabric.Genesis.Anchoring;
using Activation = Common.Fabric.Genesis.Activation;
using Recognition = Common.Fabric.Genesis.Recognition;
using Liquidity = Common.Fabric.Genesis.Liquidity;
using Forensics = Common.Fabric.Genesis.Forensics;
using static Common.Fabric.Genesis.GenesisProtoConvert;

namespace Common.Fabric.Genesis;

// Every adapter below validates input, delegates to the domain service and surfaces failures
// as RpcException. Domain namespaces are aliased because the proto and the domain declare many
// of the same simple names.

public sealed class GenesisAnchorGrpcServiceImpl : GenesisAnchorGrpcService.GenesisAnchorGrpcServiceBase
{
    private readonly Anchoring.IGenesisAnchorService _service;
    private readonly ILogger<GenesisAnchorGrpcServiceImpl> _logger;

    public GenesisAnchorGrpcServiceImpl(Anchoring.IGenesisAnchorService service, ILogger<GenesisAnchorGrpcServiceImpl> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<CreateGenesisAnchorResponse> CreateGenesisAnchor(CreateGenesisAnchorRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.CreatedBy))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "CreatedBy is required."));
        if (request.KoreIds.Count == 0)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "At least one KoreId entry is required."));
        // The service hashes the ruleset into the Merkle tree and recomputes the checksum from it.
        // Without it the epoch would anchor an empty ruleset.
        if (request.Ruleset is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Ruleset is required; the genesis anchor commits to it."));

        try
        {
            var domainRequest = new Anchoring.CreateGenesisAnchorRequest
            {
                KoreIdRegistry = request.KoreIds.Select(k => new Anchoring.GenesisKoreIdEntry
                {
                    KoreId = k.KoreId,
                    IdentityType = Str(k.Type),
                    OwnerHash = Str(k.OwnerHash),
                    CreatedAtUtc = ToDateTime(k.CreatedAtUtc),
                    Status = Str(k.Status),
                    Metadata = k.Metadata.ToDictionary(m => m.Key, m => m.Value)
                }).ToList(),
                VaultRegistry = request.Vaults.Select(v => new Anchoring.GenesisVaultEntry
                {
                    VaultId = v.VaultId,
                    VaultName = Str(v.VaultName),
                    OwnerKoreId = Str(v.KoreId),
                    OpeningBalance = ToDecimal(v.OpeningBalance),
                    Currency = Str(v.Currency),
                    CreatedAtUtc = ToDateTime(v.CreatedAtUtc),
                    Status = Str(v.Status),
                    AuthorizedSigners = v.AuthorizedSigners.ToList(),
                    Metadata = v.Metadata.ToDictionary(m => m.Key, m => m.Value)
                }).ToList(),
                OpeningBalances = request.OpeningBalances.Select(b => new Anchoring.GenesisOpeningBalance
                {
                    VaultId = b.VaultId,
                    AccountId = Str(b.AccountId),
                    Balance = ToDecimal(b.Balance),
                    Currency = Str(b.Currency),
                    AsOfDateUtc = ToDateTime(b.AsOfDateUtc),
                    SourceReference = Str(b.SourceReference),
                    VerificationHash = Str(b.VerificationHash)
                }).ToList(),
                Ruleset = new Anchoring.GenesisRuleset
                {
                    RulesetId = Str(request.Ruleset.RulesetId),
                    Version = Str(request.Ruleset.Version),
                    Checksum = Str(request.Ruleset.Checksum),
                    EffectiveFromUtc = ToDateTime(request.Ruleset.EffectiveFromUtc),
                    Rules = request.Ruleset.Rules.Select(r => new Anchoring.GenesisRule
                    {
                        RuleId = r.RuleId,
                        RuleType = Str(r.RuleType),
                        Description = Str(r.Description),
                        Parameters = ToObjectMap(r.Parameters),
                        IsEnforced = r.IsEnforced
                    }).ToList()
                },
                CreatedBy = request.CreatedBy
            };

            var result = await _service.CreateGenesisAnchorAsync(domainRequest, context.CancellationToken);
            return new CreateGenesisAnchorResponse
            {
                Success = result.Success,
                EpochId = Str(result.EpochId),
                GenesisHash = Str(result.GenesisHash),
                MerkleRoot = Str(result.MerkleRoot),
                ErrorCode = Str(result.ErrorCode),
                ErrorMessage = Str(result.ErrorMessage)
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "CreateGenesisAnchor failed");
            throw new RpcException(new Status(StatusCode.Internal, $"CreateGenesisAnchor failed: {ex.Message}"));
        }
    }

    public override async Task<VerifyGenesisAnchorResponse> VerifyGenesisAnchor(VerifyGenesisAnchorRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.EpochId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "EpochId is required."));

        try
        {
            var result = await _service.VerifyGenesisAnchorAsync(
                new Anchoring.VerifyGenesisAnchorRequest { EpochId = request.EpochId }, context.CancellationToken);

            var response = new VerifyGenesisAnchorResponse
            {
                Success = result.IsMatch,
                Status = Str(result.VerificationStatus),
                GenesisHashMatch = result.ComputedGenesisHash == result.StoredGenesisHash,
                MerkleRootMatch = result.ComputedMerkleRoot == result.StoredMerkleRoot,
                RulesetChecksumMatch = result.RulesetChecksumMatch
            };
            response.Discrepancies.AddRange(result.Discrepancies);
            return response;
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "VerifyGenesisAnchor failed");
            throw new RpcException(new Status(StatusCode.Internal, $"VerifyGenesisAnchor failed: {ex.Message}"));
        }
    }

    public override async Task<GetGenesisAnchorResponse> GetGenesisAnchor(GetGenesisAnchorRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.EpochId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "EpochId is required."));

        try
        {
            var anchor = await _service.GetEpochByIdAsync(request.EpochId, context.CancellationToken);
            return anchor is null
                ? new GetGenesisAnchorResponse { Found = false }
                : new GetGenesisAnchorResponse { Found = true, Anchor = ToProto(anchor) };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GetGenesisAnchor failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetGenesisAnchor failed: {ex.Message}"));
        }
    }

    public override async Task<GetGenesisAnchorResponse> GetCurrentAnchor(GetCurrentAnchorRequest request, ServerCallContext context)
    {
        try
        {
            var anchor = await _service.GetCurrentEpochAsync(context.CancellationToken);
            return anchor is null
                ? new GetGenesisAnchorResponse { Found = false }
                : new GetGenesisAnchorResponse { Found = true, Anchor = ToProto(anchor) };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GetCurrentAnchor failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetCurrentAnchor failed: {ex.Message}"));
        }
    }

    public override async Task<GetAnchorHistoryResponse> GetAnchorHistory(GetAnchorHistoryRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));

        try
        {
            var limit = request.Limit > 0 ? request.Limit : 100;
            var anchors = await _service.GetEpochHistoryAsync(limit, context.CancellationToken);
            var response = new GetAnchorHistoryResponse();
            response.Anchors.AddRange(anchors.Select(ToProto));
            return response;
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GetAnchorHistory failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetAnchorHistory failed: {ex.Message}"));
        }
    }

    private static GenesisAnchorRecord ToProto(Anchoring.GenesisAnchorRecord record) => new()
    {
        EpochId = Str(record.EpochId),
        GenesisHash = Str(record.GenesisHash),
        MerkleRoot = Str(record.MerkleRoot),
        RulesetChecksum = Str(record.RulesetChecksum),
        State = record.State.ToString(),
        CreatedAtUtc = GenesisProtoConvert.ToProto(record.CreatedAtUtc),
        AnchoredAtUtc = ToProtoNullable(record.AnchoredAtUtc),
        CreatedBy = Str(record.CreatedBy),
        KoreIdCount = record.KoreIdCount,
        VaultCount = record.VaultCount,
        TotalOpeningBalance = GenesisProtoConvert.ToProto(record.TotalOpeningBalance),
        OpeningBalanceCurrency = Str(record.OpeningBalanceCurrency),
        PreviousEpochId = Str(record.PreviousEpochId),
        PreviousGenesisHash = Str(record.PreviousGenesisHash),
        LickSignature = Str(record.LickSignature)
    };
}

public sealed class ActivationGrpcServiceImpl : ActivationGrpcService.ActivationGrpcServiceBase
{
    private readonly Activation.IActivationService _service;
    private readonly ILogger<ActivationGrpcServiceImpl> _logger;

    public ActivationGrpcServiceImpl(Activation.IActivationService service, ILogger<ActivationGrpcServiceImpl> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<TransitionStateResponse> TransitionState(TransitionStateRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.EpochId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "EpochId is required."));
        if (string.IsNullOrWhiteSpace(request.TransitionedBy))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "TransitionedBy is required."));

        try
        {
            var result = await _service.TransitionStateAsync(new Activation.ActivationTransitionRequest
            {
                EpochId = request.EpochId,
                TargetState = ParseEnum<Activation.ActivationState>(request.TargetState, "TargetState"),
                TransitionedBy = request.TransitionedBy,
                Reason = Str(request.Reason)
            }, context.CancellationToken);

            return new TransitionStateResponse
            {
                Success = result.Success,
                ActivationId = Str(result.ActivationId),
                PreviousState = result.PreviousState.ToString(),
                CurrentState = result.CurrentState.ToString(),
                TransitionedAtUtc = GenesisProtoConvert.ToProto(result.TransitionedAtUtc),
                ErrorCode = Str(result.ErrorCode),
                ErrorMessage = Str(result.ErrorMessage)
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "TransitionState failed");
            throw new RpcException(new Status(StatusCode.Internal, $"TransitionState failed: {ex.Message}"));
        }
    }

    public override async Task<GetActivationResponse> GetCurrentActivation(GetCurrentActivationRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.EpochId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "EpochId is required."));

        try
        {
            var record = await _service.GetCurrentActivationAsync(request.EpochId, context.CancellationToken);
            return record is null
                ? new GetActivationResponse { Found = false }
                : new GetActivationResponse { Found = true, Activation = ToProto(record) };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GetCurrentActivation failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetCurrentActivation failed: {ex.Message}"));
        }
    }

    public override async Task<GetActivationHistoryResponse> GetActivationHistory(GetActivationHistoryRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.EpochId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "EpochId is required."));

        try
        {
            var limit = request.Limit > 0 ? request.Limit : 100;
            var records = await _service.GetActivationHistoryAsync(request.EpochId, limit, context.CancellationToken);
            var response = new GetActivationHistoryResponse();
            response.Activations.AddRange(records.Select(ToProto));
            return response;
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GetActivationHistory failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetActivationHistory failed: {ex.Message}"));
        }
    }

    private static ActivationRecord ToProto(Activation.ActivationRecord record) => new()
    {
        ActivationId = Str(record.ActivationId),
        EpochId = Str(record.EpochId),
        CurrentState = record.CurrentState.ToString(),
        PreviousState = record.PreviousState?.ToString() ?? string.Empty,
        CreatedAtUtc = GenesisProtoConvert.ToProto(record.CreatedAtUtc),
        ActivatedAtUtc = ToProtoNullable(record.ActivatedAtUtc),
        LastTransitionAtUtc = ToProtoNullable(record.LastTransitionAtUtc),
        TransitionedBy = Str(record.TransitionedBy),
        TransitionReason = Str(record.TransitionReason),
        LickSignature = Str(record.LickSignature)
    };
}

public sealed class VaultPostingGrpcServiceImpl : VaultPostingGrpcService.VaultPostingGrpcServiceBase
{
    private readonly Activation.IVaultPostingEngine _service;
    private readonly ILogger<VaultPostingGrpcServiceImpl> _logger;

    public VaultPostingGrpcServiceImpl(Activation.IVaultPostingEngine service, ILogger<VaultPostingGrpcServiceImpl> logger)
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
        if (string.IsNullOrWhiteSpace(request.EpochId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "EpochId is required."));
        if (string.IsNullOrWhiteSpace(request.TransactionId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "TransactionId is required."));
        if (string.IsNullOrWhiteSpace(request.PostedBy))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "PostedBy is required."));

        try
        {
            var result = await _service.PostAsync(new Activation.VaultPostingRequest
            {
                VaultId = request.VaultId,
                EpochId = request.EpochId,
                TransactionId = request.TransactionId,
                Type = ParseEnum<Activation.PostingType>(request.Type, "Type"),
                Amount = ToDecimal(request.Amount),
                Currency = Str(request.Currency),
                Narrative = Str(request.Narrative),
                PostedBy = request.PostedBy,
                CounterpartyVaultId = string.IsNullOrWhiteSpace(request.CounterpartyVaultId) ? null : request.CounterpartyVaultId,
                ExternalReference = string.IsNullOrWhiteSpace(request.ExternalReference) ? null : request.ExternalReference
            }, context.CancellationToken);

            return new VaultPostingResponse
            {
                Success = result.Success,
                PostingId = Str(result.PostingId),
                Admissibility = result.Admissibility.ToString(),
                BalanceBefore = GenesisProtoConvert.ToProto(result.BalanceBefore),
                BalanceAfter = GenesisProtoConvert.ToProto(result.BalanceAfter),
                PostedAtUtc = GenesisProtoConvert.ToProto(result.PostedAtUtc),
                PostingHash = Str(result.PostingHash),
                ErrorCode = Str(result.ErrorCode),
                ErrorMessage = Str(result.ErrorMessage)
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Post failed for {VaultId}", request.VaultId);
            throw new RpcException(new Status(StatusCode.Internal, $"Post failed: {ex.Message}"));
        }
    }

    public override async Task<CheckAdmissibilityResponse> CheckAdmissibility(CheckAdmissibilityRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.VaultId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "VaultId is required."));
        if (string.IsNullOrWhiteSpace(request.EpochId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "EpochId is required."));

        try
        {
            var admissibility = await _service.CheckAdmissibilityAsync(new Activation.VaultPostingRequest
            {
                VaultId = request.VaultId,
                EpochId = request.EpochId,
                Type = ParseEnum<Activation.PostingType>(request.Type, "Type"),
                Amount = ToDecimal(request.Amount),
                Currency = Str(request.Currency)
            }, context.CancellationToken);

            return new CheckAdmissibilityResponse { Admissibility = admissibility.ToString() };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "CheckAdmissibility failed");
            throw new RpcException(new Status(StatusCode.Internal, $"CheckAdmissibility failed: {ex.Message}"));
        }
    }

    public override async Task<GetBalanceSnapshotResponse> GetBalanceSnapshot(GetBalanceSnapshotRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.VaultId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "VaultId is required."));
        if (string.IsNullOrWhiteSpace(request.EpochId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "EpochId is required."));

        try
        {
            var s = await _service.GetBalanceSnapshotAsync(request.VaultId, request.EpochId, context.CancellationToken);
            return new GetBalanceSnapshotResponse
            {
                VaultId = Str(s.VaultId),
                EpochId = Str(s.EpochId),
                LedgerBalance = GenesisProtoConvert.ToProto(s.LedgerBalance),
                AvailableBalance = GenesisProtoConvert.ToProto(s.AvailableBalance),
                PendingDebits = GenesisProtoConvert.ToProto(s.PendingDebits),
                PendingCredits = GenesisProtoConvert.ToProto(s.PendingCredits),
                HeldAmount = GenesisProtoConvert.ToProto(s.HeldAmount),
                Currency = Str(s.Currency),
                SnapshotAtUtc = GenesisProtoConvert.ToProto(s.SnapshotAtUtc)
            };
        }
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
        if (string.IsNullOrWhiteSpace(request.EpochId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "EpochId is required."));

        try
        {
            var result = await _service.ReconcileAsync(new Activation.BalanceReconciliationRequest
            {
                VaultId = request.VaultId,
                EpochId = request.EpochId,
                ExpectedBalance = ToDecimal(request.ExpectedBalance),
                Currency = Str(request.Currency),
                ReconciliationSource = Str(request.ReconciliationSource),
                AsOfDateUtc = DateTime.UtcNow
            }, context.CancellationToken);

            var response = new ReconcileResponse
            {
                IsReconciled = result.IsReconciled,
                LedgerBalance = GenesisProtoConvert.ToProto(result.LedgerBalance),
                ExpectedBalance = GenesisProtoConvert.ToProto(result.ExpectedBalance),
                Difference = GenesisProtoConvert.ToProto(result.Difference)
            };
            response.Discrepancies.AddRange(result.Discrepancies.Select(d => new ReconciliationDiscrepancy
            {
                DiscrepancyId = Str(d.DiscrepancyId),
                Type = Str(d.Type),
                Description = Str(d.Description),
                Amount = GenesisProtoConvert.ToProto(d.Amount)
            }));
            return response;
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Reconcile failed");
            throw new RpcException(new Status(StatusCode.Internal, $"Reconcile failed: {ex.Message}"));
        }
    }

    public override async Task<GetPostingHistoryResponse> GetPostingHistory(GetPostingHistoryRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.VaultId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "VaultId is required."));
        if (string.IsNullOrWhiteSpace(request.EpochId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "EpochId is required."));

        try
        {
            var limit = request.Limit > 0 ? request.Limit : 100;
            var postings = await _service.GetPostingHistoryAsync(request.VaultId, request.EpochId, limit, context.CancellationToken);
            var response = new GetPostingHistoryResponse();
            response.Postings.AddRange(postings.Select(p => new VaultPostingEntry
            {
                PostingId = Str(p.PostingId),
                VaultId = Str(p.VaultId),
                EpochId = Str(p.EpochId),
                TransactionId = Str(p.TransactionId),
                Type = p.Type.ToString(),
                Amount = GenesisProtoConvert.ToProto(p.Amount),
                Currency = Str(p.Currency),
                BalanceBefore = GenesisProtoConvert.ToProto(p.BalanceBefore),
                BalanceAfter = GenesisProtoConvert.ToProto(p.BalanceAfter),
                Admissibility = p.Admissibility.ToString(),
                PostedAtUtc = GenesisProtoConvert.ToProto(p.PostedAtUtc),
                PostedBy = Str(p.PostedBy),
                Narrative = Str(p.Narrative),
                Hash = Str(p.Hash)
            }));
            return response;
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GetPostingHistory failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetPostingHistory failed: {ex.Message}"));
        }
    }
}

public sealed class SentinelObserverGrpcServiceImpl : SentinelObserverGrpcService.SentinelObserverGrpcServiceBase
{
    private readonly Activation.ISentinelObserver _service;
    private readonly ILogger<SentinelObserverGrpcServiceImpl> _logger;

    public SentinelObserverGrpcServiceImpl(Activation.ISentinelObserver service, ILogger<SentinelObserverGrpcServiceImpl> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<SentinelAlertResponse> CheckPostingDelay(CheckPostingDelayRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.VaultId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "VaultId is required."));
        if (string.IsNullOrWhiteSpace(request.EpochId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "EpochId is required."));

        try
        {
            var alert = await _service.CheckPostingDelayAsync(request.VaultId, request.EpochId, context.CancellationToken);
            return ToResponse(alert);
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "CheckPostingDelay failed");
            throw new RpcException(new Status(StatusCode.Internal, $"CheckPostingDelay failed: {ex.Message}"));
        }
    }

    public override async Task<SentinelAlertResponse> CheckLedgerDrift(CheckLedgerDriftRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.VaultId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "VaultId is required."));
        if (string.IsNullOrWhiteSpace(request.EpochId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "EpochId is required."));

        try
        {
            var alert = await _service.CheckLedgerDriftAsync(request.VaultId, request.EpochId, context.CancellationToken);
            return ToResponse(alert);
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "CheckLedgerDrift failed");
            throw new RpcException(new Status(StatusCode.Internal, $"CheckLedgerDrift failed: {ex.Message}"));
        }
    }

    public override async Task<GetActiveAlertsResponse> GetActiveAlerts(GetActiveAlertsRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.EpochId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "EpochId is required."));

        try
        {
            var alerts = await _service.GetActiveAlertsAsync(request.EpochId, context.CancellationToken);
            var response = new GetActiveAlertsResponse();
            response.Alerts.AddRange(alerts.Select(ToProto));
            return response;
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GetActiveAlerts failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetActiveAlerts failed: {ex.Message}"));
        }
    }

    public override async Task<AcknowledgeAlertResponse> AcknowledgeAlert(AcknowledgeAlertRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.AlertId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "AlertId is required."));
        if (string.IsNullOrWhiteSpace(request.AcknowledgedBy))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "AcknowledgedBy is required."));

        try
        {
            var ok = await _service.AcknowledgeAlertAsync(request.AlertId, request.AcknowledgedBy, context.CancellationToken);
            return new AcknowledgeAlertResponse { Success = ok };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "AcknowledgeAlert failed");
            throw new RpcException(new Status(StatusCode.Internal, $"AcknowledgeAlert failed: {ex.Message}"));
        }
    }

    public override async Task<ResolveAlertResponse> ResolveAlert(ResolveAlertRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.AlertId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "AlertId is required."));
        if (string.IsNullOrWhiteSpace(request.ResolvedBy))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "ResolvedBy is required."));

        try
        {
            var ok = await _service.ResolveAlertAsync(request.AlertId, request.ResolvedBy, Str(request.Resolution), context.CancellationToken);
            return new ResolveAlertResponse { Success = ok };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "ResolveAlert failed");
            throw new RpcException(new Status(StatusCode.Internal, $"ResolveAlert failed: {ex.Message}"));
        }
    }

    private static SentinelAlertResponse ToResponse(Activation.SentinelObserverAlert? alert) =>
        alert is null
            ? new SentinelAlertResponse { AlertTriggered = false }
            : new SentinelAlertResponse { AlertTriggered = true, Alert = ToProto(alert) };

    private static SentinelObserverAlert ToProto(Activation.SentinelObserverAlert a) => new()
    {
        AlertId = Str(a.AlertId),
        EpochId = Str(a.EpochId),
        VaultId = Str(a.VaultId),
        Mode = a.Mode.ToString(),
        AlertType = a.AlertType.ToString(),
        Description = Str(a.Description),
        DriftAmount = ToProtoNullable(a.DriftAmount),
        PostingDelaySeconds = ToSeconds(a.PostingDelay),
        DetectedAtUtc = GenesisProtoConvert.ToProto(a.DetectedAtUtc),
        IsActive = a.IsActive,
        EscalationLevel = a.EscalationLevel
    };
}

public sealed class LedgerMappingGrpcServiceImpl : LedgerMappingGrpcService.LedgerMappingGrpcServiceBase
{
    private readonly Recognition.ILedgerMappingEngine _service;
    private readonly ILogger<LedgerMappingGrpcServiceImpl> _logger;

    public LedgerMappingGrpcServiceImpl(Recognition.ILedgerMappingEngine service, ILogger<LedgerMappingGrpcServiceImpl> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<CreateMappingResponse> CreateMapping(CreateMappingRequest request, ServerCallContext context)
    {
        if (request?.Mapping is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Mapping is required."));
        if (string.IsNullOrWhiteSpace(request.Mapping.InternalId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Mapping.InternalId is required."));

        try
        {
            var created = await _service.CreateMappingAsync(ToDomain(request.Mapping), context.CancellationToken);
            return new CreateMappingResponse { Success = true, MappingId = Str(created.MappingId) };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "CreateMapping failed");
            throw new RpcException(new Status(StatusCode.Internal, $"CreateMapping failed: {ex.Message}"));
        }
    }

    public override async Task<GetMappingResponse> GetMapping(GetMappingRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.InternalId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "InternalId is required."));

        try
        {
            var mapping = await _service.GetMappingAsync(
                request.InternalId, ParseEnum<Recognition.MappingType>(request.Type, "Type"), context.CancellationToken);
            return mapping is null
                ? new GetMappingResponse { Found = false }
                : new GetMappingResponse { Found = true, Mapping = ToProto(mapping) };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GetMapping failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetMapping failed: {ex.Message}"));
        }
    }

    public override async Task<GetMappingsForEpochResponse> GetMappingsForEpoch(GetMappingsForEpochRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.EpochId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "EpochId is required."));

        try
        {
            var mappings = await _service.GetMappingsForEpochAsync(request.EpochId, context.CancellationToken);
            var response = new GetMappingsForEpochResponse();
            response.Mappings.AddRange(mappings.Select(ToProto));
            return response;
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GetMappingsForEpoch failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetMappingsForEpoch failed: {ex.Message}"));
        }
    }

    public override async Task<VerifyMappingResponse> VerifyMapping(VerifyMappingRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.MappingId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "MappingId is required."));

        try
        {
            var ok = await _service.VerifyMappingAsync(request.MappingId, context.CancellationToken);
            return new VerifyMappingResponse { Success = ok };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "VerifyMapping failed");
            throw new RpcException(new Status(StatusCode.Internal, $"VerifyMapping failed: {ex.Message}"));
        }
    }

    private static Recognition.LedgerMappingEntry ToDomain(LedgerMappingEntry m) => new()
    {
        MappingId = Str(m.MappingId),
        EpochId = Str(m.EpochId),
        Type = ParseEnum<Recognition.MappingType>(m.Type, "Mapping.Type"),
        InternalId = Str(m.InternalId),
        InternalName = Str(m.InternalName),
        ExternalId = Str(m.ExternalId),
        ExternalName = Str(m.ExternalName),
        BankCode = Str(m.BankCode),
        BankName = Str(m.BankName),
        Currency = Str(m.Currency),
        AccountType = Str(m.AccountType),
        IsActive = m.IsActive,
        CreatedAtUtc = ToDateTime(m.CreatedAtUtc),
        VerificationStatus = Str(m.VerificationStatus)
    };

    private static LedgerMappingEntry ToProto(Recognition.LedgerMappingEntry m) => new()
    {
        MappingId = Str(m.MappingId),
        EpochId = Str(m.EpochId),
        Type = m.Type.ToString(),
        InternalId = Str(m.InternalId),
        InternalName = Str(m.InternalName),
        ExternalId = Str(m.ExternalId),
        ExternalName = Str(m.ExternalName),
        BankCode = Str(m.BankCode),
        BankName = Str(m.BankName),
        Currency = Str(m.Currency),
        AccountType = Str(m.AccountType),
        IsActive = m.IsActive,
        CreatedAtUtc = GenesisProtoConvert.ToProto(m.CreatedAtUtc),
        VerificationStatus = Str(m.VerificationStatus)
    };
}

public sealed class PostingInstructionGrpcServiceImpl : PostingInstructionGrpcService.PostingInstructionGrpcServiceBase
{
    private readonly Recognition.IPostingInstructionGenerator _service;
    private readonly ILogger<PostingInstructionGrpcServiceImpl> _logger;

    public PostingInstructionGrpcServiceImpl(Recognition.IPostingInstructionGenerator service, ILogger<PostingInstructionGrpcServiceImpl> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<GenerateInstructionsResponse> GenerateInstructions(GenerateInstructionsRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.EpochId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "EpochId is required."));
        if (request.Instructions.Count == 0)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "At least one instruction is required."));

        try
        {
            var result = await _service.GenerateAsync(new Recognition.GeneratePostingInstructionsRequest
            {
                EpochId = request.EpochId,
                GeneratedBy = Str(request.GeneratedBy),
                ValueDate = ToDateTime(request.ValueDate),
                Instructions = request.Instructions.Select(i => new Recognition.PostingInstructionInput
                {
                    SourceVaultId = Str(i.SourceVaultId),
                    TargetVaultId = Str(i.TargetVaultId),
                    Amount = ToDecimal(i.Amount),
                    Currency = Str(i.Currency),
                    Narrative = Str(i.Narrative),
                    ExternalReference = string.IsNullOrWhiteSpace(i.ExternalReference) ? null : i.ExternalReference
                }).ToList()
            }, context.CancellationToken);

            var response = new GenerateInstructionsResponse
            {
                Success = result.Success,
                ErrorCode = Str(result.ErrorCode),
                ErrorMessage = Str(result.ErrorMessage)
            };
            response.Instructions.AddRange(result.Instructions.Select(ToProto));
            return response;
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GenerateInstructions failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GenerateInstructions failed: {ex.Message}"));
        }
    }

    public override async Task<GetInstructionResponse> GetInstruction(GetInstructionRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.InstructionId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "InstructionId is required."));

        try
        {
            var instruction = await _service.GetInstructionAsync(request.InstructionId, context.CancellationToken);
            return instruction is null
                ? new GetInstructionResponse { Found = false }
                : new GetInstructionResponse { Found = true, Instruction = ToProto(instruction) };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GetInstruction failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetInstruction failed: {ex.Message}"));
        }
    }

    public override async Task<ApproveInstructionResponse> ApproveInstruction(ApproveInstructionRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.InstructionId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "InstructionId is required."));
        if (string.IsNullOrWhiteSpace(request.ApproverId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "ApproverId is required."));

        try
        {
            var ok = await _service.ApproveInstructionAsync(
                request.InstructionId, request.ApproverId, Str(request.ApproverName), Str(request.ApproverRole),
                string.IsNullOrWhiteSpace(request.Comments) ? null : request.Comments, context.CancellationToken);
            return new ApproveInstructionResponse { Success = ok };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "ApproveInstruction failed");
            throw new RpcException(new Status(StatusCode.Internal, $"ApproveInstruction failed: {ex.Message}"));
        }
    }

    public override async Task<ExecuteInstructionResponse> ExecuteInstruction(ExecuteInstructionRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.InstructionId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "InstructionId is required."));
        if (string.IsNullOrWhiteSpace(request.ExecutedBy))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "ExecutedBy is required."));

        try
        {
            var ok = await _service.ExecuteInstructionAsync(
                request.InstructionId, request.ExecutedBy,
                string.IsNullOrWhiteSpace(request.BankReference) ? null : request.BankReference, context.CancellationToken);
            return new ExecuteInstructionResponse { Success = ok };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "ExecuteInstruction failed");
            throw new RpcException(new Status(StatusCode.Internal, $"ExecuteInstruction failed: {ex.Message}"));
        }
    }

    private static PostingInstruction ToProto(Recognition.PostingInstruction i) => new()
    {
        InstructionId = Str(i.InstructionId),
        EpochId = Str(i.EpochId),
        SequenceNumber = i.SequenceNumber,
        SourceAccount = Str(i.SourceAccount),
        SourceAccountName = Str(i.SourceAccountName),
        TargetAccount = Str(i.TargetAccount),
        TargetAccountName = Str(i.TargetAccountName),
        Amount = GenesisProtoConvert.ToProto(i.Amount),
        Currency = Str(i.Currency),
        ValueDate = GenesisProtoConvert.ToProto(i.ValueDate),
        Narrative = Str(i.Narrative),
        InternalReference = Str(i.InternalReference),
        ExternalReference = Str(i.ExternalReference),
        Status = i.Status.ToString(),
        CreatedAtUtc = GenesisProtoConvert.ToProto(i.CreatedAtUtc)
    };
}

public sealed class TechnicianPackGrpcServiceImpl : TechnicianPackGrpcService.TechnicianPackGrpcServiceBase
{
    private readonly Recognition.ITechnicianPackGenerator _service;
    private readonly ILogger<TechnicianPackGrpcServiceImpl> _logger;

    public TechnicianPackGrpcServiceImpl(Recognition.ITechnicianPackGenerator service, ILogger<TechnicianPackGrpcServiceImpl> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<GeneratePackResponse> GeneratePack(GeneratePackRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.EpochId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "EpochId is required."));
        if (request.PostingInstructionIds.Count == 0)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "At least one posting instruction id is required."));

        try
        {
            var result = await _service.GenerateAsync(new Recognition.GenerateTechnicianPackRequest
            {
                EpochId = request.EpochId,
                PostingInstructionIds = request.PostingInstructionIds.ToList(),
                GeneratedBy = Str(request.GeneratedBy),
                IncludeMT103 = request.IncludeMt103,
                IncludeMT910 = request.IncludeMt910
            }, context.CancellationToken);

            var response = new GeneratePackResponse
            {
                Success = result.Success,
                ErrorCode = Str(result.ErrorCode),
                ErrorMessage = Str(result.ErrorMessage)
            };
            if (result.Pack is not null)
            {
                response.PackId = Str(result.Pack.PackId);
                response.PackHash = Str(result.Pack.PackHash);
                response.PostingInstructionsPdf = Google.Protobuf.ByteString.CopyFrom(result.Pack.PostingInstructionsPdf);
                response.LedgerMapCsv = Google.Protobuf.ByteString.CopyFrom(result.Pack.LedgerMapCsv);
                response.OpsRunbookMd = Google.Protobuf.ByteString.CopyFrom(result.Pack.OpsRunbookMd);
            }
            return response;
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GeneratePack failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GeneratePack failed: {ex.Message}"));
        }
    }
}

public sealed class LiquidityStateGrpcServiceImpl : LiquidityStateGrpcService.LiquidityStateGrpcServiceBase
{
    private readonly Liquidity.ILiquidityStateService _service;
    private readonly ILogger<LiquidityStateGrpcServiceImpl> _logger;

    public LiquidityStateGrpcServiceImpl(Liquidity.ILiquidityStateService service, ILogger<LiquidityStateGrpcServiceImpl> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<UpdateLiquidityStateResponse> UpdateState(UpdateLiquidityStateRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.VaultId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "VaultId is required."));
        if (string.IsNullOrWhiteSpace(request.EpochId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "EpochId is required."));
        if (string.IsNullOrWhiteSpace(request.UpdatedBy))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "UpdatedBy is required."));

        try
        {
            var result = await _service.UpdateStateAsync(new Liquidity.UpdateLiquidityStateRequest
            {
                VaultId = request.VaultId,
                BankAccountId = Str(request.BankAccountId),
                EpochId = request.EpochId,
                NewFlags = (Liquidity.LiquidityStateFlags)request.NewFlags,
                VisibleBalance = ToDecimalNullable(request.VisibleBalance),
                PostedBalance = ToDecimalNullable(request.PostedBalance),
                SpendableBalance = ToDecimalNullable(request.SpendableBalance),
                RestrictedBalance = ToDecimalNullable(request.RestrictedBalance),
                UpdatedBy = request.UpdatedBy,
                Reason = Str(request.Reason)
            }, context.CancellationToken);

            return new UpdateLiquidityStateResponse
            {
                Success = result.Success,
                StateId = Str(result.StateId),
                PreviousFlags = (int)result.PreviousFlags,
                CurrentFlags = (int)result.CurrentFlags,
                UpdatedAtUtc = GenesisProtoConvert.ToProto(result.UpdatedAtUtc),
                TriggeredAlert = result.TriggeredAlert is null ? null : SentinelActiveModeGrpcServiceImpl.ToProto(result.TriggeredAlert),
                ErrorCode = Str(result.ErrorCode),
                ErrorMessage = Str(result.ErrorMessage)
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "UpdateState failed");
            throw new RpcException(new Status(StatusCode.Internal, $"UpdateState failed: {ex.Message}"));
        }
    }

    public override async Task<GetLiquidityStateResponse> GetCurrentState(GetCurrentLiquidityStateRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.VaultId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "VaultId is required."));
        if (string.IsNullOrWhiteSpace(request.EpochId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "EpochId is required."));

        try
        {
            var state = await _service.GetCurrentStateAsync(request.VaultId, request.EpochId, context.CancellationToken);
            return state is null
                ? new GetLiquidityStateResponse { Found = false }
                : new GetLiquidityStateResponse { Found = true, State = ToProto(state) };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GetCurrentState failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetCurrentState failed: {ex.Message}"));
        }
    }

    public override async Task<GetLiquidityStateHistoryResponse> GetStateHistory(GetLiquidityStateHistoryRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.VaultId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "VaultId is required."));
        if (string.IsNullOrWhiteSpace(request.EpochId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "EpochId is required."));

        try
        {
            var limit = request.Limit > 0 ? request.Limit : 100;
            var states = await _service.GetStateHistoryAsync(request.VaultId, request.EpochId, limit, context.CancellationToken);
            var response = new GetLiquidityStateHistoryResponse();
            response.States.AddRange(states.Select(ToProto));
            return response;
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GetStateHistory failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetStateHistory failed: {ex.Message}"));
        }
    }

    internal static LiquidityStateRecord ToProto(Liquidity.LiquidityStateRecord s) => new()
    {
        StateId = Str(s.StateId),
        EpochId = Str(s.EpochId),
        VaultId = Str(s.VaultId),
        BankAccountId = Str(s.BankAccountId),
        Flags = (int)s.Flags,
        TotalBalance = GenesisProtoConvert.ToProto(s.TotalBalance),
        VisibleBalance = GenesisProtoConvert.ToProto(s.VisibleBalance),
        PostedBalance = GenesisProtoConvert.ToProto(s.PostedBalance),
        SpendableBalance = GenesisProtoConvert.ToProto(s.SpendableBalance),
        RestrictedBalance = GenesisProtoConvert.ToProto(s.RestrictedBalance),
        HeldBalance = GenesisProtoConvert.ToProto(s.HeldBalance),
        Currency = Str(s.Currency),
        StateAsOfUtc = GenesisProtoConvert.ToProto(s.StateAsOfUtc),
        StateHash = Str(s.StateHash)
    };
}

public sealed class BankVaultMirrorGrpcServiceImpl : BankVaultMirrorGrpcService.BankVaultMirrorGrpcServiceBase
{
    private readonly Liquidity.IBankVaultMirrorEngine _service;
    private readonly ILogger<BankVaultMirrorGrpcServiceImpl> _logger;

    public BankVaultMirrorGrpcServiceImpl(Liquidity.IBankVaultMirrorEngine service, ILogger<BankVaultMirrorGrpcServiceImpl> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<SyncBankVaultMirrorResponse> Sync(SyncBankVaultMirrorRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.VaultId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "VaultId is required."));
        if (string.IsNullOrWhiteSpace(request.BankAccountId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "BankAccountId is required."));
        if (string.IsNullOrWhiteSpace(request.EpochId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "EpochId is required."));

        try
        {
            var result = await _service.SyncAsync(new Liquidity.SyncBankVaultMirrorRequest
            {
                VaultId = request.VaultId,
                BankAccountId = request.BankAccountId,
                EpochId = request.EpochId,
                BankBalance = ToDecimal(request.BankBalance),
                BankBalanceAsOf = ToDateTime(request.BankBalanceAsOf),
                SyncedBy = Str(request.SyncedBy)
            }, context.CancellationToken);

            return new SyncBankVaultMirrorResponse
            {
                Success = result.Success,
                MirrorId = Str(result.MirrorId),
                SyncStatus = result.SyncStatus.ToString(),
                VaultBalance = GenesisProtoConvert.ToProto(result.VaultBalance),
                BankBalance = GenesisProtoConvert.ToProto(result.BankBalance),
                Drift = GenesisProtoConvert.ToProto(result.Drift),
                DriftRecord = result.DriftRecord is null ? null : ToProto(result.DriftRecord),
                TriggeredAlert = result.TriggeredAlert is null ? null : SentinelActiveModeGrpcServiceImpl.ToProto(result.TriggeredAlert),
                ErrorCode = Str(result.ErrorCode),
                ErrorMessage = Str(result.ErrorMessage)
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Sync failed");
            throw new RpcException(new Status(StatusCode.Internal, $"Sync failed: {ex.Message}"));
        }
    }

    public override async Task<GetMirrorResponse> GetMirror(GetMirrorRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.VaultId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "VaultId is required."));
        if (string.IsNullOrWhiteSpace(request.BankAccountId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "BankAccountId is required."));

        try
        {
            var mirror = await _service.GetMirrorAsync(request.VaultId, request.BankAccountId, context.CancellationToken);
            return mirror is null
                ? new GetMirrorResponse { Found = false }
                : new GetMirrorResponse { Found = true, Mirror = ToProto(mirror) };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GetMirror failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetMirror failed: {ex.Message}"));
        }
    }

    public override async Task<GetMirrorsForEpochResponse> GetMirrorsForEpoch(GetMirrorsForEpochRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.EpochId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "EpochId is required."));

        try
        {
            var mirrors = await _service.GetMirrorsForEpochAsync(request.EpochId, context.CancellationToken);
            var response = new GetMirrorsForEpochResponse();
            response.Mirrors.AddRange(mirrors.Select(ToProto));
            return response;
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GetMirrorsForEpoch failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetMirrorsForEpoch failed: {ex.Message}"));
        }
    }

    public override async Task<GetActiveDriftsResponse> GetActiveDrifts(GetActiveDriftsRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.EpochId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "EpochId is required."));

        try
        {
            var drifts = await _service.GetActiveDriftsAsync(request.EpochId, context.CancellationToken);
            var response = new GetActiveDriftsResponse();
            response.Drifts.AddRange(drifts.Select(ToProto));
            return response;
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GetActiveDrifts failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetActiveDrifts failed: {ex.Message}"));
        }
    }

    private static BankVaultMirrorRecord ToProto(Liquidity.BankVaultMirrorRecord m) => new()
    {
        MirrorId = Str(m.MirrorId),
        EpochId = Str(m.EpochId),
        VaultId = Str(m.VaultId),
        BankAccountId = Str(m.BankAccountId),
        BankCode = Str(m.BankCode),
        BankName = Str(m.BankName),
        VaultBalance = GenesisProtoConvert.ToProto(m.VaultBalance),
        BankBalance = GenesisProtoConvert.ToProto(m.BankBalance),
        Drift = GenesisProtoConvert.ToProto(m.Drift),
        Currency = Str(m.Currency),
        SyncStatus = m.SyncStatus.ToString(),
        LastSyncAtUtc = GenesisProtoConvert.ToProto(m.LastSyncAtUtc),
        ConsecutiveDriftCount = m.ConsecutiveDriftCount
    };

    private static DriftDetectionRecord ToProto(Liquidity.DriftDetectionRecord d) => new()
    {
        DriftId = Str(d.DriftId),
        MirrorId = Str(d.MirrorId),
        EpochId = Str(d.EpochId),
        VaultId = Str(d.VaultId),
        BankAccountId = Str(d.BankAccountId),
        VaultBalance = GenesisProtoConvert.ToProto(d.VaultBalance),
        BankBalance = GenesisProtoConvert.ToProto(d.BankBalance),
        DriftAmount = GenesisProtoConvert.ToProto(d.DriftAmount),
        DriftPercentage = GenesisProtoConvert.ToProto(d.DriftPercentage),
        Currency = Str(d.Currency),
        Type = d.Type.ToString(),
        Severity = d.Severity.ToString(),
        DetectedAtUtc = GenesisProtoConvert.ToProto(d.DetectedAtUtc),
        IsActive = d.IsActive
    };
}

public sealed class SentinelActiveModeGrpcServiceImpl : SentinelActiveModeGrpcService.SentinelActiveModeGrpcServiceBase
{
    private readonly Liquidity.ISentinelActiveMode _service;
    private readonly ILogger<SentinelActiveModeGrpcServiceImpl> _logger;

    public SentinelActiveModeGrpcServiceImpl(Liquidity.ISentinelActiveMode service, ILogger<SentinelActiveModeGrpcServiceImpl> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<SentinelTriggerResponse> CheckNonPosting(CheckNonPostingRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.VaultId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "VaultId is required."));
        if (string.IsNullOrWhiteSpace(request.BankAccountId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "BankAccountId is required."));
        if (string.IsNullOrWhiteSpace(request.EpochId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "EpochId is required."));

        try
        {
            var trigger = await _service.CheckNonPostingAsync(request.VaultId, request.BankAccountId, request.EpochId, context.CancellationToken);
            return ToResponse(trigger);
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "CheckNonPosting failed");
            throw new RpcException(new Status(StatusCode.Internal, $"CheckNonPosting failed: {ex.Message}"));
        }
    }

    public override async Task<SentinelTriggerResponse> CheckSoftLock(CheckSoftLockRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.VaultId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "VaultId is required."));
        if (string.IsNullOrWhiteSpace(request.EpochId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "EpochId is required."));

        try
        {
            var trigger = await _service.CheckSoftLockAsync(request.VaultId, request.EpochId, context.CancellationToken);
            return ToResponse(trigger);
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "CheckSoftLock failed");
            throw new RpcException(new Status(StatusCode.Internal, $"CheckSoftLock failed: {ex.Message}"));
        }
    }

    public override async Task<SentinelTriggerResponse> CheckAvailabilitySuppression(CheckAvailabilitySuppressionRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.VaultId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "VaultId is required."));
        if (string.IsNullOrWhiteSpace(request.EpochId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "EpochId is required."));

        try
        {
            var trigger = await _service.CheckAvailabilitySuppressionAsync(request.VaultId, request.EpochId, context.CancellationToken);
            return ToResponse(trigger);
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "CheckAvailabilitySuppression failed");
            throw new RpcException(new Status(StatusCode.Internal, $"CheckAvailabilitySuppression failed: {ex.Message}"));
        }
    }

    public override async Task<GetActiveTriggersResponse> GetActiveTriggers(GetActiveTriggersRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.EpochId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "EpochId is required."));

        try
        {
            var triggers = await _service.GetActiveTriggersAsync(request.EpochId, context.CancellationToken);
            var response = new GetActiveTriggersResponse();
            response.Triggers.AddRange(triggers.Select(ToProto));
            return response;
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GetActiveTriggers failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetActiveTriggers failed: {ex.Message}"));
        }
    }

    public override async Task<AcknowledgeTriggerResponse> AcknowledgeTrigger(AcknowledgeTriggerRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.TriggerId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "TriggerId is required."));
        if (string.IsNullOrWhiteSpace(request.AcknowledgedBy))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "AcknowledgedBy is required."));

        try
        {
            var ok = await _service.AcknowledgeTriggerAsync(request.TriggerId, request.AcknowledgedBy, context.CancellationToken);
            return new AcknowledgeTriggerResponse { Success = ok };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "AcknowledgeTrigger failed");
            throw new RpcException(new Status(StatusCode.Internal, $"AcknowledgeTrigger failed: {ex.Message}"));
        }
    }

    public override async Task<ResolveTriggerResponse> ResolveTrigger(ResolveTriggerRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.TriggerId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "TriggerId is required."));
        if (string.IsNullOrWhiteSpace(request.ResolvedBy))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "ResolvedBy is required."));

        try
        {
            var ok = await _service.ResolveTriggerAsync(request.TriggerId, request.ResolvedBy, Str(request.Resolution), context.CancellationToken);
            return new ResolveTriggerResponse { Success = ok };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "ResolveTrigger failed");
            throw new RpcException(new Status(StatusCode.Internal, $"ResolveTrigger failed: {ex.Message}"));
        }
    }

    private static SentinelTriggerResponse ToResponse(Liquidity.SentinelActiveTrigger? trigger) =>
        trigger is null
            ? new SentinelTriggerResponse { TriggerCreated = false }
            : new SentinelTriggerResponse { TriggerCreated = true, Trigger = ToProto(trigger) };

    internal static SentinelActiveTrigger ToProto(Liquidity.SentinelActiveTrigger t) => new()
    {
        TriggerId = Str(t.TriggerId),
        EpochId = Str(t.EpochId),
        VaultId = Str(t.VaultId),
        BankAccountId = Str(t.BankAccountId),
        TriggerType = t.TriggerType.ToString(),
        Description = Str(t.Description),
        Amount = ToProtoNullable(t.Amount),
        Currency = Str(t.Currency),
        DurationSeconds = ToSeconds(t.Duration),
        TriggeredAtUtc = GenesisProtoConvert.ToProto(t.TriggeredAtUtc),
        IsActive = t.IsActive,
        EscalationLevel = t.EscalationLevel,
        LickSignature = Str(t.LickSignature)
    };
}

public sealed class ForensicLedgerGrpcServiceImpl : ForensicLedgerGrpcService.ForensicLedgerGrpcServiceBase
{
    private readonly Forensics.IForensicLedgerService _service;
    private readonly ILogger<ForensicLedgerGrpcServiceImpl> _logger;

    public ForensicLedgerGrpcServiceImpl(Forensics.IForensicLedgerService service, ILogger<ForensicLedgerGrpcServiceImpl> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<CreateForensicEntryResponse> CreateEntry(CreateForensicEntryRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.EpochId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "EpochId is required."));
        if (string.IsNullOrWhiteSpace(request.TransactionId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "TransactionId is required."));
        if (string.IsNullOrWhiteSpace(request.VaultId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "VaultId is required."));
        if (string.IsNullOrWhiteSpace(request.RecordedBy))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "RecordedBy is required."));

        try
        {
            var result = await _service.CreateEntryAsync(new Forensics.CreateForensicEntryRequest
            {
                EpochId = request.EpochId,
                TransactionId = request.TransactionId,
                VaultId = request.VaultId,
                BankAccountId = string.IsNullOrWhiteSpace(request.BankAccountId) ? null : request.BankAccountId,
                EventType = ParseEnum<Forensics.ForensicEventType>(request.EventType, "EventType"),
                EventDescription = Str(request.EventDescription),
                ArrivalTimestampUtc = ToDateTime(request.ArrivalTimestampUtc),
                PostingTimestampUtc = ToDateTimeNullable(request.PostingTimestampUtc),
                Amount = ToDecimalNullable(request.Amount),
                Currency = string.IsNullOrWhiteSpace(request.Currency) ? null : request.Currency,
                UETR = string.IsNullOrWhiteSpace(request.Uetr) ? null : request.Uetr,
                RecordedBy = request.RecordedBy
            }, context.CancellationToken);

            return new CreateForensicEntryResponse
            {
                Success = result.Success,
                EntryId = Str(result.EntryId),
                EntryHash = Str(result.EntryHash),
                TriggeredAlert = result.TriggeredAlert is null ? null : SentinelForensicTriggerGrpcServiceImpl.ToProto(result.TriggeredAlert),
                ErrorCode = Str(result.ErrorCode),
                ErrorMessage = Str(result.ErrorMessage)
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "CreateEntry failed");
            throw new RpcException(new Status(StatusCode.Internal, $"CreateEntry failed: {ex.Message}"));
        }
    }

    public override async Task<GetForensicEntryResponse> GetEntry(GetForensicEntryRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.EntryId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "EntryId is required."));

        try
        {
            var entry = await _service.GetEntryAsync(request.EntryId, context.CancellationToken);
            return entry is null
                ? new GetForensicEntryResponse { Found = false }
                : new GetForensicEntryResponse { Found = true, Entry = ToProto(entry) };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GetEntry failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetEntry failed: {ex.Message}"));
        }
    }

    public override async Task<GetForensicEntriesResponse> GetEntriesForTransaction(GetEntriesForTransactionRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.TransactionId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "TransactionId is required."));

        try
        {
            var entries = await _service.GetEntriesForTransactionAsync(request.TransactionId, context.CancellationToken);
            return ToResponse(entries);
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GetEntriesForTransaction failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetEntriesForTransaction failed: {ex.Message}"));
        }
    }

    public override async Task<GetForensicEntriesResponse> GetEntriesForVault(GetEntriesForVaultRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.VaultId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "VaultId is required."));
        if (string.IsNullOrWhiteSpace(request.EpochId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "EpochId is required."));

        try
        {
            var entries = await _service.GetEntriesForVaultAsync(
                request.VaultId, request.EpochId,
                ToDateTimeNullable(request.FromUtc), ToDateTimeNullable(request.ToUtc), context.CancellationToken);
            return ToResponse(entries);
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GetEntriesForVault failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetEntriesForVault failed: {ex.Message}"));
        }
    }

    public override async Task<GetForensicEntriesResponse> GetEntriesByTimeRange(GetEntriesByTimeRangeRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.EpochId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "EpochId is required."));
        if (request.FromUtc is null || request.ToUtc is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "FromUtc and ToUtc are required."));

        try
        {
            var entries = await _service.GetEntriesByTimeRangeAsync(
                request.EpochId, ToDateTime(request.FromUtc), ToDateTime(request.ToUtc), context.CancellationToken);
            return ToResponse(entries);
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GetEntriesByTimeRange failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetEntriesByTimeRange failed: {ex.Message}"));
        }
    }

    private static GetForensicEntriesResponse ToResponse(List<Forensics.ForensicLedgerEntry> entries)
    {
        var response = new GetForensicEntriesResponse();
        response.Entries.AddRange(entries.Select(ToProto));
        return response;
    }

    private static ForensicLedgerEntry ToProto(Forensics.ForensicLedgerEntry e) => new()
    {
        EntryId = Str(e.EntryId),
        EpochId = Str(e.EpochId),
        TransactionId = Str(e.TransactionId),
        VaultId = Str(e.VaultId),
        BankAccountId = Str(e.BankAccountId),
        EventType = e.EventType.ToString(),
        EventDescription = Str(e.EventDescription),
        ArrivalTimestampUtc = GenesisProtoConvert.ToProto(e.ArrivalTimestampUtc),
        PostingTimestampUtc = ToProtoNullable(e.PostingTimestampUtc),
        PostingDelaySeconds = ToSeconds(e.PostingDelay),
        Amount = ToProtoNullable(e.Amount),
        Currency = Str(e.Currency),
        Uetr = Str(e.UETR),
        ExternalReference = Str(e.ExternalReference),
        EntryHash = Str(e.EntryHash),
        PreviousEntryHash = Str(e.PreviousEntryHash),
        LickSignature = Str(e.LickSignature),
        RecordedAtUtc = GenesisProtoConvert.ToProto(e.RecordedAtUtc),
        RecordedBy = Str(e.RecordedBy)
    };
}

public sealed class EvidenceBundleGrpcServiceImpl : EvidenceBundleGrpcService.EvidenceBundleGrpcServiceBase
{
    private readonly Forensics.IEvidenceBundleGenerator _service;
    private readonly ILogger<EvidenceBundleGrpcServiceImpl> _logger;

    public EvidenceBundleGrpcServiceImpl(Forensics.IEvidenceBundleGenerator service, ILogger<EvidenceBundleGrpcServiceImpl> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<GenerateEvidenceBundleResponse> GenerateBundle(GenerateEvidenceBundleRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.EpochId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "EpochId is required."));
        if (string.IsNullOrWhiteSpace(request.CaseReference))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "CaseReference is required."));
        if (string.IsNullOrWhiteSpace(request.GeneratedBy))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "GeneratedBy is required."));

        try
        {
            var result = await _service.GenerateAsync(new Forensics.GenerateEvidenceBundleRequest
            {
                EpochId = request.EpochId,
                CaseReference = request.CaseReference,
                Subject = Str(request.Subject),
                Description = Str(request.Description),
                EvidenceFromUtc = ToDateTime(request.EvidenceFromUtc),
                EvidenceToUtc = ToDateTime(request.EvidenceToUtc),
                TransactionIds = request.TransactionIds.ToList(),
                VaultIds = request.VaultIds.ToList(),
                GeneratedBy = request.GeneratedBy,
                Purpose = Str(request.Purpose),
                RegulatorReference = string.IsNullOrWhiteSpace(request.RegulatorReference) ? null : request.RegulatorReference,
                CourtReference = string.IsNullOrWhiteSpace(request.CourtReference) ? null : request.CourtReference,
                Signatories = request.Signatories.Select(s => new Forensics.BundleSignatory
                {
                    SignatoryId = Str(s.SignatoryId),
                    Name = Str(s.Name),
                    Role = Str(s.Role),
                    Organization = Str(s.Organization),
                    SignedAtUtc = ToDateTime(s.SignedAtUtc),
                    Signature = Str(s.Signature)
                }).ToList()
            }, context.CancellationToken);

            var response = new GenerateEvidenceBundleResponse
            {
                Success = result.Success,
                ErrorCode = Str(result.ErrorCode),
                ErrorMessage = Str(result.ErrorMessage)
            };
            if (result.Bundle is not null)
            {
                response.BundleId = Str(result.Bundle.BundleId);
                response.BundleHash = Str(result.Bundle.BundleHash);
                response.MerkleRoot = Str(result.Bundle.MerkleRoot);
                response.ForensicsReportPdf = Google.Protobuf.ByteString.CopyFrom(result.Bundle.ForensicsReportPdf);
                response.EventTimelineJson = Google.Protobuf.ByteString.CopyFrom(result.Bundle.EventTimelineJson);
                response.HashProofTxt = Google.Protobuf.ByteString.CopyFrom(result.Bundle.HashProofTxt);
            }
            return response;
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GenerateBundle failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GenerateBundle failed: {ex.Message}"));
        }
    }

    public override async Task<GetBundleResponse> GetBundle(GetBundleRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.BundleId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "BundleId is required."));

        try
        {
            var bundle = await _service.GetBundleAsync(request.BundleId, context.CancellationToken);
            return bundle is null
                ? new GetBundleResponse { Found = false }
                : new GetBundleResponse { Found = true, Bundle = ToProto(bundle) };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GetBundle failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetBundle failed: {ex.Message}"));
        }
    }

    public override async Task<GetBundlesForCaseResponse> GetBundlesForCase(GetBundlesForCaseRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.CaseReference))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "CaseReference is required."));

        try
        {
            var bundles = await _service.GetBundlesForCaseAsync(request.CaseReference, context.CancellationToken);
            var response = new GetBundlesForCaseResponse();
            response.Bundles.AddRange(bundles.Select(ToProto));
            return response;
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GetBundlesForCase failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetBundlesForCase failed: {ex.Message}"));
        }
    }

    private static EvidenceBundle ToProto(Forensics.EvidenceBundle b) => new()
    {
        BundleId = Str(b.BundleId),
        EpochId = Str(b.EpochId),
        CaseReference = Str(b.CaseReference),
        Subject = Str(b.Subject),
        Description = Str(b.Description),
        BundleCreatedAtUtc = GenesisProtoConvert.ToProto(b.BundleCreatedAtUtc),
        EvidenceFromUtc = GenesisProtoConvert.ToProto(b.EvidenceFromUtc),
        EvidenceToUtc = GenesisProtoConvert.ToProto(b.EvidenceToUtc),
        BundleHash = Str(b.BundleHash),
        MerkleRoot = Str(b.MerkleRoot),
        LickSignature = Str(b.LickSignature),
        GeneratedBy = Str(b.GeneratedBy),
        Purpose = Str(b.Purpose)
    };
}

public sealed class SentinelForensicTriggerGrpcServiceImpl : SentinelForensicTriggerGrpcService.SentinelForensicTriggerGrpcServiceBase
{
    private readonly Forensics.ISentinelForensicTriggerService _service;
    private readonly ILogger<SentinelForensicTriggerGrpcServiceImpl> _logger;

    public SentinelForensicTriggerGrpcServiceImpl(Forensics.ISentinelForensicTriggerService service, ILogger<SentinelForensicTriggerGrpcServiceImpl> logger)
    {
        _service = service ?? throw new ArgumentNullException(nameof(service));
        _logger = logger ?? throw new ArgumentNullException(nameof(logger));
    }

    public override async Task<ForensicTriggerResponse> CheckAnomaly(CheckAnomalyRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.TransactionId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "TransactionId is required."));
        if (string.IsNullOrWhiteSpace(request.VaultId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "VaultId is required."));
        if (string.IsNullOrWhiteSpace(request.EpochId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "EpochId is required."));

        try
        {
            var trigger = await _service.CheckAnomalyAsync(request.TransactionId, request.VaultId, request.EpochId, context.CancellationToken);
            return trigger is null
                ? new ForensicTriggerResponse { TriggerCreated = false }
                : new ForensicTriggerResponse { TriggerCreated = true, Trigger = ToProto(trigger) };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "CheckAnomaly failed");
            throw new RpcException(new Status(StatusCode.Internal, $"CheckAnomaly failed: {ex.Message}"));
        }
    }

    public override async Task<GetActiveForensicTriggersResponse> GetActiveTriggers(GetActiveForensicTriggersRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.EpochId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "EpochId is required."));

        try
        {
            var triggers = await _service.GetActiveTriggersAsync(request.EpochId, context.CancellationToken);
            var response = new GetActiveForensicTriggersResponse();
            response.Triggers.AddRange(triggers.Select(ToProto));
            return response;
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "GetActiveTriggers failed");
            throw new RpcException(new Status(StatusCode.Internal, $"GetActiveTriggers failed: {ex.Message}"));
        }
    }

    public override async Task<AcknowledgeForensicTriggerResponse> AcknowledgeTrigger(AcknowledgeForensicTriggerRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.TriggerId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "TriggerId is required."));
        if (string.IsNullOrWhiteSpace(request.AcknowledgedBy))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "AcknowledgedBy is required."));

        try
        {
            var ok = await _service.AcknowledgeTriggerAsync(request.TriggerId, request.AcknowledgedBy, context.CancellationToken);
            return new AcknowledgeForensicTriggerResponse { Success = ok };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "AcknowledgeTrigger failed");
            throw new RpcException(new Status(StatusCode.Internal, $"AcknowledgeTrigger failed: {ex.Message}"));
        }
    }

    public override async Task<ResolveForensicTriggerResponse> ResolveTrigger(ResolveForensicTriggerRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.TriggerId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "TriggerId is required."));
        if (string.IsNullOrWhiteSpace(request.ResolvedBy))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "ResolvedBy is required."));

        try
        {
            var ok = await _service.ResolveTriggerAsync(request.TriggerId, request.ResolvedBy, Str(request.Resolution), context.CancellationToken);
            return new ResolveForensicTriggerResponse { Success = ok };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "ResolveTrigger failed");
            throw new RpcException(new Status(StatusCode.Internal, $"ResolveTrigger failed: {ex.Message}"));
        }
    }

    public override async Task<AutoCaptureEvidenceResponse> AutoCaptureEvidence(AutoCaptureEvidenceRequest request, ServerCallContext context)
    {
        if (request is null)
            throw new RpcException(new Status(StatusCode.InvalidArgument, "Request must not be null."));
        if (string.IsNullOrWhiteSpace(request.TriggerId))
            throw new RpcException(new Status(StatusCode.InvalidArgument, "TriggerId is required."));

        try
        {
            var bundleId = await _service.AutoCaptureEvidenceAsync(request.TriggerId, context.CancellationToken);
            return new AutoCaptureEvidenceResponse
            {
                Success = !string.IsNullOrWhiteSpace(bundleId),
                EvidenceBundleId = Str(bundleId)
            };
        }
        catch (RpcException) { throw; }
        catch (Exception ex)
        {
            _logger.LogError(ex, "AutoCaptureEvidence failed");
            throw new RpcException(new Status(StatusCode.Internal, $"AutoCaptureEvidence failed: {ex.Message}"));
        }
    }

    internal static SentinelForensicTrigger ToProto(Forensics.SentinelForensicTrigger t) => new()
    {
        TriggerId = Str(t.TriggerId),
        EpochId = Str(t.EpochId),
        TransactionId = Str(t.TransactionId),
        VaultId = Str(t.VaultId),
        TriggerType = t.TriggerType.ToString(),
        Description = Str(t.Description),
        Severity = t.Severity.ToString(),
        AnomalyType = Str(t.AnomalyType),
        AnomalyDescription = Str(t.AnomalyDescription),
        AnomalyValue = ToProtoNullable(t.AnomalyValue),
        AutoCaptureEnabled = t.AutoCaptureEnabled,
        TriggeredAtUtc = GenesisProtoConvert.ToProto(t.TriggeredAtUtc),
        Status = t.Status.ToString(),
        EvidenceBundleId = Str(t.EvidenceBundleId),
        LickSignature = Str(t.LickSignature)
    };
}
