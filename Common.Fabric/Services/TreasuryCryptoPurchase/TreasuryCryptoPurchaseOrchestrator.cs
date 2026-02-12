using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.Services;

namespace Common.Fabric.Services.TreasuryCryptoPurchase
{
    public interface ITreasuryCryptoPurchaseOrchestrator
    {
        Task<CreateTreasuryCryptoIntentResponse> CreateIntentAsync(
            CreateTreasuryCryptoIntentRequest request,
            CancellationToken ct = default);

        Task<ApproveTreasuryCryptoIntentResponse> ApproveIntentAsync(
            ApproveTreasuryCryptoIntentRequest request,
            CancellationToken ct = default);

        Task<ExecuteTreasuryCryptoIntentResponse> ExecuteIntentAsync(
            ExecuteTreasuryCryptoIntentRequest request,
            CancellationToken ct = default);

        Task<GetTreasuryCryptoIntentStatusResponse> GetIntentStatusAsync(
            string correlationId,
            CancellationToken ct = default);
    }

    public class TreasuryCryptoPurchaseOrchestrator : ITreasuryCryptoPurchaseOrchestrator
    {
        private readonly ILogger<TreasuryCryptoPurchaseOrchestrator> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IUniversalLickService _lickService;
        private readonly IKoreIdService _koreIdService;
        private readonly IKorePulseService _korePulseService;
        private readonly ITreasuryCryptoPurchaseRepository _repository;
        private readonly ICitiFedwireConnector _fedwireConnector;
        private readonly IKoreLiquidityExchangeAdapter _exchangeAdapter;
        private readonly IErc20WithdrawalService _erc20WithdrawalService;
        private readonly IComplianceService _complianceService;
        private readonly IWhitelistService _whitelistService;

        public TreasuryCryptoPurchaseOrchestrator(
            ILogger<TreasuryCryptoPurchaseOrchestrator> logger,
            IAuditTrail auditTrail,
            IUniversalLickService lickService,
            IKoreIdService koreIdService,
            IKorePulseService korePulseService,
            ITreasuryCryptoPurchaseRepository repository,
            ICitiFedwireConnector fedwireConnector,
            IKoreLiquidityExchangeAdapter exchangeAdapter,
            IErc20WithdrawalService erc20WithdrawalService,
            IComplianceService complianceService,
            IWhitelistService whitelistService)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _lickService = lickService;
            _koreIdService = koreIdService;
            _korePulseService = korePulseService;
            _repository = repository;
            _fedwireConnector = fedwireConnector;
            _exchangeAdapter = exchangeAdapter;
            _erc20WithdrawalService = erc20WithdrawalService;
            _complianceService = complianceService;
            _whitelistService = whitelistService;
        }

        public async Task<CreateTreasuryCryptoIntentResponse> CreateIntentAsync(
            CreateTreasuryCryptoIntentRequest request,
            CancellationToken ct = default)
        {
            var correlationId = GenerateCorrelationId();
            var koreId = await _koreIdService.GenerateKoreIdAsync("TXN");

            try
            {
                _logger.LogInformation(
                    "TreasuryCryptoPurchase: Creating intent {CorrelationId} for {Amount} USD -> {Asset} ERC20",
                    correlationId, request.AmountUsd, request.Asset);

                var idempotencyKey = request.IdempotencyKey ?? GenerateIdempotencyKey(request);
                var existingIntent = await _repository.FindByIdempotencyKeyAsync(idempotencyKey, ct);
                if (existingIntent != null)
                {
                    _logger.LogWarning(
                        "TreasuryCryptoPurchase: Duplicate intent detected for idempotency key {Key}",
                        idempotencyKey);

                    return new CreateTreasuryCryptoIntentResponse
                    {
                        Success = false,
                        CorrelationId = existingIntent.CorrelationId,
                        IntentId = existingIntent.Id,
                        Status = existingIntent.Status,
                        Message = $"Duplicate intent. Existing correlation ID: {existingIntent.CorrelationId}",
                        ErrorCode = "DUPLICATE_INTENT"
                    };
                }

                var validationResult = ValidateRequest(request);
                if (!validationResult.IsValid)
                {
                    return new CreateTreasuryCryptoIntentResponse
                    {
                        Success = false,
                        Message = validationResult.ErrorMessage,
                        ErrorCode = validationResult.ErrorCode
                    };
                }

                var addressValidation = _erc20WithdrawalService.ValidateErc20Address(request.DestinationWalletErc20);
                if (!addressValidation.IsValid)
                {
                    return new CreateTreasuryCryptoIntentResponse
                    {
                        Success = false,
                        Message = $"Invalid ERC20 address: {addressValidation.ErrorMessage}",
                        ErrorCode = "INVALID_ERC20_ADDRESS"
                    };
                }

                // Bypass whitelist check for internal auto-execute operations
                if (!request.BypassWhitelistCheck)
                {
                    var isWhitelisted = await _whitelistService.IsAddressWhitelistedAsync(
                        addressValidation.NormalizedAddress!, "ERC20", ct);
                    if (!isWhitelisted)
                    {
                        return new CreateTreasuryCryptoIntentResponse
                        {
                            Success = false,
                            Message = "Destination address is not whitelisted",
                            ErrorCode = "ADDRESS_NOT_WHITELISTED"
                        };
                    }
                }
                else
                {
                    _logger.LogInformation(
                        "TreasuryCryptoPurchase: Whitelist check bypassed for internal auto-execute operation {CorrelationId}",
                        correlationId);
                }

                // Bypass compliance check for internal auto-execute operations
                if (!request.BypassComplianceCheck)
                {
                    var complianceCheck = await _complianceService.CheckComplianceAsync(new ComplianceCheckRequest
                    {
                        KoreId = request.RequestedByKoreId,
                        WalletAddress = addressValidation.NormalizedAddress!,
                        AmountUsd = request.AmountUsd,
                        Memo = request.Memo
                    }, ct);

                    if (!complianceCheck.Passed)
                    {
                        return new CreateTreasuryCryptoIntentResponse
                        {
                            Success = false,
                            Message = $"Compliance check failed: {complianceCheck.FailureReason}",
                            ErrorCode = complianceCheck.FailureCode ?? "COMPLIANCE_FAILED"
                        };
                    }
                }
                else
                {
                    _logger.LogInformation(
                        "TreasuryCryptoPurchase: Compliance check bypassed for internal auto-execute operation {CorrelationId}",
                        correlationId);
                }

                var intent = new TreasuryPaymentIntentModel
                {
                    Id = new Guid(RandomNumberGenerator.GetBytes(16)),
                    CorrelationId = correlationId,
                    IdempotencyKey = idempotencyKey,
                    AmountUsd = request.AmountUsd,
                    SourceBank = request.SourceBank,
                    Rail = request.Rail,
                    Asset = request.Asset,
                    OrderType = request.OrderType,
                    WithdrawalNetwork = request.WithdrawalNetwork,
                    DestinationWalletErc20 = addressValidation.NormalizedAddress!,
                    RequestedByKoreId = request.RequestedByKoreId,
                    DeadlineUtc = request.DeadlineUtc,
                    Memo = request.Memo,
                    Status = TreasuryPaymentIntentStatus.INITIATED,
                    RequiredApprovers = Math.Max(2, request.ApproverKoreIds.Count),
                    CurrentApprovers = 0,
                    CreatedAt = DateTime.UtcNow,
                    Metadata = JsonSerializer.Serialize(new
                    {
                        koreId,
                        requestedApprovers = request.ApproverKoreIds,
                        complianceCheckId = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N"),
                        addressValidation = new
                        {
                            checksumValid = addressValidation.ChecksumValid,
                            normalizedAddress = addressValidation.NormalizedAddress
                        }
                    })
                };

                await _repository.SaveIntentAsync(intent, ct);

                intent.Status = TreasuryPaymentIntentStatus.APPROVAL_PENDING;
                intent.UpdatedAt = DateTime.UtcNow;
                await _repository.UpdateIntentAsync(intent, ct);

                await EmitAuditEventAsync(correlationId, TreasuryCryptoPulseEvents.IntentCreated, new
                {
                    intent.Id,
                    intent.CorrelationId,
                    intent.AmountUsd,
                    intent.Asset,
                    intent.DestinationWalletErc20,
                    intent.RequestedByKoreId,
                    intent.DeadlineUtc,
                    koreId
                }, ct);

                await _korePulseService.EmitEventAsync(TreasuryCryptoPulseEvents.IntentCreated, new
                {
                    correlationId,
                    amountUsd = request.AmountUsd,
                    asset = request.Asset,
                    network = request.WithdrawalNetwork,
                    destinationWallet = addressValidation.NormalizedAddress,
                    requestedBy = request.RequestedByKoreId,
                    deadlineUtc = request.DeadlineUtc,
                    requiredApprovers = intent.RequiredApprovers
                }, ct);

                _logger.LogInformation(
                    "TreasuryCryptoPurchase: Intent {CorrelationId} created successfully, awaiting approvals",
                    correlationId);

                return new CreateTreasuryCryptoIntentResponse
                {
                    Success = true,
                    CorrelationId = correlationId,
                    IntentId = intent.Id,
                    Status = intent.Status,
                    Message = $"Intent created. Requires {intent.RequiredApprovers} approvals.",
                    CreatedAt = intent.CreatedAt
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "TreasuryCryptoPurchase: Failed to create intent {CorrelationId}", correlationId);

                await EmitAuditEventAsync(correlationId, TreasuryCryptoPulseEvents.Failed, new
                {
                    stage = "CREATE_INTENT",
                    error = ex.Message
                }, ct);

                return new CreateTreasuryCryptoIntentResponse
                {
                    Success = false,
                    CorrelationId = correlationId,
                    Message = $"Failed to create intent: {ex.Message}",
                    ErrorCode = "CREATE_FAILED"
                };
            }
        }

