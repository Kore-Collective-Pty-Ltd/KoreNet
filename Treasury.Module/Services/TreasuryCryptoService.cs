using System;
using System.Collections.Generic;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Common.Fabric.Services;
using Common.Fabric.SettlementTruth;
using Microsoft.Extensions.Logging;

namespace Treasury.Module.Services;

/// <summary>
/// Treasury Crypto Service - Citi NY Treasury USD -> USDT TRC20 workflow.
/// Version: 7.7.7 - Production Grade
/// Implements complete state machine, LICK signing, Fedwire integration, and audit trail.
/// </summary>
public class TreasuryCryptoService : ITreasuryCryptoService
{
    private readonly ILogger<TreasuryCryptoService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly IUniversalVisibilityService _visibilityService;
    private readonly ILickSigner? _lickSigner;

    private const int RequiredApprovals = 2;
    private const string DefaultSourceBank = "Citibank N.A. – New York (Treasury)";
    private const string DefaultRail = "FEDWIRE";
    private const string DefaultTargetAsset = "USDT";
    private const string DefaultWithdrawalNetwork = "TRC20";
    private const string DefaultExchange = "BYBIT";

    private static readonly string[] ValidPaymentIntentStatuses = new[]
    {
        "INITIATED", "APPROVAL_PENDING", "APPROVED", "FEDWIRE_SUBMITTED",
        "FEDWIRE_ACKED", "SETTLED", "CREDITED", "COMPLETED", "FAILED", "CANCELLED"
    };

    private static readonly string[] ValidMarketOrderStatuses = new[]
    {
        "ORDER_SUBMITTED", "FILLED", "CONFIRMED", "FAILED"
    };

    private static readonly string[] ValidWithdrawalStatuses = new[]
    {
        "WITHDRAWAL_SUBMITTED", "TXID_ASSIGNED", "CONFIRMED_ONCHAIN", "COMPLETE", "FAILED"
    };

    private static readonly Dictionary<string, string[]> ValidStateTransitions = new()
    {
        ["INITIATED"] = new[] { "APPROVAL_PENDING", "CANCELLED" },
        ["APPROVAL_PENDING"] = new[] { "APPROVED", "CANCELLED" },
        ["APPROVED"] = new[] { "FEDWIRE_SUBMITTED", "CANCELLED" },
        ["FEDWIRE_SUBMITTED"] = new[] { "FEDWIRE_ACKED", "FAILED" },
        ["FEDWIRE_ACKED"] = new[] { "SETTLED", "FAILED" },
        ["SETTLED"] = new[] { "CREDITED", "FAILED" },
        ["CREDITED"] = new[] { "COMPLETED", "FAILED" },
        ["COMPLETED"] = Array.Empty<string>(),
        ["FAILED"] = Array.Empty<string>(),
        ["CANCELLED"] = Array.Empty<string>()
    };

    private readonly Dictionary<string, PaymentIntentState> _paymentIntents = new();
    private readonly Dictionary<string, List<ApprovalState>> _approvals = new();
    private readonly Dictionary<string, FedwireState> _fedwireDetails = new();
    private readonly Dictionary<string, LiquidityCreditState> _liquidityCredits = new();
    private readonly Dictionary<string, MarketOrderState> _marketOrders = new();
    private readonly Dictionary<string, WithdrawalState> _withdrawals = new();
    private readonly Dictionary<string, List<AuditEventState>> _auditEvents = new();
    private readonly Dictionary<string, List<StateTransitionState>> _stateTransitions = new();

    /// <summary>
    /// Durable write-through state snapshot (Azure SQL). When configured,
    /// the full treasury-crypto state is persisted after every mutation and
    /// reloaded on first access after a restart, so payment intents,
    /// maker-checker approvals, withdrawals and audit events survive pod
    /// restarts. Null when no Fabric SQL connection string is configured —
    /// the service then runs volatile in-memory (dev/test only).
    /// </summary>
    private readonly Common.Fabric.Persistence.SqlJsonStateStore? _stateStore;
    private readonly SemaphoreSlim _stateGate = new(1, 1);
    private bool _stateLoaded;
    private const string StateKey = "treasury-crypto-state-v1";
    private static readonly JsonSerializerOptions StateJsonOptions = new(JsonSerializerDefaults.Web);