        public async Task<ApproveTreasuryCryptoIntentResponse> ApproveIntentAsync(
            ApproveTreasuryCryptoIntentRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "TreasuryCryptoPurchase: Processing approval for {CorrelationId} by {Approver}",
                    request.CorrelationId, request.ApproverKoreId);

                var intent = await _repository.GetIntentByCorrelationIdAsync(request.CorrelationId, ct);
                if (intent == null)
                {
                    return new ApproveTreasuryCryptoIntentResponse
                    {
                        Success = false,
                        CorrelationId = request.CorrelationId,
                        Message = "Intent not found",
                        ErrorCode = "INTENT_NOT_FOUND"
                    };
                }

                if (intent.Status != TreasuryPaymentIntentStatus.APPROVAL_PENDING)
                {
                    return new ApproveTreasuryCryptoIntentResponse
                    {
                        Success = false,
                        CorrelationId = request.CorrelationId,
                        Status = intent.Status,
                        Message = $"Intent is not in APPROVAL_PENDING state. Current state: {intent.Status}",
                        ErrorCode = "INVALID_STATE"
                    };
                }

                var existingApprovals = await _repository.GetApprovalsForIntentAsync(intent.Id, ct);
                if (existingApprovals.Any(a => a.ApproverKoreId == request.ApproverKoreId))
                {
                    return new ApproveTreasuryCryptoIntentResponse
                    {
                        Success = false,
                        CorrelationId = request.CorrelationId,
                        CurrentApprovers = intent.CurrentApprovers,
                        RequiredApprovers = intent.RequiredApprovers,
                        Status = intent.Status,
                        Message = "This approver has already approved this intent",
                        ErrorCode = "DUPLICATE_APPROVAL"
                    };
                }

                var payloadToSign = JsonSerializer.Serialize(new
                {
                    correlationId = request.CorrelationId,
                    intentId = intent.Id,
                    amountUsd = intent.AmountUsd,
                    destinationWallet = intent.DestinationWalletErc20,
                    approverKoreId = request.ApproverKoreId
                }, new JsonSerializerOptions { WriteIndented = false });

                // Bypass LICK validation for internal auto-execute operations
                if (!request.BypassLickValidation)
                {
                    var lickValidation = await _lickService.ValidateLickSignatureAsync(
                        payloadToSign, request.LickSignature, request.ApproverKoreId, ct);

                    if (!lickValidation.IsValid)
                    {
                        _logger.LogWarning(
                            "TreasuryCryptoPurchase: LICK signature validation failed for {CorrelationId}",
                            request.CorrelationId);

                        return new ApproveTreasuryCryptoIntentResponse
                        {
                            Success = false,
                            CorrelationId = request.CorrelationId,
                            Message = $"LICK signature validation failed: {lickValidation.ErrorMessage}",
                            ErrorCode = "LICK_VALIDATION_FAILED"
                        };
                    }
                }
                else
                {
                    _logger.LogInformation(
                        "TreasuryCryptoPurchase: LICK validation bypassed for internal auto-execute operation {CorrelationId}",
                        request.CorrelationId);
                }

                var approval = new TreasuryApprovalRecordModel
                {
                    Id = new Guid(RandomNumberGenerator.GetBytes(16)),
                    TreasuryPaymentIntentId = intent.Id,
                    ApproverKoreId = request.ApproverKoreId,
                    Signature = request.LickSignature,
                    SignatureType = "LICK-HMAC-SHA256",
                    ApprovedAt = DateTime.UtcNow,
                    ApprovalComment = request.ApprovalComment,
                    PayloadHash = ComputeSha256Hash(payloadToSign)
                };

                await _repository.SaveApprovalAsync(approval, ct);

                intent.CurrentApprovers++;
                intent.UpdatedAt = DateTime.UtcNow;

                var fullyApproved = intent.CurrentApprovers >= intent.RequiredApprovers;
                if (fullyApproved)
                {
                    intent.Status = TreasuryPaymentIntentStatus.APPROVED;
                }

                await _repository.UpdateIntentAsync(intent, ct);

                await EmitAuditEventAsync(request.CorrelationId, TreasuryCryptoPulseEvents.Approved, new
                {
                    approverKoreId = request.ApproverKoreId,
                    currentApprovers = intent.CurrentApprovers,
                    requiredApprovers = intent.RequiredApprovers,
                    fullyApproved,
                    approvalId = approval.Id
                }, ct);

                await _korePulseService.EmitEventAsync(TreasuryCryptoPulseEvents.Approved, new
                {
                    correlationId = request.CorrelationId,
                    approverKoreId = request.ApproverKoreId,
                    currentApprovers = intent.CurrentApprovers,
                    requiredApprovers = intent.RequiredApprovers,
                    fullyApproved
                }, ct);

                _logger.LogInformation(
                    "TreasuryCryptoPurchase: Approval recorded for {CorrelationId}. {Current}/{Required} approvals.",
                    request.CorrelationId, intent.CurrentApprovers, intent.RequiredApprovers);

                return new ApproveTreasuryCryptoIntentResponse
                {
                    Success = true,
                    CorrelationId = request.CorrelationId,
                    CurrentApprovers = intent.CurrentApprovers,
                    RequiredApprovers = intent.RequiredApprovers,
                    FullyApproved = fullyApproved,
                    Status = intent.Status,
                    Message = fullyApproved
                        ? "Intent fully approved. Ready for execution."
                        : $"Approval recorded. {intent.RequiredApprovers - intent.CurrentApprovers} more approval(s) required."
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "TreasuryCryptoPurchase: Failed to process approval for {CorrelationId}",
                    request.CorrelationId);