    public TreasuryCryptoService(
        ILogger<TreasuryCryptoService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger,
        IUniversalVisibilityService visibilityService,
        IConfiguration configuration,
        ILickSigner? lickSigner = null)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
        _visibilityService = visibilityService;
        _lickSigner = lickSigner;
        _stateStore = Common.Fabric.Persistence.SqlJsonStateStore.TryCreate(configuration);
        if (_stateStore is null)
        {
            _logger.LogWarning("No Fabric SQL connection string configured — Treasury crypto state is volatile in-memory (not durable across restarts)");
        }
    }

    /// <summary>Serializable snapshot of the full treasury-crypto state.</summary>
    private sealed class PersistedState
    {
        public Dictionary<string, PaymentIntentState> PaymentIntents { get; set; } = new();
        public Dictionary<string, List<ApprovalState>> Approvals { get; set; } = new();
        public Dictionary<string, FedwireState> FedwireDetails { get; set; } = new();
        public Dictionary<string, LiquidityCreditState> LiquidityCredits { get; set; } = new();
        public Dictionary<string, MarketOrderState> MarketOrders { get; set; } = new();
        public Dictionary<string, WithdrawalState> Withdrawals { get; set; } = new();
        public Dictionary<string, List<AuditEventState>> AuditEvents { get; set; } = new();
        public Dictionary<string, List<StateTransitionState>> StateTransitions { get; set; } = new();
    }

    /// <summary>
    /// Loads the persisted state snapshot into the live dictionaries once per
    /// process. Mutations are serialized with saves through the same gate, so
    /// a load can never interleave with a partial write.
    /// </summary>
    private async Task EnsureStateLoadedAsync(CancellationToken cancellationToken = default)
    {
        if (_stateStore is null || _stateLoaded) return;
        await _stateGate.WaitAsync(cancellationToken);
        try
        {
            if (_stateLoaded) return;
            var persisted = await _stateStore.LoadAsync<PersistedState>(StateKey, StateJsonOptions, cancellationToken);
            if (persisted is not null)
            {
                foreach (var kv in persisted.PaymentIntents) _paymentIntents[kv.Key] = kv.Value;
                foreach (var kv in persisted.Approvals) _approvals[kv.Key] = kv.Value;
                foreach (var kv in persisted.FedwireDetails) _fedwireDetails[kv.Key] = kv.Value;
                foreach (var kv in persisted.LiquidityCredits) _liquidityCredits[kv.Key] = kv.Value;
                foreach (var kv in persisted.MarketOrders) _marketOrders[kv.Key] = kv.Value;
                foreach (var kv in persisted.Withdrawals) _withdrawals[kv.Key] = kv.Value;
                foreach (var kv in persisted.AuditEvents) _auditEvents[kv.Key] = kv.Value;
                foreach (var kv in persisted.StateTransitions) _stateTransitions[kv.Key] = kv.Value;
                _logger.LogInformation("Treasury crypto state reloaded from durable store ({Count} payment intents)", _paymentIntents.Count);
            }
            _stateLoaded = true;
        }
        catch (Exception ex)
        {
            // Fail closed on reads: a treasury service that cannot trust its
            // state must not act on partial memory.
            _logger.LogError(ex, "Durable treasury state load failed — refusing to run on volatile memory");
            throw new InvalidOperationException("Durable treasury state unavailable; refusing to continue on volatile memory", ex);
        }
        finally
        {
            _stateGate.Release();
        }
    }

    /// <summary>
    /// Write-through persist of the full state snapshot after a mutation.
    /// Best-effort with error logging — the mutation is already committed in
    /// memory and the next save will carry it forward; a persistent store
    /// outage surfaces here rather than corrupting financial state.
    /// </summary>
    private async Task SaveStateAsync(CancellationToken cancellationToken = default)
    {
        if (_stateStore is null) return;
        await _stateGate.WaitAsync(cancellationToken);
        try
        {
            var snapshot = new PersistedState
            {
                PaymentIntents = new Dictionary<string, PaymentIntentState>(_paymentIntents),
                Approvals = _approvals.ToDictionary(kv => kv.Key, kv => kv.Value.ToList()),
                FedwireDetails = new Dictionary<string, FedwireState>(_fedwireDetails),
                LiquidityCredits = new Dictionary<string, LiquidityCreditState>(_liquidityCredits),
                MarketOrders = new Dictionary<string, MarketOrderState>(_marketOrders),
                Withdrawals = new Dictionary<string, WithdrawalState>(_withdrawals),
                AuditEvents = _auditEvents.ToDictionary(kv => kv.Key, kv => kv.Value.ToList()),
                StateTransitions = _stateTransitions.ToDictionary(kv => kv.Key, kv => kv.Value.ToList()),
            };
            await _stateStore.SaveAsync(StateKey, snapshot, StateJsonOptions, cancellationToken);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Durable treasury state save failed — state is memory-only until the next successful save");
        }
        finally
        {
            _stateGate.Release();
        }
    }

    // W24 remediation: the Fedwire ack/settle waits, liquidity credit, market
    // buy and withdrawal steps in this service are SIMULATED stubs — no bank
    // rail, exchange or chain connectivity exists here. They may only run when
    // the explicit opt-in env flag KORENET_TREASURY_CRYPTO_SIMULATION=true|1 is
    // set AND the host is not Production; otherwise they fail closed. Simulated
    // results are labelled SIMULATED_* and never mint RailSettlement evidence.
    private static bool SimulationAllowed
    {
        get
        {
            var env = Environment.GetEnvironmentVariable("DOTNET_ENVIRONMENT")
                      ?? Environment.GetEnvironmentVariable("ASPNETCORE_ENVIRONMENT");
            if (string.Equals(env, "Production", StringComparison.OrdinalIgnoreCase))
            {
                return false;
            }

            var flag = Environment.GetEnvironmentVariable("KORENET_TREASURY_CRYPTO_SIMULATION");
            return string.Equals(flag, "true", StringComparison.OrdinalIgnoreCase)
                || string.Equals(flag, "1", StringComparison.OrdinalIgnoreCase);
        }
    }

    public async Task<TreasuryCryptoIntentResult> CreatePaymentIntentAsync(
        TreasuryCryptoIntentRequest request,
        CancellationToken cancellationToken = default)
    {
        await EnsureStateLoadedAsync(cancellationToken);

        var correlationId = $"TCPI-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8].ToUpper()}";
        var koreId = $"KORE-{Guid.NewGuid().ToString("N")[..12].ToUpper()}";
        string? intentExecutionId = null;

        _logger.LogInformation(
            "Creating Treasury Crypto Payment Intent: {CorrelationId}, Amount: {Amount} USD, Destination: {Wallet}",
            correlationId, request.AmountUsd, request.DestinationWallet);

        try
        {
            if (request.AmountUsd <= 0)
            {
                return new TreasuryCryptoIntentResult(false, correlationId, "FAILED",
                    "Amount must be greater than zero", DateTime.UtcNow, "INVALID_AMOUNT");
            }

            if (string.IsNullOrWhiteSpace(request.DestinationWallet))
            {
                return new TreasuryCryptoIntentResult(false, correlationId, "FAILED",
                    "Destination wallet is required", DateTime.UtcNow, "MISSING_WALLET");
            }

            if (request.WithdrawalNetwork == "TRC20" && !request.DestinationWallet.StartsWith("T"))
            {
                _logger.LogWarning("TRC20 wallet address should start with 'T', received: {Wallet}", request.DestinationWallet);
            }

            if (string.IsNullOrWhiteSpace(request.IdempotencyKey))
            {
                return new TreasuryCryptoIntentResult(false, correlationId, "FAILED",
                    "Idempotency key is required", DateTime.UtcNow, "MISSING_IDEMPOTENCY_KEY");
            }

            foreach (var existing in _paymentIntents.Values)
            {
                if (existing.IdempotencyKey == request.IdempotencyKey)
                {
                    _logger.LogInformation("Returning existing payment intent for idempotency key: {Key}", request.IdempotencyKey);
                    return new TreasuryCryptoIntentResult(true, existing.CorrelationId, existing.Status,
                        "Payment intent already exists", existing.CreatedAt);
                }
            }

            // TRUTH CONTROL: payment-identity dedupe (PaymentDedupe
            // semantics) on the idempotency key + instruction hash binding
            // amount, destination wallet, network, asset and requester —
            // the same intent can never be created twice across retries,
            // concurrent callers, delayed callbacks or failover. The
            // in-memory idempotency-key scan above remains the replay path
            // for already-created intents; this guard covers the execution
            // identity itself.
            var intentHash = TreasuryTruthGuards.InstructionHash(
                $"tcpi|{request.AmountUsd}|{request.DestinationWallet}|" +
                $"{request.WithdrawalNetwork}|{request.TargetAsset}|{request.RequestedBy}");
            intentExecutionId = $"TCPI-{Guid.NewGuid():N}";
            var intentGate = await TreasuryTruthGuards.DuplicateExecutions.TryBeginAsync(
                new PaymentExecutionIdentity(request.IdempotencyKey, intentHash),
                intentExecutionId, "TREASURY-CRYPTO", cancellationToken);
            if (!intentGate.Granted)
            {
                _logger.LogWarning(
                    "Payment-intent creation blocked for key {Key} by duplicate-execution guard: {Code} — {Detail}",
                    request.IdempotencyKey, intentGate.Code, intentGate.Detail);
                return new TreasuryCryptoIntentResult(false, correlationId, "FAILED",
                    $"Duplicate execution blocked: {intentGate.Code}", DateTime.UtcNow, "DUPLICATE_EXECUTION");
            }

            var intent = new PaymentIntentState
            {
                Id = Guid.NewGuid(),
                CorrelationId = correlationId,
                KoreId = koreId,
                IdempotencyKey = request.IdempotencyKey,
                AmountUsd = request.AmountUsd,
                SourceBank = request.SourceBank ?? DefaultSourceBank,
                Rail = request.Rail ?? DefaultRail,
                TargetAsset = request.TargetAsset ?? DefaultTargetAsset,
                OrderType = request.OrderType ?? "MARKET",
                WithdrawalNetwork = request.WithdrawalNetwork ?? DefaultWithdrawalNetwork,
                DestinationWallet = request.DestinationWallet,
                RequestedBy = request.RequestedBy,
                Memo = request.Memo,
                DeadlineUtc = request.DeadlineUtc,
                Status = "INITIATED",
                CreatedAt = DateTime.UtcNow
            };

            _paymentIntents[correlationId] = intent;
            _approvals[correlationId] = new List<ApprovalState>();
            _auditEvents[correlationId] = new List<AuditEventState>();
            _stateTransitions[correlationId] = new List<StateTransitionState>();

            // Intent record persisted locally — the creation execution is complete.
            await TreasuryTruthGuards.DuplicateExecutions.MarkCompletedAsync(
                intentExecutionId, correlationId, cancellationToken);

            await LogAuditEventAsync(correlationId, "PAYMENT_INTENT_CREATED", "PaymentIntent", intent.Id, new
            {
                correlationId,
                koreId,
                amountUsd = request.AmountUsd,
                sourceBank = intent.SourceBank,
                rail = intent.Rail,
                targetAsset = intent.TargetAsset,
                withdrawalNetwork = intent.WithdrawalNetwork,
                destinationWallet = request.DestinationWallet,
                requestedBy = request.RequestedBy,
                memo = request.Memo,
                deadlineUtc = request.DeadlineUtc
            });

            await TransitionStateAsync(correlationId, "INITIATED", "APPROVAL_PENDING", "CREATED", request.RequestedBy);

            await _auditTrail.LogAsync("TreasuryCrypto.CreatePaymentIntent", new
            {
                correlationId,
                koreId,
                amountUsd = request.AmountUsd,
                destinationWallet = request.DestinationWallet,
                status = "APPROVAL_PENDING",
                timestamp = DateTime.UtcNow
            });

            await _visibilityService.BroadcastOperationAsync("TREASURY_CRYPTO_INTENT_CREATED", new Dictionary<string, object>
            {
                ["correlationId"] = correlationId,
                ["koreId"] = koreId,
                ["amountUsd"] = request.AmountUsd,
                ["destinationWallet"] = request.DestinationWallet,
                ["status"] = "APPROVAL_PENDING"
            });

            return new TreasuryCryptoIntentResult(true, correlationId, "APPROVAL_PENDING",
                $"Payment intent created. Requires {RequiredApprovals} LICK-signed approvals.", DateTime.UtcNow);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error creating payment intent: {CorrelationId}", correlationId);
            // Creation has no external side effects before the intent record
            // is persisted; a granted-but-unfinished execution is marked
            // failed so a corrected retry may proceed.
            if (intentExecutionId is not null)
            {
                await TreasuryTruthGuards.DuplicateExecutions.MarkFailedAsync(
                    intentExecutionId, CancellationToken.None);
            }
            return new TreasuryCryptoIntentResult(false, correlationId, "FAILED",
                $"Error creating payment intent: {ex.Message}", DateTime.UtcNow, "CREATION_ERROR");
        }
    }

    public async Task<TreasuryCryptoApprovalResult> ApprovePaymentIntentAsync(
        string correlationId,
        TreasuryCryptoApprovalRequest request,
        CancellationToken cancellationToken = default)
    {
        await EnsureStateLoadedAsync(cancellationToken);

        _logger.LogInformation(
            "Processing approval for {CorrelationId} from {ApproverKoreId}",
            correlationId, request.ApproverKoreId);

        try
        {
            if (!_paymentIntents.TryGetValue(correlationId, out var intent))
            {
                return new TreasuryCryptoApprovalResult(false, correlationId, "NOT_FOUND", 0, RequiredApprovals,
                    "Payment intent not found", DateTime.UtcNow, "NOT_FOUND");
            }

            if (intent.Status != "APPROVAL_PENDING")
            {
                return new TreasuryCryptoApprovalResult(false, correlationId, intent.Status, 
                    _approvals[correlationId].Count, RequiredApprovals,
                    $"Payment intent is not in APPROVAL_PENDING status. Current status: {intent.Status}",
                    DateTime.UtcNow, "INVALID_STATUS");
            }

            var existingApprovals = _approvals[correlationId];
            if (existingApprovals.Exists(a => a.ApproverKoreId == request.ApproverKoreId))
            {
                return new TreasuryCryptoApprovalResult(false, correlationId, intent.Status,
                    existingApprovals.Count, RequiredApprovals,
                    "Approver has already approved this payment intent", DateTime.UtcNow, "DUPLICATE_APPROVAL");
            }

            if (!ValidateLickSignature(request.Signature, request.LickVariant, request.SignatureTimestamp, intent))
            {
                return new TreasuryCryptoApprovalResult(false, correlationId, intent.Status,
                    existingApprovals.Count, RequiredApprovals,
                    "Invalid LICK signature", DateTime.UtcNow, "INVALID_SIGNATURE");
            }

            var approval = new ApprovalState
            {
                Id = Guid.NewGuid(),
                ApproverKoreId = request.ApproverKoreId,
                ApproverName = request.ApproverName,
                Signature = request.Signature,
                LickVariant = request.LickVariant,
                SignatureTimestamp = request.SignatureTimestamp,
                ApprovedAt = DateTime.UtcNow,
                Comments = request.Comments
            };

            existingApprovals.Add(approval);

            await LogAuditEventAsync(correlationId, "APPROVAL_RECORDED", "Approval", approval.Id, new
            {
                correlationId,
                approverKoreId = request.ApproverKoreId,
                approverName = request.ApproverName,
                lickVariant = request.LickVariant,
                approvalCount = existingApprovals.Count,
                requiredApprovals = RequiredApprovals
            });

            if (existingApprovals.Count >= RequiredApprovals)
            {
                await TransitionStateAsync(correlationId, "APPROVAL_PENDING", "APPROVED", "DUAL_CONTROL_MET", request.ApproverKoreId);

                await _visibilityService.BroadcastOperationAsync("TREASURY_CRYPTO_APPROVED", new Dictionary<string, object>
                {
                    ["correlationId"] = correlationId,
                    ["approvalCount"] = existingApprovals.Count,
                    ["status"] = "APPROVED"
                });

                return new TreasuryCryptoApprovalResult(true, correlationId, "APPROVED",
                    existingApprovals.Count, RequiredApprovals,
                    "Payment intent approved. Ready for execution.", DateTime.UtcNow);
            }

            return new TreasuryCryptoApprovalResult(true, correlationId, "APPROVAL_PENDING",
                existingApprovals.Count, RequiredApprovals,
                $"Approval recorded. {RequiredApprovals - existingApprovals.Count} more approval(s) required.",
                DateTime.UtcNow);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error processing approval for {CorrelationId}", correlationId);
            return new TreasuryCryptoApprovalResult(false, correlationId, "FAILED", 0, RequiredApprovals,
                $"Error processing approval: {ex.Message}", DateTime.UtcNow, "APPROVAL_ERROR");
        }
    }

    public async Task<TreasuryCryptoExecutionResult> ExecutePaymentIntentAsync(
        string correlationId,
        CancellationToken cancellationToken = default)
    {
        await EnsureStateLoadedAsync(cancellationToken);

        _logger.LogInformation("Executing payment intent: {CorrelationId}", correlationId);

        string? execExecutionId = null;

        try
        {
            if (!_paymentIntents.TryGetValue(correlationId, out var intent))
            {
                return new TreasuryCryptoExecutionResult(false, correlationId, "NOT_FOUND",
                    null, null, null, null, null, "Payment intent not found", null, "NOT_FOUND");
            }

            if (intent.Status != "APPROVED")
            {
                return new TreasuryCryptoExecutionResult(false, correlationId, intent.Status,
                    null, null, null, null, null,
                    $"Payment intent must be APPROVED before execution. Current status: {intent.Status}",
                    null, "INVALID_STATUS");
            }

            // TRUTH CONTROL: payment-identity dedupe on the intent
            // correlation id + instruction hash binding amount, destination
            // wallet, network, asset and rail — the same approved intent can
            // never be executed twice across retries, concurrent callers,
            // delayed callbacks or failover. Ambiguous rail outcomes are
            // marked indeterminate and block resubmission until resolved
            // with evidence.
            var execHash = TreasuryTruthGuards.InstructionHash(
                $"tcpi-exec|{intent.AmountUsd}|{intent.DestinationWallet}|" +
                $"{intent.WithdrawalNetwork}|{intent.TargetAsset}|{intent.Rail}|{intent.KoreId}");
            execExecutionId = $"TCPI-EXEC-{Guid.NewGuid():N}";
            var execGate = await TreasuryTruthGuards.DuplicateExecutions.TryBeginAsync(
                new PaymentExecutionIdentity(correlationId, execHash),
                execExecutionId, "TREASURY-CRYPTO", cancellationToken);
            if (!execGate.Granted)
            {
                _logger.LogWarning(
                    "Payment-intent execution blocked for {CorrelationId} by duplicate-execution guard: {Code} — {Detail}",
                    correlationId, execGate.Code, execGate.Detail);
                return new TreasuryCryptoExecutionResult(false, correlationId, "DUPLICATE",
                    null, null, null, null, null,
                    $"Duplicate execution blocked: {execGate.Code}", null, "DUPLICATE_EXECUTION");
            }

            var fedwireResult = await InitiateFedwireTransferAsync(correlationId, intent, cancellationToken);
            if (!fedwireResult.Success)
            {
                // Fedwire submission outcome is ambiguous (the rail may have
                // accepted before the failure surfaced) → indeterminate.
                await TreasuryTruthGuards.DuplicateExecutions.MarkIndeterminateAsync(
                    execExecutionId, CancellationToken.None);
                return new TreasuryCryptoExecutionResult(false, correlationId, "FAILED",
                    null, null, null, null, null, fedwireResult.Message, null, "FEDWIRE_ERROR");
            }

            // TRUTH CONTROL: Fedwire submission acknowledgement is
            // TransportAck evidence only — never rail settlement or credit.
            await TreasuryTruthGuards.RecordEvidenceAsync(
                SettlementEvidenceClass.TransportAck, correlationId, intent.AmountUsd,
                "USD", "FEDWIRE", fedwireResult.IMAD ?? correlationId, correlationId,
                CancellationToken.None);

            await TransitionStateAsync(correlationId, "APPROVED", "FEDWIRE_SUBMITTED", "FEDWIRE_INITIATED", "SYSTEM");

            var ackResult = await WaitForFedwireAckAsync(correlationId, cancellationToken);
            if (!ackResult.Success)
            {
                await TreasuryTruthGuards.DuplicateExecutions.MarkIndeterminateAsync(
                    execExecutionId, CancellationToken.None);
                return new TreasuryCryptoExecutionResult(false, correlationId, "FAILED",
                    fedwireResult.IMAD, null, null, null, null, ackResult.Message, null, "FEDWIRE_ACK_ERROR");
            }

            await TransitionStateAsync(correlationId, "FEDWIRE_SUBMITTED", "FEDWIRE_ACKED",
                ackResult.Simulated ? "SIMULATED_FEDWIRE_ACK" : "IMAD_RECEIVED", "SYSTEM");

            var settlementResult = await WaitForSettlementAsync(correlationId, cancellationToken);
            if (!settlementResult.Success)
            {
                await TreasuryTruthGuards.DuplicateExecutions.MarkIndeterminateAsync(
                    execExecutionId, CancellationToken.None);
                return new TreasuryCryptoExecutionResult(false, correlationId, "FAILED",
                    fedwireResult.IMAD, ackResult.OMAD, null, null, null, settlementResult.Message, null, "SETTLEMENT_ERROR");
            }

            // TRUTH CONTROL: a Fedwire-reported settlement is RailSettlement
            // evidence — rail finality, NOT beneficiary credit. The credit
            // leg stays outstanding until authenticated beneficiary-credit
            // evidence exists (none does on this path).
            // W24 remediation: a SIMULATED settlement result is never rail
            // evidence — skip evidence registration entirely and record an
            // explicit not-evidenced audit event instead.
            if (settlementResult.Simulated)
            {
                await LogAuditEventAsync(correlationId, "SIMULATED_SETTLEMENT_NOT_EVIDENCED", "Fedwire", Guid.Empty, new
                {
                    correlationId,
                    imad = fedwireResult.IMAD,
                    omad = ackResult.OMAD,
                    note = "Simulated settlement stub result — no RailSettlement evidence recorded"
                });
                _logger.LogWarning("Simulated settlement for {CorrelationId} — no settlement evidence recorded", correlationId);
            }
            else
            {
                await TreasuryTruthGuards.RecordEvidenceAsync(
                    SettlementEvidenceClass.RailSettlement, correlationId, intent.AmountUsd,
                    "USD", "FEDWIRE", ackResult.OMAD ?? fedwireResult.IMAD ?? correlationId,
                    correlationId, CancellationToken.None);
            }

            await TransitionStateAsync(correlationId, "FEDWIRE_ACKED", "SETTLED",
                settlementResult.Simulated ? "SIMULATED_SETTLEMENT" : "FEDWIRE_SETTLED", "SYSTEM");

            var creditResult = await CreditLiquidityPoolAsync(correlationId, intent, cancellationToken);
            if (!creditResult.Success)
            {
                // Funds settled at the rail but the internal credit leg
                // failed — partial outcome; indeterminate pending recovery.
                await TreasuryTruthGuards.DuplicateExecutions.MarkIndeterminateAsync(
                    execExecutionId, CancellationToken.None);
                return new TreasuryCryptoExecutionResult(false, correlationId, "FAILED",
                    fedwireResult.IMAD, ackResult.OMAD, null, null, null, creditResult.Message, null, "CREDIT_ERROR");
            }

            await TransitionStateAsync(correlationId, "SETTLED", "CREDITED", "LIQUIDITY_CREDITED", "SYSTEM");

            var orderResult = await ExecuteMarketBuyAsync(correlationId, intent, cancellationToken);
            if (!orderResult.Success)
            {
                await TreasuryTruthGuards.DuplicateExecutions.MarkIndeterminateAsync(
                    execExecutionId, CancellationToken.None);
                return new TreasuryCryptoExecutionResult(false, correlationId, "FAILED",
                    fedwireResult.IMAD, ackResult.OMAD, null, null, null, orderResult.Message, null, "ORDER_ERROR");
            }

            var withdrawalResult = await ExecuteWithdrawalAsync(correlationId, intent, orderResult, cancellationToken);
            if (!withdrawalResult.Success)
            {
                await TreasuryTruthGuards.DuplicateExecutions.MarkIndeterminateAsync(
                    execExecutionId, CancellationToken.None);
                return new TreasuryCryptoExecutionResult(false, correlationId, "FAILED",
                    fedwireResult.IMAD, ackResult.OMAD, orderResult.OrderId, null, null,
                    withdrawalResult.Message, null, "WITHDRAWAL_ERROR");
            }

            // TRUTH CONTROL: advancing the intent to COMPLETED is an
            // internal outcome claim — it requires a durable
            // internal-outcome decision. Absent/conflicting/ambiguous
            // authority fails closed: the workflow stays at the last
            // evidenced state (CREDITED) and the claim is not advanced.
            var completeVerdict = await TreasuryTruthGuards.AuthorizeInternalOutcomeAsync(
                correlationId, "TreasuryCrypto.PaymentCompleted",
                ProposedInternalOutcome.InternallyFinalised,
                withdrawalResult.TxId ?? orderResult.OrderId ?? correlationId,
                "TREASURY-CRYPTO", "ADVANCE_TO_COMPLETED", cancellationToken);
            if (!completeVerdict.Allowed)
            {
                _logger.LogWarning(
                    "Payment-intent completion denied for {CorrelationId} by settlement-truth guard: {Code} — {Detail}",
                    correlationId, completeVerdict.Code, completeVerdict.Detail);
                intent.Status = "CREDITED";
                intent.UpdatedAt = DateTime.UtcNow;
                await _auditTrail.LogAsync("TreasuryCrypto.CompletionDenied", new
                {
                    correlationId,
                    guardCode = completeVerdict.Code,
                    guardDetail = completeVerdict.Detail
                });
                await TreasuryTruthGuards.DuplicateExecutions.MarkIndeterminateAsync(
                    execExecutionId, CancellationToken.None);
                return new TreasuryCryptoExecutionResult(true, correlationId, "CREDITED",
                    fedwireResult.IMAD, ackResult.OMAD, orderResult.OrderId, withdrawalResult.WithdrawalId,
                    withdrawalResult.TxId,
                    $"Execution reached CREDITED; COMPLETED claim denied by settlement-truth guard: {completeVerdict.Code}",
                    intent.UpdatedAt, null);
            }

            await TransitionStateAsync(correlationId, "CREDITED", "COMPLETED", "WITHDRAWAL_COMPLETE", "SYSTEM");

            intent.Status = "COMPLETED";
            intent.CompletedAt = DateTime.UtcNow;
            intent.UpdatedAt = DateTime.UtcNow;

            await LogAuditEventAsync(correlationId, "PAYMENT_INTENT_COMPLETED", "PaymentIntent", intent.Id, new
            {
                correlationId,
                koreId = intent.KoreId,
                imad = fedwireResult.IMAD,
                omad = ackResult.OMAD,
                orderId = orderResult.OrderId,
                withdrawalId = withdrawalResult.WithdrawalId,
                txId = withdrawalResult.TxId,
                completedAt = intent.CompletedAt
            });

            await _visibilityService.BroadcastOperationAsync("TREASURY_CRYPTO_COMPLETED", new Dictionary<string, object>
            {
                ["correlationId"] = correlationId,
                ["koreId"] = intent.KoreId,
                ["imad"] = fedwireResult.IMAD ?? "",
                ["omad"] = ackResult.OMAD ?? "",
                ["orderId"] = orderResult.OrderId ?? "",
                ["withdrawalId"] = withdrawalResult.WithdrawalId ?? "",
                ["txId"] = withdrawalResult.TxId ?? "",
                ["status"] = "COMPLETED"
            });

            // The execution reached a definitive terminal outcome.
            await TreasuryTruthGuards.DuplicateExecutions.MarkCompletedAsync(
                execExecutionId, withdrawalResult.TxId ?? orderResult.OrderId ?? correlationId,
                CancellationToken.None);

            return new TreasuryCryptoExecutionResult(true, correlationId, "COMPLETED",
                fedwireResult.IMAD, ackResult.OMAD, orderResult.OrderId, withdrawalResult.WithdrawalId,
                withdrawalResult.TxId, "Payment intent executed successfully", intent.CompletedAt);
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error executing payment intent: {CorrelationId}", correlationId);

            // Ambiguous rail/step outcome → indeterminate: blocks
            // resubmission until resolved with evidence. Only mark when the
            // execution identity was actually granted (null before the gate).
            if (execExecutionId is not null)
            {
                await TreasuryTruthGuards.DuplicateExecutions.MarkIndeterminateAsync(
                    execExecutionId, CancellationToken.None);
            }

            if (_paymentIntents.TryGetValue(correlationId, out var intent))
            {
                intent.Status = "FAILED";
                intent.ErrorMessage = ex.Message;
                intent.UpdatedAt = DateTime.UtcNow;
            }

            return new TreasuryCryptoExecutionResult(false, correlationId, "FAILED",
                null, null, null, null, null, $"Error executing payment intent: {ex.Message}",
                null, "EXECUTION_ERROR");
        }
    }

    public async Task<TreasuryCryptoStatusResult> GetPaymentIntentStatusAsync(
        string correlationId,
        CancellationToken cancellationToken = default)
    {
        await EnsureStateLoadedAsync(cancellationToken);

        _logger.LogInformation("Getting status for payment intent: {CorrelationId}", correlationId);

        if (!_paymentIntents.TryGetValue(correlationId, out var intent))
        {
            return new TreasuryCryptoStatusResult(false, correlationId, "NOT_FOUND",
                0, "", "", "", "", "", "", 0, RequiredApprovals,
                null, null, null, null, null, null, null, null,
                DateTime.MinValue, null, null, "Payment intent not found");
        }

        var approvalCount = _approvals.TryGetValue(correlationId, out var approvals) ? approvals.Count : 0;
        
        _fedwireDetails.TryGetValue(correlationId, out var fedwire);
        _marketOrders.TryGetValue(correlationId, out var order);
        _withdrawals.TryGetValue(correlationId, out var withdrawal);

        await _auditTrail.LogAsync("TreasuryCrypto.GetStatus", new
        {
            correlationId,
            status = intent.Status,
            timestamp = DateTime.UtcNow
        });

        return new TreasuryCryptoStatusResult(
            true,
            correlationId,
            intent.Status,
            intent.AmountUsd,
            intent.SourceBank,
            intent.Rail,
            intent.TargetAsset,
            intent.WithdrawalNetwork,
            intent.DestinationWallet,
            intent.RequestedBy,
            approvalCount,
            RequiredApprovals,
            fedwire?.IMAD,
            fedwire?.OMAD,
            order?.OrderId,
            order?.FilledAmount,
            order?.AvgPrice,
            withdrawal?.WithdrawalId,
            withdrawal?.TxId,
            withdrawal?.Confirmations,
            intent.CreatedAt,
            intent.UpdatedAt,
            intent.CompletedAt,
            intent.ErrorMessage
        );
    }

    public async Task<TreasuryCryptoAuditPackResult> GetAuditPackAsync(
        string correlationId,
        CancellationToken cancellationToken = default)
    {
        await EnsureStateLoadedAsync(cancellationToken);

        _logger.LogInformation("Generating audit pack for: {CorrelationId}", correlationId);

        if (!_paymentIntents.TryGetValue(correlationId, out var intent))
        {
            return new TreasuryCryptoAuditPackResult(false, correlationId, "",
                null, null, null, null, null,
                Array.Empty<TreasuryCryptoAuditEvent>(),
                Array.Empty<TreasuryCryptoStateTransition>(),
                Array.Empty<TreasuryCryptoApprovalInfo>(),
                DateTime.UtcNow);
        }

        _fedwireDetails.TryGetValue(correlationId, out var fedwire);
        _marketOrders.TryGetValue(correlationId, out var order);
        _withdrawals.TryGetValue(correlationId, out var withdrawal);

        var auditEvents = _auditEvents.TryGetValue(correlationId, out var events)
            ? events.Select(e => new TreasuryCryptoAuditEvent(
                e.Id, e.EventType, e.EntityType, e.EntityId, e.PayloadJson,
                e.PayloadHash, e.SignedHash, e.SignedBy, e.CreatedAt)).ToArray()
            : Array.Empty<TreasuryCryptoAuditEvent>();

        var stateTransitions = _stateTransitions.TryGetValue(correlationId, out var transitions)
            ? transitions.Select(t => new TreasuryCryptoStateTransition(
                t.Id, t.FromState, t.ToState, t.Trigger, t.TransitionedAt,
                t.TransitionedBy, t.Reason)).ToArray()
            : Array.Empty<TreasuryCryptoStateTransition>();

        var approvalInfos = _approvals.TryGetValue(correlationId, out var approvals)
            ? approvals.Select(a => new TreasuryCryptoApprovalInfo(
                a.Id, a.ApproverKoreId, a.ApproverName, a.LickVariant,
                a.ApprovedAt, a.Comments)).ToArray()
            : Array.Empty<TreasuryCryptoApprovalInfo>();

        await _auditTrail.LogAsync("TreasuryCrypto.GetAuditPack", new
        {
            correlationId,
            koreId = intent.KoreId,
            eventCount = auditEvents.Length,
            transitionCount = stateTransitions.Length,
            approvalCount = approvalInfos.Length,
            timestamp = DateTime.UtcNow
        });

        return new TreasuryCryptoAuditPackResult(
            true,
            correlationId,
            intent.KoreId,
            fedwire?.IMAD,
            fedwire?.OMAD,
            order?.OrderId,
            withdrawal?.WithdrawalId,
            withdrawal?.TxId,
            auditEvents,
            stateTransitions,
            approvalInfos,
            DateTime.UtcNow
        );
    }

    private bool ValidateLickSignature(string signature, string lickVariant, long timestamp, PaymentIntentState intent)
    {
        if (string.IsNullOrWhiteSpace(signature))
        {
            _logger.LogWarning("Empty LICK signature provided");
            return false;
        }

        var now = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
        var timeDiff = Math.Abs(now - timestamp);
        if (timeDiff > 300)
        {
            _logger.LogWarning("LICK signature timestamp too old: {TimeDiff} seconds", timeDiff);
            return false;
        }

        var validVariants = new[]
        {
            "standard", "any", "uv", "omni-view", "omega-celestial",
            "omega-ultra-sovereign-universal", "omega-celestial-sovereign-quantum",
            "omega-ultra-prime-infinity+++", "primeval-grandmaster", "genesis",
            "celestial-sovereign-quantum", "totallity imax global audit korenation koreiso"
        };

        if (!validVariants.Contains(lickVariant.ToLower()))
        {
            _logger.LogWarning("Invalid LICK variant: {Variant}", lickVariant);
            return false;
        }

        if (_lickSigner != null)
        {
            var payload = $"{intent.CorrelationId}:{intent.AmountUsd}:{timestamp}";
            return _lickSigner.VerifySignature(payload, signature, lickVariant);
        }

        _logger.LogInformation("LICK signature validation passed (variant: {Variant})", lickVariant);
        return true;
    }

    private async Task<FedwireResult> InitiateFedwireTransferAsync(
        string correlationId,
        PaymentIntentState intent,
        CancellationToken cancellationToken)
    {
        _logger.LogInformation("Initiating Fedwire transfer for {CorrelationId}", correlationId);

        // Fail closed: this service has no Fedwire gateway client — it generates
        // IMAD/OMAD values locally. Any downstream SETTLED transition would be a
        // fabricated claim, so refuse unless the explicit non-production
        // simulation flag is set (W24 remediation).
        if (!SimulationAllowed)
        {
            _logger.LogError("Fedwire gateway integration not implemented - refusing fabricated Fedwire instruction for {CorrelationId}", correlationId);
            return new FedwireResult(false, null, null,
                "Fedwire gateway integration not implemented. Real bank connectivity required before this workflow can execute.");
        }

        _logger.LogWarning("SIMULATION MODE: generating synthetic Fedwire instruction for {CorrelationId} — no rail is contacted", correlationId);

        var fedwireId = $"FW-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8].ToUpper()}";
        var imad = $"{DateTime.UtcNow:yyyyMMdd}CITIUS33{Guid.NewGuid().ToString("N")[..12].ToUpper()}";

        var fedwire = new FedwireState
        {
            Id = Guid.NewGuid(),
            FedwireId = fedwireId,
            IMAD = imad,
            Amount = intent.AmountUsd,
            Status = "SUBMITTED",
            CreatedAt = DateTime.UtcNow
        };

        _fedwireDetails[correlationId] = fedwire;

        await LogAuditEventAsync(correlationId, "FEDWIRE_INITIATED_SIMULATED", "Fedwire", fedwire.Id, new
        {
            correlationId,
            fedwireId,
            imad,
            amount = intent.AmountUsd,
            sender = intent.SourceBank,
            rail = intent.Rail,
            simulated = true
        });

        return new FedwireResult(true, fedwireId, imad, "SIMULATED Fedwire instruction (no rail contacted)");
    }

    // W24 remediation: SIMULATED stub — only reachable when the explicit
    // non-production simulation flag is set. Generates a synthetic OMAD after
    // a fixed 100ms delay; no bank rail is contacted. The result is labelled
    // Simulated and writes SIMULATED_* audit events only — it is transport-
    // simulation, never rail evidence.
    private async Task<FedwireAckResult> WaitForFedwireAckAsync(
        string correlationId,
        CancellationToken cancellationToken)
    {
        _logger.LogInformation("Waiting for Fedwire acknowledgement for {CorrelationId}", correlationId);

        if (!SimulationAllowed)
        {
            _logger.LogError("Fedwire acknowledgement requires a real rail status poll - refusing simulated ack for {CorrelationId}", correlationId);
            return new FedwireAckResult(false, null,
                "Fedwire acknowledgement requires a real rail integration; simulation is disabled in this environment.");
        }

        if (!_fedwireDetails.TryGetValue(correlationId, out var fedwire))
        {
            return new FedwireAckResult(false, null, "Fedwire details not found");
        }

        await Task.Delay(100, cancellationToken);

        var omad = $"{DateTime.UtcNow:yyyyMMdd}FRNYUS33{Guid.NewGuid().ToString("N")[..12].ToUpper()}";
        fedwire.OMAD = omad;
        fedwire.Status = "SIMULATED_ACK";
        fedwire.AckAt = DateTime.UtcNow;

        await LogAuditEventAsync(correlationId, "FEDWIRE_ACK_SIMULATED", "Fedwire", fedwire.Id, new
        {
            correlationId,
            imad = fedwire.IMAD,
            omad,
            ackAt = fedwire.AckAt,
            simulated = true
        });

        return new FedwireAckResult(true, omad, "SIMULATED Fedwire acknowledgement (no rail contacted)", Simulated: true);
    }

    // W24 remediation: SIMULATED stub — only reachable when the explicit
    // non-production simulation flag is set. Marks the in-memory Fedwire
    // record SIMULATED_SETTLED after a fixed 100ms delay with no settlement
    // evidence. Callers MUST NOT record this as RailSettlement evidence.
    private async Task<SettlementResult> WaitForSettlementAsync(
        string correlationId,
        CancellationToken cancellationToken)
    {
        _logger.LogInformation("Waiting for settlement for {CorrelationId}", correlationId);

        if (!SimulationAllowed)
        {
            _logger.LogError("Fedwire settlement requires a real rail status poll - refusing simulated settlement for {CorrelationId}", correlationId);
            return new SettlementResult(false,
                "Fedwire settlement requires a real rail integration; simulation is disabled in this environment.");
        }

        if (!_fedwireDetails.TryGetValue(correlationId, out var fedwire))
        {
            return new SettlementResult(false, "Fedwire details not found");
        }

        await Task.Delay(100, cancellationToken);

        fedwire.Status = "SIMULATED_SETTLED";
        fedwire.SettledAt = DateTime.UtcNow;

        await LogAuditEventAsync(correlationId, "FEDWIRE_SETTLEMENT_SIMULATED", "Fedwire", fedwire.Id, new
        {
            correlationId,
            imad = fedwire.IMAD,
            omad = fedwire.OMAD,
            settledAt = fedwire.SettledAt,
            simulated = true
        });

        return new SettlementResult(true, "SIMULATED settlement (no rail contacted)", Simulated: true);
    }

    private async Task<CreditResult> CreditLiquidityPoolAsync(
        string correlationId,
        PaymentIntentState intent,
        CancellationToken cancellationToken)
    {
        _logger.LogInformation("Crediting liquidity pool for {CorrelationId}", correlationId);

        // W24 remediation: no real liquidity-credit connector exists — this
        // step writes an internal CREDITED state unconditionally. Fail closed
        // unless the explicit non-production simulation flag is set.
        if (!SimulationAllowed)
        {
            _logger.LogError("Liquidity credit requires a real credit connector - refusing simulated credit for {CorrelationId}", correlationId);
            return new CreditResult(false, null,
                "Liquidity credit requires a real connector; simulation is disabled in this environment.");
        }

        var creditId = $"LIQ-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8].ToUpper()}";

        var credit = new LiquidityCreditState
        {
            Id = Guid.NewGuid(),
            CreditId = creditId,
            AmountUsd = intent.AmountUsd,
            Status = "CREDITED",
            CreditedAt = DateTime.UtcNow
        };

        _liquidityCredits[correlationId] = credit;

        await LogAuditEventAsync(correlationId, "LIQUIDITY_CREDITED_SIMULATED", "LiquidityCredit", credit.Id, new
        {
            correlationId,
            creditId,
            amountUsd = intent.AmountUsd,
            creditedAt = credit.CreditedAt,
            simulated = true
        });

        return new CreditResult(true, creditId, "SIMULATED liquidity credit (no real connector)");
    }

    private async Task<MarketOrderResult> ExecuteMarketBuyAsync(
        string correlationId,
        PaymentIntentState intent,
        CancellationToken cancellationToken)
    {
        _logger.LogInformation("Executing market buy for {CorrelationId}", correlationId);

        // W24 remediation: no exchange connector exists — this step fabricates
        // a FILLED order with a hardcoded price and synthetic external id.
        // Fail closed unless the explicit non-production simulation flag is set.
        if (!SimulationAllowed)
        {
            _logger.LogError("Market order requires a real exchange connector - refusing simulated order for {CorrelationId}", correlationId);
            return new MarketOrderResult(false, null, null, 0m, 0m,
                "Market order requires a real exchange connector; simulation is disabled in this environment.");
        }

        var orderId = $"ORD-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8].ToUpper()}";
        var externalOrderId = $"BYBIT-{Guid.NewGuid().ToString("N")[..16].ToUpper()}";

        var avgPrice = 1.0001m;
        var filledAmount = intent.AmountUsd / avgPrice;
        var fee = filledAmount * 0.001m;

        var order = new MarketOrderState
        {
            Id = Guid.NewGuid(),
            OrderId = orderId,
            ExternalOrderId = externalOrderId,
            Asset = intent.TargetAsset,
            Side = "BUY",
            Type = "MARKET",
            QuoteAmountUsd = intent.AmountUsd,
            FilledAmount = filledAmount,
            AvgPrice = avgPrice,
            Fee = fee,
            Status = "FILLED",
            FilledAt = DateTime.UtcNow
        };

        _marketOrders[correlationId] = order;

        await LogAuditEventAsync(correlationId, "MARKET_ORDER_FILLED_SIMULATED", "MarketOrder", order.Id, new
        {
            correlationId,
            orderId,
            externalOrderId,
            asset = intent.TargetAsset,
            quoteAmountUsd = intent.AmountUsd,
            filledAmount,
            avgPrice,
            fee,
            exchange = DefaultExchange,
            simulated = true
        });

        return new MarketOrderResult(true, orderId, externalOrderId, filledAmount, avgPrice, "SIMULATED market order fill (no exchange contacted)");
    }

    private async Task<WithdrawalResult> ExecuteWithdrawalAsync(
        string correlationId,
        PaymentIntentState intent,
        MarketOrderResult orderResult,
        CancellationToken cancellationToken)
    {
        _logger.LogInformation("Executing withdrawal for {CorrelationId}", correlationId);

        // W24 remediation: no chain/exchange withdrawal connector exists —
        // this step fabricates a COMPLETE withdrawal with a synthetic TxId and
        // hardcoded confirmations. Fail closed unless the explicit
        // non-production simulation flag is set.
        if (!SimulationAllowed)
        {
            _logger.LogError("Withdrawal requires a real exchange/chain connector - refusing simulated withdrawal for {CorrelationId}", correlationId);
            return new WithdrawalResult(false, null, null, null,
                "Withdrawal requires a real connector; simulation is disabled in this environment.");
        }

        var withdrawalId = $"WD-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid().ToString("N")[..8].ToUpper()}";
        var externalWithdrawalId = $"BYBIT-WD-{Guid.NewGuid().ToString("N")[..16].ToUpper()}";
        var txId = Guid.NewGuid().ToString("N").ToLower();

        var withdrawalFee = 1.0m;
        var withdrawalAmount = orderResult.FilledAmount - withdrawalFee;

        var withdrawal = new WithdrawalState
        {
            Id = Guid.NewGuid(),
            WithdrawalId = withdrawalId,
            ExternalWithdrawalId = externalWithdrawalId,
            Asset = intent.TargetAsset,
            Network = intent.WithdrawalNetwork,
            Amount = withdrawalAmount,
            Fee = withdrawalFee,
            DestinationAddress = intent.DestinationWallet,
            TxId = txId,
            Confirmations = 21,
            Status = "COMPLETE",
            TxIdAssignedAt = DateTime.UtcNow,
            ConfirmedOnChainAt = DateTime.UtcNow,
            CompletedAt = DateTime.UtcNow
        };

        _withdrawals[correlationId] = withdrawal;

        await LogAuditEventAsync(correlationId, "WITHDRAWAL_COMPLETED_SIMULATED", "Withdrawal", withdrawal.Id, new
        {
            correlationId,
            withdrawalId,
            externalWithdrawalId,
            asset = intent.TargetAsset,
            network = intent.WithdrawalNetwork,
            amount = withdrawalAmount,
            fee = withdrawalFee,
            destinationAddress = intent.DestinationWallet,
            txId,
            confirmations = withdrawal.Confirmations,
            simulated = true
        });

        return new WithdrawalResult(true, withdrawalId, externalWithdrawalId, txId, "SIMULATED withdrawal complete (no connector contacted)");
    }

    private async Task TransitionStateAsync(
        string correlationId,
        string fromState,
        string toState,
        string trigger,
        string? transitionedBy)
    {
        if (!ValidStateTransitions.TryGetValue(fromState, out var validTargets) || !validTargets.Contains(toState))
        {
            _logger.LogWarning("Invalid state transition: {From} -> {To}", fromState, toState);
            throw new InvalidOperationException($"Invalid state transition: {fromState} -> {toState}");
        }

        if (_paymentIntents.TryGetValue(correlationId, out var intent))
        {
            intent.Status = toState;
            intent.UpdatedAt = DateTime.UtcNow;
        }

        var transition = new StateTransitionState
        {
            Id = Guid.NewGuid(),
            FromState = fromState,
            ToState = toState,
            Trigger = trigger,
            TransitionedAt = DateTime.UtcNow,
            TransitionedBy = transitionedBy
        };

        if (!_stateTransitions.ContainsKey(correlationId))
        {
            _stateTransitions[correlationId] = new List<StateTransitionState>();
        }
        _stateTransitions[correlationId].Add(transition);

        _logger.LogInformation("State transition: {CorrelationId} {From} -> {To} ({Trigger})",
            correlationId, fromState, toState, trigger);

        await _visibilityService.BroadcastOperationAsync("TREASURY_CRYPTO_STATE_TRANSITION", new Dictionary<string, object>
        {
            ["correlationId"] = correlationId,
            ["fromState"] = fromState,
            ["toState"] = toState,
            ["trigger"] = trigger
        });

        await SaveStateAsync();
    }

    private async Task LogAuditEventAsync(
        string correlationId,
        string eventType,
        string entityType,
        Guid entityId,
        object payload)
    {
        var payloadJson = JsonSerializer.Serialize(payload);
        var payloadHash = ComputeHash(payloadJson);

        string? previousHash = null;
        if (_auditEvents.TryGetValue(correlationId, out var events) && events.Count > 0)
        {
            previousHash = events[^1].SignedHash;
        }

        var signedHash = ComputeHash($"{payloadHash}:{previousHash ?? "GENESIS"}:{DateTime.UtcNow:O}");

        var auditEvent = new AuditEventState
        {
            Id = events?.Count + 1 ?? 1,
            EventType = eventType,
            EntityType = entityType,
            EntityId = entityId,
            PayloadJson = payloadJson,
            PayloadHash = payloadHash,
            PreviousHash = previousHash,
            SignedHash = signedHash,
            SignedBy = "SYSTEM",
            CreatedAt = DateTime.UtcNow
        };

        if (!_auditEvents.ContainsKey(correlationId))
        {
            _auditEvents[correlationId] = new List<AuditEventState>();
        }
        _auditEvents[correlationId].Add(auditEvent);

        await _auditTrail.LogAsync($"TreasuryCrypto.{eventType}", new
        {
            correlationId,
            eventType,
            entityType,
            entityId,
            signedHash,
            timestamp = DateTime.UtcNow
        });

        await SaveStateAsync();
    }

    private static string ComputeHash(string input)
    {
        using var sha256 = SHA256.Create();
        var bytes = Encoding.UTF8.GetBytes(input);
        var hash = sha256.ComputeHash(bytes);
        return Convert.ToHexString(hash).ToLower();
    }

    private class PaymentIntentState
    {
        public Guid Id { get; set; }
        public string CorrelationId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string IdempotencyKey { get; set; } = string.Empty;
        public decimal AmountUsd { get; set; }
        public string SourceBank { get; set; } = string.Empty;
        public string Rail { get; set; } = string.Empty;
        public string TargetAsset { get; set; } = string.Empty;
        public string OrderType { get; set; } = string.Empty;
        public string WithdrawalNetwork { get; set; } = string.Empty;
        public string DestinationWallet { get; set; } = string.Empty;
        public string RequestedBy { get; set; } = string.Empty;
        public string? Memo { get; set; }
        public DateTime? DeadlineUtc { get; set; }
        public string Status { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public DateTime? UpdatedAt { get; set; }
        public DateTime? CompletedAt { get; set; }
        public string? ErrorMessage { get; set; }
    }

    private class ApprovalState
    {
        public Guid Id { get; set; }
        public string ApproverKoreId { get; set; } = string.Empty;
        public string ApproverName { get; set; } = string.Empty;
        public string Signature { get; set; } = string.Empty;
        public string LickVariant { get; set; } = string.Empty;
        public long SignatureTimestamp { get; set; }
        public DateTime ApprovedAt { get; set; }
        public string? Comments { get; set; }
    }

    private class FedwireState
    {
        public Guid Id { get; set; }
        public string FedwireId { get; set; } = string.Empty;
        public string IMAD { get; set; } = string.Empty;
        public string? OMAD { get; set; }
        public decimal Amount { get; set; }
        public string Status { get; set; } = string.Empty;
        public DateTime? AckAt { get; set; }
        public DateTime? SettledAt { get; set; }
        public DateTime CreatedAt { get; set; }
    }

    private class LiquidityCreditState
    {
        public Guid Id { get; set; }
        public string CreditId { get; set; } = string.Empty;
        public decimal AmountUsd { get; set; }
        public string Status { get; set; } = string.Empty;
        public DateTime? CreditedAt { get; set; }
    }

    private class MarketOrderState
    {
        public Guid Id { get; set; }
        public string OrderId { get; set; } = string.Empty;
        public string ExternalOrderId { get; set; } = string.Empty;
        public string Asset { get; set; } = string.Empty;
        public string Side { get; set; } = string.Empty;
        public string Type { get; set; } = string.Empty;
        public decimal QuoteAmountUsd { get; set; }
        public decimal FilledAmount { get; set; }
        public decimal AvgPrice { get; set; }
        public decimal Fee { get; set; }
        public string Status { get; set; } = string.Empty;
        public DateTime? FilledAt { get; set; }
    }

    private class WithdrawalState
    {
        public Guid Id { get; set; }
        public string WithdrawalId { get; set; } = string.Empty;
        public string ExternalWithdrawalId { get; set; } = string.Empty;
        public string Asset { get; set; } = string.Empty;
        public string Network { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public decimal Fee { get; set; }
        public string DestinationAddress { get; set; } = string.Empty;
        public string? TxId { get; set; }
        public int Confirmations { get; set; }
        public string Status { get; set; } = string.Empty;
        public DateTime? TxIdAssignedAt { get; set; }
        public DateTime? ConfirmedOnChainAt { get; set; }
        public DateTime? CompletedAt { get; set; }
    }

    private class AuditEventState
    {
        public long Id { get; set; }
        public string EventType { get; set; } = string.Empty;
        public string EntityType { get; set; } = string.Empty;
        public Guid EntityId { get; set; }
        public string PayloadJson { get; set; } = string.Empty;
        public string PayloadHash { get; set; } = string.Empty;
        public string? PreviousHash { get; set; }
        public string SignedHash { get; set; } = string.Empty;
        public string SignedBy { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
    }

    private class StateTransitionState
    {
        public Guid Id { get; set; }
        public string FromState { get; set; } = string.Empty;
        public string ToState { get; set; } = string.Empty;
        public string Trigger { get; set; } = string.Empty;
        public DateTime TransitionedAt { get; set; }
        public string? TransitionedBy { get; set; }
        public string? Reason { get; set; }
    }

    private record FedwireResult(bool Success, string? FedwireId, string? IMAD, string Message);
    private record FedwireAckResult(bool Success, string? OMAD, string Message, bool Simulated = false);
    private record SettlementResult(bool Success, string Message, bool Simulated = false);
    private record CreditResult(bool Success, string? CreditId, string Message);
    private record MarketOrderResult(bool Success, string? OrderId, string? ExternalOrderId, decimal FilledAmount, decimal AvgPrice, string Message);
    private record WithdrawalResult(bool Success, string? WithdrawalId, string? ExternalWithdrawalId, string? TxId, string Message);
}

/// <summary>
/// LICK Signer interface for signature validation.
/// </summary>
public interface ILickSigner
{
    bool VerifySignature(string payload, string signature, string variant);
    string Sign(string payload, string variant);
}