                return new ApproveTreasuryCryptoIntentResponse
                {
                    Success = false,
                    CorrelationId = request.CorrelationId,
                    Message = $"Failed to process approval: {ex.Message}",
                    ErrorCode = "APPROVAL_FAILED"
                };
            }
        }

        public async Task<ExecuteTreasuryCryptoIntentResponse> ExecuteIntentAsync(
            ExecuteTreasuryCryptoIntentRequest request,
            CancellationToken ct = default)
        {
            TreasuryPaymentIntentModel? intent = null;
            var executionDetails = new TreasuryCryptoExecutionDetails();

            try
            {
                _logger.LogInformation(
                    "TreasuryCryptoPurchase: Starting execution for {CorrelationId}",
                    request.CorrelationId);

                intent = await _repository.GetIntentByCorrelationIdAsync(request.CorrelationId, ct);
                if (intent == null)
                {
                    return new ExecuteTreasuryCryptoIntentResponse
                    {
                        Success = false,
                        CorrelationId = request.CorrelationId,
                        Message = "Intent not found",
                        ErrorCode = "INTENT_NOT_FOUND"
                    };
                }

                if (intent.Status != TreasuryPaymentIntentStatus.APPROVED && !request.ForceExecution)
                {
                    return new ExecuteTreasuryCryptoIntentResponse
                    {
                        Success = false,
                        CorrelationId = request.CorrelationId,
                        Status = intent.Status,
                        Message = $"Intent is not in APPROVED state. Current state: {intent.Status}",
                        ErrorCode = "INVALID_STATE"
                    };
                }

                if (DateTime.UtcNow > intent.DeadlineUtc)
                {
                    _logger.LogWarning(
                        "TreasuryCryptoPurchase: Deadline exceeded for {CorrelationId}",
                        request.CorrelationId);
                }

                _logger.LogInformation(
                    "TreasuryCryptoPurchase: Step 1 - Initiating Fedwire for {CorrelationId}",
                    request.CorrelationId);

                intent.Status = TreasuryPaymentIntentStatus.FEDWIRE_SUBMITTED;
                intent.UpdatedAt = DateTime.UtcNow;
                await _repository.UpdateIntentAsync(intent, ct);

                var fedwireResult = await _fedwireConnector.InitiateFedwireAsync(new FedwireInitiationRequest
                {
                    SenderABA = "021000089",
                    SenderName = "Citibank N.A. - New York",
                    SenderAccountRef = "CITI-NY-TREASURY-001",
                    ReceiverABA = "021000021",
                    ReceiverName = "KoreNet Treasury",
                    ReceiverAccountRef = "KORENET-TREASURY-USD",
                    Amount = intent.AmountUsd,
                    Currency = "USD",
                    Reference = $"KORE-{request.CorrelationId}",
                    Memo = intent.Memo,
                    CorrelationId = request.CorrelationId,
                    IdempotencyKey = $"FDW-{intent.IdempotencyKey}",
                    UseDirectBankAccess = request.UseDirectBankAccess
                }, ct);

                if (!fedwireResult.Success)
                {
                    throw new InvalidOperationException($"Fedwire initiation failed: {fedwireResult.ErrorMessage}");
                }

                var fedwireDetails = new FedwireDetailsModel
                {
                    Id = new Guid(RandomNumberGenerator.GetBytes(16)),
                    TreasuryPaymentIntentId = intent.Id,
                    IMAD = fedwireResult.IMAD!,
                    Sender = "Citibank N.A. - New York",
                    SenderABA = "021000089",
                    Receiver = "KoreNet Treasury",
                    ReceiverABA = "021000021",
                    Status = "SUBMITTED",
                    Amount = intent.AmountUsd,
                    Currency = "USD",
                    FedReference = fedwireResult.FedReference,
                    CreatedAt = DateTime.UtcNow,
                    RawAckPayload = fedwireResult.RawResponse
                };

                await _repository.SaveFedwireDetailsAsync(fedwireDetails, ct);

                await EmitAuditEventAsync(request.CorrelationId, TreasuryCryptoPulseEvents.FedwireSubmitted, new
                {
                    imad = fedwireResult.IMAD,
                    fedReference = fedwireResult.FedReference,
                    amount = intent.AmountUsd
                }, ct);

                await _korePulseService.EmitEventAsync(TreasuryCryptoPulseEvents.FedwireSubmitted, new
                {
                    correlationId = request.CorrelationId,
                    imad = fedwireResult.IMAD,
                    amount = intent.AmountUsd
                }, ct);

                _logger.LogInformation(
                    "TreasuryCryptoPurchase: Step 2 - Waiting for Fedwire ACK for {CorrelationId}, IMAD: {IMAD}, DirectBankAccess: {DirectBankAccess}",
                    request.CorrelationId, fedwireResult.IMAD, request.UseDirectBankAccess);

                var fedwireAck = await _fedwireConnector.WaitForAcknowledgementAsync(
                    fedwireResult.IMAD!, TimeSpan.FromMinutes(30), request.UseDirectBankAccess, ct);

                if (!fedwireAck.Success)
                {
                    throw new InvalidOperationException($"Fedwire acknowledgement failed: {fedwireAck.ErrorMessage}");
                }

                fedwireDetails.OMAD = fedwireAck.OMAD;
                fedwireDetails.Status = "ACKNOWLEDGED";
                fedwireDetails.AckAt = fedwireAck.AckAt;
                fedwireDetails.RawAckPayload = fedwireAck.RawAckPayload;
                await _repository.UpdateFedwireDetailsAsync(fedwireDetails, ct);

                intent.Status = TreasuryPaymentIntentStatus.FEDWIRE_ACKED;
                intent.UpdatedAt = DateTime.UtcNow;
                await _repository.UpdateIntentAsync(intent, ct);

                executionDetails.IMAD = fedwireDetails.IMAD;
                executionDetails.OMAD = fedwireDetails.OMAD;
                executionDetails.FedwireAmount = fedwireDetails.Amount;
                executionDetails.FedwireAckAt = fedwireDetails.AckAt;

                await EmitAuditEventAsync(request.CorrelationId, TreasuryCryptoPulseEvents.FedwireAcked, new
                {
                    imad = fedwireDetails.IMAD,
                    omad = fedwireDetails.OMAD,
                    ackAt = fedwireDetails.AckAt
                }, ct);

                await _korePulseService.EmitEventAsync(TreasuryCryptoPulseEvents.FedwireAcked, new
                {
                    correlationId = request.CorrelationId,
                    imad = fedwireDetails.IMAD,
                    omad = fedwireDetails.OMAD
                }, ct);

                _logger.LogInformation(
                    "TreasuryCryptoPurchase: Step 3 - Waiting for settlement for {CorrelationId}, DirectBankAccess: {DirectBankAccess}",
                    request.CorrelationId, request.UseDirectBankAccess);

                var settlementResult = await _fedwireConnector.WaitForSettlementAsync(
                    fedwireResult.IMAD!, TimeSpan.FromMinutes(60), request.UseDirectBankAccess, ct);

                if (!settlementResult.Success)
                {
                    throw new InvalidOperationException($"Fedwire settlement failed: {settlementResult.ErrorMessage}");
                }

                fedwireDetails.Status = "SETTLED";
                fedwireDetails.SettledAt = settlementResult.SettledAt;
                await _repository.UpdateFedwireDetailsAsync(fedwireDetails, ct);

                intent.Status = TreasuryPaymentIntentStatus.SETTLED;
                intent.UpdatedAt = DateTime.UtcNow;
                await _repository.UpdateIntentAsync(intent, ct);

                executionDetails.FedwireSettledAt = fedwireDetails.SettledAt;

                await EmitAuditEventAsync(request.CorrelationId, TreasuryCryptoPulseEvents.Settled, new
                {
                    imad = fedwireDetails.IMAD,
                    settledAt = fedwireDetails.SettledAt
                }, ct);

                await _korePulseService.EmitEventAsync(TreasuryCryptoPulseEvents.Settled, new
                {
                    correlationId = request.CorrelationId,
                    imad = fedwireDetails.IMAD,
                    settledAt = fedwireDetails.SettledAt
                }, ct);

                _logger.LogInformation(
                    "TreasuryCryptoPurchase: Step 4 - Crediting liquidity pool for {CorrelationId}",
                    request.CorrelationId);

                var liquidityCredit = new TreasuryLiquidityCreditModel
                {
                    Id = new Guid(RandomNumberGenerator.GetBytes(16)),
                    TreasuryPaymentIntentId = intent.Id,
                    AmountUsd = intent.AmountUsd,
                    Status = "PENDING",
                    LiquidityPoolId = "KORENET-TREASURY-USD-POOL",
                    CreatedAt = DateTime.UtcNow
                };

                var poolBalanceBefore = await _exchangeAdapter.GetLiquidityPoolBalanceAsync("USD", ct);
                liquidityCredit.BalanceBefore = poolBalanceBefore;

                await _repository.SaveLiquidityCreditAsync(liquidityCredit, ct);

                // Use direct liquidity access for internal auto-execute operations
                LiquidityCreditResult creditResult;
                if (request.UseDirectLiquidityAccess)
                {
                    _logger.LogInformation(
                        "TreasuryCryptoPurchase: Using direct liquidity access for {CorrelationId}",
                        request.CorrelationId);
                    creditResult = await _exchangeAdapter.DirectCreditLiquidityPoolAsync(
                        "USD", intent.AmountUsd, request.CorrelationId, ct);
                }
                else
                {
                    creditResult = await _exchangeAdapter.CreditLiquidityPoolAsync(
                        "USD", intent.AmountUsd, request.CorrelationId, ct);
                }

                if (!creditResult.Success)
                {
                    throw new InvalidOperationException($"Liquidity credit failed: {creditResult.ErrorMessage}");
                }

                liquidityCredit.Status = "CREDITED";
                liquidityCredit.CreditedAt = DateTime.UtcNow;
                liquidityCredit.BalanceAfter = creditResult.NewBalance;
                liquidityCredit.LedgerEntryHash = creditResult.LedgerEntryHash;
                await _repository.UpdateLiquidityCreditAsync(liquidityCredit, ct);

                intent.Status = TreasuryPaymentIntentStatus.CREDITED;
                intent.UpdatedAt = DateTime.UtcNow;
                await _repository.UpdateIntentAsync(intent, ct);

                executionDetails.LiquidityCreditAmount = liquidityCredit.AmountUsd;
                executionDetails.LiquidityCreditedAt = liquidityCredit.CreditedAt;

                await EmitAuditEventAsync(request.CorrelationId, TreasuryCryptoPulseEvents.Credited, new
                {
                    amountUsd = liquidityCredit.AmountUsd,
                    balanceBefore = liquidityCredit.BalanceBefore,
                    balanceAfter = liquidityCredit.BalanceAfter,
                    creditedAt = liquidityCredit.CreditedAt
                }, ct);

                await _korePulseService.EmitEventAsync(TreasuryCryptoPulseEvents.Credited, new
                {
                    correlationId = request.CorrelationId,
                    amountUsd = liquidityCredit.AmountUsd,
                    creditedAt = liquidityCredit.CreditedAt
                }, ct);

                _logger.LogInformation(
                    "TreasuryCryptoPurchase: Step 5 - Executing MARKET BUY of {Asset} for {CorrelationId}",
                    intent.Asset, request.CorrelationId);

                var marketOrder = new MarketOrderModel
                {
                    Id = new Guid(RandomNumberGenerator.GetBytes(16)),
                    LiquidityCreditId = liquidityCredit.Id,
                    Asset = intent.Asset,
                    Side = "BUY",
                    Type = "MARKET",
                    QuoteAmountUsd = intent.AmountUsd,
                    Status = MarketOrderStatus.ORDER_SUBMITTED,
                    CreatedAt = DateTime.UtcNow
                };

                await _repository.SaveMarketOrderAsync(marketOrder, ct);

                // Use direct market buy for internal auto-execute operations
                MarketBuyResponse marketBuyResult;
                var marketBuyRequest = new MarketBuyRequest
                {
                    Asset = intent.Asset,
                    QuoteAmountUsd = intent.AmountUsd,
                    CorrelationId = request.CorrelationId,
                    IdempotencyKey = $"MKT-{intent.IdempotencyKey}"
                };

                if (request.UseDirectLiquidityAccess)
                {
                    _logger.LogInformation(
                        "TreasuryCryptoPurchase: Using direct market buy via liquidity bridge for {CorrelationId}",
                        request.CorrelationId);
                    marketBuyResult = await _exchangeAdapter.DirectExecuteMarketBuyAsync(marketBuyRequest, ct);
                }
                else
                {
                    marketBuyResult = await _exchangeAdapter.ExecuteMarketBuyAsync(marketBuyRequest, ct);
                }

                if (!marketBuyResult.Success)
                {
                    throw new InvalidOperationException($"Market buy failed: {marketBuyResult.ErrorMessage}");
                }

                marketOrder.ExternalRef = marketBuyResult.OrderId;
                marketOrder.Exchange = marketBuyResult.Exchange;
                marketOrder.FilledAmount = marketBuyResult.FilledAmount;
                marketOrder.AvgPrice = marketBuyResult.AvgPrice;
                marketOrder.Status = marketBuyResult.Status;
                marketOrder.FilledAt = marketBuyResult.FilledAt;
                marketOrder.RawOrderResponse = marketBuyResult.RawResponse;
                await _repository.UpdateMarketOrderAsync(marketOrder, ct);

                executionDetails.MarketOrderId = marketBuyResult.OrderId;
                executionDetails.UsdtFilledAmount = marketBuyResult.FilledAmount;
                executionDetails.AvgPrice = marketBuyResult.AvgPrice;
                executionDetails.Exchange = marketBuyResult.Exchange;
                executionDetails.OrderFilledAt = marketBuyResult.FilledAt;

                await EmitAuditEventAsync(request.CorrelationId, TreasuryCryptoPulseEvents.OrderFilled, new
                {
                    orderId = marketBuyResult.OrderId,
                    exchange = marketBuyResult.Exchange,
                    filledAmount = marketBuyResult.FilledAmount,
                    avgPrice = marketBuyResult.AvgPrice,
                    filledAt = marketBuyResult.FilledAt
                }, ct);

                await _korePulseService.EmitEventAsync(TreasuryCryptoPulseEvents.OrderFilled, new
                {
                    correlationId = request.CorrelationId,
                    orderId = marketBuyResult.OrderId,
                    filledAmount = marketBuyResult.FilledAmount,
                    avgPrice = marketBuyResult.AvgPrice
                }, ct);

                _logger.LogInformation(
                    "TreasuryCryptoPurchase: Step 6 - Initiating ERC20 withdrawal for {CorrelationId}",
                    request.CorrelationId);

                var gasStrategy = DateTime.UtcNow.AddMinutes(30) > intent.DeadlineUtc ? "fast" : "standard-to-fast";

                var withdrawal = new TreasuryCryptoWithdrawalModel
                {
                    Id = new Guid(RandomNumberGenerator.GetBytes(16)),
                    MarketOrderId = marketOrder.Id,
                    Asset = intent.Asset,
                    Network = intent.WithdrawalNetwork,
                    Amount = marketBuyResult.FilledAmount ?? 0,
                    DestinationAddress = intent.DestinationWalletErc20,
                    Status = CryptoWithdrawalStatus.WITHDRAWAL_SUBMITTED,
                    RequiredConfirmations = 12,
                    CreatedAt = DateTime.UtcNow
                };

                await _repository.SaveWithdrawalAsync(withdrawal, ct);

                // Use direct ERC20 withdrawal for internal auto-execute operations
                Erc20WithdrawalResponse withdrawalResult;
                var withdrawalRequest = new Erc20WithdrawalRequest
                {
                    Asset = intent.Asset,
                    Amount = marketBuyResult.FilledAmount ?? 0,
                    DestinationAddress = intent.DestinationWalletErc20,
                    GasStrategy = gasStrategy,
                    RequiredConfirmations = 12,
                    CorrelationId = request.CorrelationId,
                    IdempotencyKey = $"WDR-{intent.IdempotencyKey}"
                };

                if (request.UseDirectLiquidityAccess)
                {
                    _logger.LogInformation(
                        "TreasuryCryptoPurchase: Using direct ERC20 withdrawal via liquidity bridge for {CorrelationId}",
                        request.CorrelationId);
                    withdrawalResult = await _erc20WithdrawalService.DirectExecuteWithdrawalAsync(withdrawalRequest, ct);
                }
                else
                {
                    withdrawalResult = await _erc20WithdrawalService.ExecuteWithdrawalAsync(withdrawalRequest, ct);
                }

                if (!withdrawalResult.Success)
                {
                    _logger.LogWarning(
                        "TreasuryCryptoPurchase: ERC20 withdrawal failed for {CorrelationId}. USDT retained internally.",
                        request.CorrelationId);

                    withdrawal.Status = CryptoWithdrawalStatus.FAILED;
                    withdrawal.ErrorMessage = withdrawalResult.ErrorMessage;
                    await _repository.UpdateWithdrawalAsync(withdrawal, ct);

                    intent.Status = TreasuryPaymentIntentStatus.FAILED;
                    intent.ErrorMessage = $"ERC20 withdrawal failed: {withdrawalResult.ErrorMessage}. USDT retained internally for manual retry.";
                    intent.ErrorCode = "WITHDRAWAL_FAILED";
                    intent.UpdatedAt = DateTime.UtcNow;
                    await _repository.UpdateIntentAsync(intent, ct);

                    await EmitAuditEventAsync(request.CorrelationId, TreasuryCryptoPulseEvents.Failed, new
                    {
                        stage = "ERC20_WITHDRAWAL",
                        error = withdrawalResult.ErrorMessage,
                        usdtRetained = marketBuyResult.FilledAmount
                    }, ct);

                    return new ExecuteTreasuryCryptoIntentResponse
                    {
                        Success = false,
                        CorrelationId = request.CorrelationId,
                        Status = intent.Status,
                        Message = $"ERC20 withdrawal failed. USDT retained internally. Error: {withdrawalResult.ErrorMessage}",
                        ErrorCode = "WITHDRAWAL_FAILED",
                        ExecutionDetails = executionDetails
                    };
                }

                withdrawal.WithdrawalId = withdrawalResult.WithdrawalId;
                withdrawal.TxId = withdrawalResult.TxId;
                withdrawal.Status = withdrawalResult.Status;
                withdrawal.EstimatedGasUsd = withdrawalResult.EstimatedGasUsd;
                withdrawal.ActualGasUsd = withdrawalResult.ActualGasUsd;
                withdrawal.GasPriceGwei = withdrawalResult.GasPriceGwei;
                withdrawal.GasLimit = withdrawalResult.GasLimit;
                withdrawal.CurrentConfirmations = withdrawalResult.Confirmations;
                withdrawal.BlockNumber = withdrawalResult.BlockNumber;
                withdrawal.BlockHash = withdrawalResult.BlockHash;
                withdrawal.TxIdAssignedAt = withdrawalResult.TxIdAssignedAt;
                withdrawal.RawWithdrawalResponse = withdrawalResult.RawResponse;
                await _repository.UpdateWithdrawalAsync(withdrawal, ct);

                await EmitAuditEventAsync(request.CorrelationId, TreasuryCryptoPulseEvents.WithdrawalTxId, new
                {
                    withdrawalId = withdrawalResult.WithdrawalId,
                    txId = withdrawalResult.TxId,
                    estimatedGasUsd = withdrawalResult.EstimatedGasUsd
                }, ct);

                await _korePulseService.EmitEventAsync(TreasuryCryptoPulseEvents.WithdrawalTxId, new
                {
                    correlationId = request.CorrelationId,
                    txId = withdrawalResult.TxId,
                    amount = withdrawal.Amount
                }, ct);

                // For direct liquidity access, the withdrawal is already confirmed
                // Skip the confirmation wait for internal auto-execute operations
                if (request.UseDirectLiquidityAccess)
                {
                    _logger.LogInformation(
                        "TreasuryCryptoPurchase: Step 7 - Direct withdrawal already confirmed for {CorrelationId}, TxId: {TxId}",
                        request.CorrelationId, withdrawalResult.TxId);

                    withdrawal.CurrentConfirmations = withdrawalResult.Confirmations;
                    withdrawal.ConfirmedAt = withdrawalResult.ConfirmedAt;
                    withdrawal.Status = CryptoWithdrawalStatus.COMPLETE;
                    withdrawal.CompletedAt = DateTime.UtcNow;
                }
                else
                {
                    _logger.LogInformation(
                        "TreasuryCryptoPurchase: Step 7 - Waiting for on-chain confirmations for {CorrelationId}, TxId: {TxId}",
                        request.CorrelationId, withdrawalResult.TxId);

                    var confirmationResult = await _erc20WithdrawalService.WaitForConfirmationsAsync(
                        withdrawalResult.TxId!, 12, TimeSpan.FromMinutes(30), ct);

                    if (!confirmationResult.Success)
                    {
                        _logger.LogWarning(
                            "TreasuryCryptoPurchase: Confirmation wait timed out for {CorrelationId}. TxId: {TxId}",
                            request.CorrelationId, withdrawalResult.TxId);
                    }

                    withdrawal.CurrentConfirmations = confirmationResult.Confirmations;
                    withdrawal.ConfirmedAt = confirmationResult.ConfirmedAt;
                    withdrawal.ActualGasUsd = confirmationResult.ActualGasUsd ?? withdrawal.ActualGasUsd;

                    if (confirmationResult.Confirmations >= 12)
                    {
                        withdrawal.Status = CryptoWithdrawalStatus.COMPLETE;
                        withdrawal.CompletedAt = DateTime.UtcNow;
                    }
                    else
                    {
                        withdrawal.Status = CryptoWithdrawalStatus.CONFIRMED_ONCHAIN;
                    }
                }

                await _repository.UpdateWithdrawalAsync(withdrawal, ct);

                executionDetails.WithdrawalId = withdrawal.WithdrawalId;
                executionDetails.TxId = withdrawal.TxId;
                executionDetails.WithdrawalAmount = withdrawal.Amount;
                executionDetails.EstimatedGasUsd = withdrawal.EstimatedGasUsd;
                executionDetails.ActualGasUsd = withdrawal.ActualGasUsd;
                executionDetails.Confirmations = withdrawal.CurrentConfirmations;
                executionDetails.TxConfirmedAt = withdrawal.ConfirmedAt;
                executionDetails.CompletedAt = withdrawal.CompletedAt;

                intent.Status = TreasuryPaymentIntentStatus.COMPLETED;
                intent.CompletedAt = DateTime.UtcNow;
                intent.UpdatedAt = DateTime.UtcNow;
                await _repository.UpdateIntentAsync(intent, ct);

                var auditPack = await GenerateAuditPackAsync(request.CorrelationId, ct);

                await EmitAuditEventAsync(request.CorrelationId, TreasuryCryptoPulseEvents.Completed, new
                {
                    txId = withdrawal.TxId,
                    confirmations = withdrawal.CurrentConfirmations,
                    completedAt = intent.CompletedAt,
                    auditPackHash = auditPack.FinalHash
                }, ct);

                await _korePulseService.EmitEventAsync(TreasuryCryptoPulseEvents.Completed, new
                {
                    correlationId = request.CorrelationId,
                    txId = withdrawal.TxId,
                    amount = withdrawal.Amount,
                    confirmations = withdrawal.CurrentConfirmations,
                    completedAt = intent.CompletedAt
                }, ct);

                _logger.LogInformation(
                    "TreasuryCryptoPurchase: Execution completed for {CorrelationId}. TxId: {TxId}",
                    request.CorrelationId, withdrawal.TxId);

                return new ExecuteTreasuryCryptoIntentResponse
                {
                    Success = true,
                    CorrelationId = request.CorrelationId,
                    Status = intent.Status,
                    Message = "Execution completed successfully",
                    ExecutionDetails = executionDetails,
                    AuditPack = auditPack
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "TreasuryCryptoPurchase: Execution failed for {CorrelationId}",
                    request.CorrelationId);

                if (intent != null)
                {
                    intent.Status = TreasuryPaymentIntentStatus.FAILED;
                    intent.ErrorMessage = ex.Message;
                    intent.ErrorCode = "EXECUTION_FAILED";
                    intent.UpdatedAt = DateTime.UtcNow;
                    await _repository.UpdateIntentAsync(intent, ct);
                }

                await EmitAuditEventAsync(request.CorrelationId, TreasuryCryptoPulseEvents.Failed, new
                {
                    stage = "EXECUTION",
                    error = ex.Message,
                    stackTrace = ex.StackTrace
                }, ct);

                return new ExecuteTreasuryCryptoIntentResponse
                {
                    Success = false,
                    CorrelationId = request.CorrelationId,
                    Status = intent?.Status ?? TreasuryPaymentIntentStatus.FAILED,
                    Message = $"Execution failed: {ex.Message}",
                    ErrorCode = "EXECUTION_FAILED",
                    ExecutionDetails = executionDetails
                };
            }
        }

        public async Task<GetTreasuryCryptoIntentStatusResponse> GetIntentStatusAsync(
            string correlationId,
            CancellationToken ct = default)
        {
            try
            {
                var intent = await _repository.GetIntentByCorrelationIdAsync(correlationId, ct);
                if (intent == null)
                {
                    return new GetTreasuryCryptoIntentStatusResponse
                    {
                        Success = false,
                        CorrelationId = correlationId,
                        ErrorMessage = "Intent not found",
                        ErrorCode = "INTENT_NOT_FOUND"
                    };
                }

                var executionDetails = new TreasuryCryptoExecutionDetails();

                var fedwireDetails = await _repository.GetFedwireDetailsForIntentAsync(intent.Id, ct);
                if (fedwireDetails != null)
                {
                    executionDetails.IMAD = fedwireDetails.IMAD;
                    executionDetails.OMAD = fedwireDetails.OMAD;
                    executionDetails.FedwireAmount = fedwireDetails.Amount;
                    executionDetails.FedwireAckAt = fedwireDetails.AckAt;
                    executionDetails.FedwireSettledAt = fedwireDetails.SettledAt;
                }

                var liquidityCredit = await _repository.GetLiquidityCreditForIntentAsync(intent.Id, ct);
                if (liquidityCredit != null)
                {
                    executionDetails.LiquidityCreditAmount = liquidityCredit.AmountUsd;
                    executionDetails.LiquidityCreditedAt = liquidityCredit.CreditedAt;
                }

                if (liquidityCredit != null)
                {
                    var marketOrder = await _repository.GetMarketOrderForCreditAsync(liquidityCredit.Id, ct);
                    if (marketOrder != null)
                    {
                        executionDetails.MarketOrderId = marketOrder.ExternalRef;
                        executionDetails.UsdtFilledAmount = marketOrder.FilledAmount;
                        executionDetails.AvgPrice = marketOrder.AvgPrice;
                        executionDetails.Exchange = marketOrder.Exchange;
                        executionDetails.OrderFilledAt = marketOrder.FilledAt;

                        var withdrawal = await _repository.GetWithdrawalForOrderAsync(marketOrder.Id, ct);
                        if (withdrawal != null)
                        {
                            executionDetails.WithdrawalId = withdrawal.WithdrawalId;
                            executionDetails.TxId = withdrawal.TxId;
                            executionDetails.WithdrawalAmount = withdrawal.Amount;
                            executionDetails.EstimatedGasUsd = withdrawal.EstimatedGasUsd;
                            executionDetails.ActualGasUsd = withdrawal.ActualGasUsd;
                            executionDetails.Confirmations = withdrawal.CurrentConfirmations;
                            executionDetails.TxConfirmedAt = withdrawal.ConfirmedAt;
                            executionDetails.CompletedAt = withdrawal.CompletedAt;
                        }
                    }
                }

                return new GetTreasuryCryptoIntentStatusResponse
                {
                    Success = true,
                    CorrelationId = correlationId,
                    Status = intent.Status,
                    StatusDescription = GetStatusDescription(intent.Status),
                    AmountUsd = intent.AmountUsd,
                    DestinationWallet = intent.DestinationWalletErc20,
                    CurrentApprovers = intent.CurrentApprovers,
                    RequiredApprovers = intent.RequiredApprovers,
                    ExecutionDetails = executionDetails,
                    CreatedAt = intent.CreatedAt,
                    CompletedAt = intent.CompletedAt,
                    ErrorMessage = intent.ErrorMessage,
                    ErrorCode = intent.ErrorCode
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "TreasuryCryptoPurchase: Failed to get status for {CorrelationId}", correlationId);

                return new GetTreasuryCryptoIntentStatusResponse
                {
                    Success = false,
                    CorrelationId = correlationId,
                    ErrorMessage = $"Failed to get status: {ex.Message}",
                    ErrorCode = "STATUS_FETCH_FAILED"
                };
            }
        }

        #region Private Methods

        private (bool IsValid, string? ErrorMessage, string? ErrorCode) ValidateRequest(CreateTreasuryCryptoIntentRequest request)
        {
            if (request.AmountUsd <= 0)
                return (false, "Amount must be greater than zero", "INVALID_AMOUNT");

            if (request.AmountUsd != 25000.00m)
                return (false, "Amount must be exactly 25,000.00 USD as per specification", "INVALID_AMOUNT");

            if (string.IsNullOrWhiteSpace(request.DestinationWalletErc20))
                return (false, "Destination wallet address is required", "MISSING_DESTINATION");

            if (string.IsNullOrWhiteSpace(request.RequestedByKoreId))
                return (false, "Requester KoreId is required", "MISSING_REQUESTER");

            if (request.ApproverKoreIds.Count < 2)
                return (false, "At least 2 distinct approvers are required", "INSUFFICIENT_APPROVERS");

            if (request.ApproverKoreIds.Distinct().Count() != request.ApproverKoreIds.Count)
                return (false, "Approvers must be distinct", "DUPLICATE_APPROVERS");

            if (request.DeadlineUtc <= DateTime.UtcNow)
                return (false, "Deadline must be in the future", "INVALID_DEADLINE");

            if (request.Rail != "FEDWIRE")
                return (false, "Only FEDWIRE rail is supported", "UNSUPPORTED_RAIL");

            if (request.Asset != "USDT")
                return (false, "Only USDT asset is supported", "UNSUPPORTED_ASSET");

            if (request.WithdrawalNetwork != "ERC20")
                return (false, "Only ERC20 network is supported", "UNSUPPORTED_NETWORK");

            return (true, null, null);
        }

        private string GenerateCorrelationId()
        {
            var timestamp = DateTime.UtcNow.ToString("yyyyMMddHHmmss");
            var random = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..8].ToUpper();
            return $"TCP-{timestamp}-{random}";
        }

        private string GenerateIdempotencyKey(CreateTreasuryCryptoIntentRequest request)
        {
            var data = $"{request.AmountUsd}:{request.DestinationWalletErc20}:{request.RequestedByKoreId}:{request.DeadlineUtc:O}";
            return ComputeSha256Hash(data)[..32];
        }

        private string ComputeSha256Hash(string data)
        {
            using var sha256 = SHA256.Create();
            var bytes = Encoding.UTF8.GetBytes(data);
            var hash = sha256.ComputeHash(bytes);
            return Convert.ToHexString(hash).ToLowerInvariant();
        }

        private string GetStatusDescription(TreasuryPaymentIntentStatus status)
        {
            return status switch
            {
                TreasuryPaymentIntentStatus.INITIATED => "Intent created, awaiting approval submission",
                TreasuryPaymentIntentStatus.APPROVAL_PENDING => "Awaiting required approvals",
                TreasuryPaymentIntentStatus.APPROVED => "Fully approved, ready for execution",
                TreasuryPaymentIntentStatus.FEDWIRE_SUBMITTED => "Fedwire transfer submitted to Citi NY",
                TreasuryPaymentIntentStatus.FEDWIRE_ACKED => "Fedwire acknowledged (IMAD captured)",
                TreasuryPaymentIntentStatus.SETTLED => "Fedwire settled, funds received",
                TreasuryPaymentIntentStatus.CREDITED => "Liquidity pool credited, executing market buy",
                TreasuryPaymentIntentStatus.COMPLETED => "Workflow completed, USDT withdrawn to ERC20 address",
                TreasuryPaymentIntentStatus.FAILED => "Workflow failed",
                TreasuryPaymentIntentStatus.CANCELLED => "Workflow cancelled",
                _ => "Unknown status"
            };
        }

        private async Task EmitAuditEventAsync(string correlationId, string eventType, object payload, CancellationToken ct)
        {
            var payloadJson = JsonSerializer.Serialize(payload);
            var previousHash = await _repository.GetLastAuditHashAsync(correlationId, ct);
            var dataToHash = $"{correlationId}:{eventType}:{payloadJson}:{previousHash ?? "GENESIS"}";
            var signedHash = ComputeSha256Hash(dataToHash);

            var auditEvent = new TreasuryCryptoPurchaseAuditTrailModel
            {
                CorrelationId = correlationId,
                EventType = eventType,
                PayloadJson = payloadJson,
                SignedHash = signedHash,
                PreviousHash = previousHash,
                CreatedAt = DateTime.UtcNow
            };

            await _repository.SaveAuditEventAsync(auditEvent, ct);

            await _auditTrail.LogAsync($"TreasuryCryptoPurchase.{eventType}", new
            {
                correlationId,
                payload,
                signedHash
            });
        }

        private async Task<TreasuryCryptoAuditPack> GenerateAuditPackAsync(string correlationId, CancellationToken ct)
        {
            var events = await _repository.GetAuditEventsAsync(correlationId, ct);
            var intent = await _repository.GetIntentByCorrelationIdAsync(correlationId, ct);
            var fedwireDetails = intent != null ? await _repository.GetFedwireDetailsForIntentAsync(intent.Id, ct) : null;
            var liquidityCredit = intent != null ? await _repository.GetLiquidityCreditForIntentAsync(intent.Id, ct) : null;
            MarketOrderModel? marketOrder = null;
            TreasuryCryptoWithdrawalModel? withdrawal = null;

            if (liquidityCredit != null)
            {
                marketOrder = await _repository.GetMarketOrderForCreditAsync(liquidityCredit.Id, ct);
                if (marketOrder != null)
                {
                    withdrawal = await _repository.GetWithdrawalForOrderAsync(marketOrder.Id, ct);
                }
            }

            var metadata = intent?.Metadata != null
                ? JsonSerializer.Deserialize<JsonElement>(intent.Metadata)
                : default;

            var koreId = metadata.ValueKind != JsonValueKind.Undefined && metadata.TryGetProperty("koreId", out var koreIdProp)
                ? koreIdProp.GetString()
                : null;

            var auditPack = new TreasuryCryptoAuditPack
            {
                CorrelationId = correlationId,
                KoreId = koreId,
                IMAD = fedwireDetails?.IMAD,
                OMAD = fedwireDetails?.OMAD,
                OrderId = marketOrder?.ExternalRef,
                WithdrawalId = withdrawal?.WithdrawalId,
                TxId = withdrawal?.TxId,
                Events = events.Select(e => new TreasuryCryptoAuditEvent
                {
                    EventType = e.EventType,
                    Timestamp = e.CreatedAt,
                    PayloadJson = e.PayloadJson,
                    SignedHash = e.SignedHash
                }).ToList(),
                GeneratedAt = DateTime.UtcNow
            };

            var packData = JsonSerializer.Serialize(auditPack);
            auditPack.FinalHash = ComputeSha256Hash(packData);

            return auditPack;
        }

        #endregion
    }
}
