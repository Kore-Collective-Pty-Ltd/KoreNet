using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using Fabric.Data.Repositories;
using PaymentFinality.Module.Models;

namespace PaymentFinality.Module.Services
{
    /// <summary>
    /// Core implementation of Payment Finality Orchestration.
    /// 
    /// CEO-Level Truth: This is not a payments system. This is a financial truth enforcement system.
    /// Its job is not to move money. Its job is to prevent the company from lying to itself about money.
    /// 
    /// Hard Constraints:
    /// - Never mark a payment successful based on rail alone
    /// - Never allow silent suspense
    /// - Never rely on manual ops for finality
    /// - Never allow client balance changes without GL backing
    /// - Never allow GL without external settlement proof
    /// </summary>
    public class PaymentFinalityService : IPaymentFinalityService
    {
        private readonly FabricDbContext _dbContext;
        private readonly IPostingSentinelService _postingSentinel;
        private readonly IBookingClassificationService _bookingClassification;
        private readonly IReconciliationEngineService _reconciliationEngine;
        private readonly ILogger<PaymentFinalityService> _logger;
        // Optional so existing constructions still compile; a null lookup fails
        // CLOSED — no bank-evidence claim can ever be marked verified without it.
        private readonly IBankConfirmationLookup? _bankConfirmations;

        public PaymentFinalityService(
            FabricDbContext dbContext,
            IPostingSentinelService postingSentinel,
            IBookingClassificationService bookingClassification,
            IReconciliationEngineService reconciliationEngine,
            ILogger<PaymentFinalityService> logger,
            IBankConfirmationLookup? bankConfirmations = null)
        {
            _dbContext = dbContext;
            _postingSentinel = postingSentinel;
            _bookingClassification = bookingClassification;
            _reconciliationEngine = reconciliationEngine;
            _logger = logger;
            _bankConfirmations = bankConfirmations;
        }

        #region Payment Lifecycle

        public async Task<PaymentFinalityResult> InitiatePaymentAsync(InitiatePaymentRequest request, CancellationToken cancellationToken = default)
        {
            var correlationId = Guid.NewGuid();
            var koreId = request.KoreId ?? GenerateKoreId();
            var now = DateTime.UtcNow;

            _logger.LogInformation("Initiating payment {KoreId} with correlation {CorrelationId}", koreId, correlationId);

            // IDEMPOTENCY: a retried/callback-initiated request for an existing payment
            // identity must not create a second execution. Surface the existing state.
            var existing = await _dbContext.PaymentFinalities
                .AsNoTracking()
                .FirstOrDefaultAsync(p => p.KoreId == koreId, cancellationToken);
            if (existing != null)
            {
                _logger.LogWarning(
                    "InitiatePayment for {KoreId} deduplicated — payment already exists in state {State}",
                    koreId, existing.CurrentState);
                return new PaymentFinalityResult
                {
                    Success = true,
                    KoreId = koreId,
                    CurrentState = existing.CurrentState,
                    EconomicallyFinal = existing.EconomicallyFinal,
                    ErrorMessage = "idempotent-replay — payment identity already initiated; existing state returned, no second execution",
                    Timestamp = now
                };
            }

            var entity = new PaymentFinalityEntity
            {
                Id = Guid.NewGuid(),
                KoreId = koreId,
                CorrelationId = correlationId,
                UETR = request.UETR ?? Guid.NewGuid(),
                TRN = request.TRN,
                Rail = request.Rail,
                Amount = request.Amount,
                Currency = request.Currency,
                ValueDate = request.ValueDate ?? now.Date,
                SourceVaultId = request.SourceVaultId,
                TargetVaultId = request.TargetVaultId,
                SenderInstitution = request.SenderInstitution,
                ReceiverInstitution = request.ReceiverInstitution,
                BeneficiaryName = request.BeneficiaryName,
                BeneficiaryAccount = request.BeneficiaryAccount,
                BookingClass = request.BookingClass ?? BookingClassification.UNKNOWN,
                PostingGLAccount = request.PostingGLAccount,
                SubledgerTarget = request.SubledgerTarget,
                AssetClassification = request.AssetClassification,
                LegalOwnershipClass = request.LegalOwnershipClass,
                CurrentState = PaymentFinalityStates.INITIATED,
                EconomicallyFinal = false,
                CreatedAt = now,
                CreatedBy = request.CreatedBy ?? "SYSTEM",
                MetadataJson = request.Metadata != null ? JsonSerializer.Serialize(request.Metadata) : null
            };

            // Set SLA deadlines based on rail
            SetSlaDeadlines(entity, now);

            _dbContext.PaymentFinalities.Add(entity);

            // Record the initial transition
            var transition = CreateTransition(entity, null, PaymentFinalityStates.INITIATED, "Payment initiated", correlationId, request.CreatedBy);
            _dbContext.PaymentFinalityTransitions.Add(transition);

            await _dbContext.SaveChangesAsync(cancellationToken);

            _logger.LogInformation("Payment {KoreId} initiated successfully in state {State}", koreId, entity.CurrentState);

            return new PaymentFinalityResult
            {
                Success = true,
                KoreId = koreId,
                CurrentState = entity.CurrentState,
                EconomicallyFinal = false,
                TransitionId = transition.Id,
                Timestamp = now
            };
        }

        public async Task<PaymentFinalityStatus> GetFinalityStatusAsync(string koreId, CancellationToken cancellationToken = default)
        {
            var entity = await _dbContext.PaymentFinalities
                .AsNoTracking()
                .FirstOrDefaultAsync(p => p.KoreId == koreId, cancellationToken);

            if (entity == null)
            {
                throw new KeyNotFoundException($"Payment {koreId} not found");
            }

            return MapToFinalityStatus(entity);
        }

        public async Task<PaymentFinalityStatus> GetFinalityStatusByUetrAsync(Guid uetr, CancellationToken cancellationToken = default)
        {
            var entity = await _dbContext.PaymentFinalities
                .AsNoTracking()
                .FirstOrDefaultAsync(p => p.UETR == uetr, cancellationToken);

            if (entity == null)
            {
                throw new KeyNotFoundException($"Payment with UETR {uetr} not found");
            }

            return MapToFinalityStatus(entity);
        }

        public async Task<PaymentFinalityEntity?> GetPaymentFinalityAsync(string koreId, CancellationToken cancellationToken = default)
        {
            return await _dbContext.PaymentFinalities
                .AsNoTracking()
                .FirstOrDefaultAsync(p => p.KoreId == koreId, cancellationToken);
        }

        public async Task<IEnumerable<PaymentFinalityTransitionEntity>> GetTransitionHistoryAsync(string koreId, CancellationToken cancellationToken = default)
        {
            return await _dbContext.PaymentFinalityTransitions
                .AsNoTracking()
                .Where(t => t.KoreId == koreId)
                .OrderBy(t => t.TransitionedAt)
                .ToListAsync(cancellationToken);
        }

        #endregion

        #region State Transitions

        public async Task<PaymentFinalityResult> RecordInstructionAcceptedAsync(string koreId, InstructionAcceptedEvent eventData, CancellationToken cancellationToken = default)
        {
            return await TransitionStateAsync(
                koreId,
                PaymentFinalityStates.INITIATED,
                PaymentFinalityStates.INSTRUCTION_ACCEPTED,
                entity =>
                {
                    entity.ProcessorReference = eventData.ProcessorReference;
                    entity.InstructionAcceptedAt = eventData.AcceptedAt;
                },
                $"Instruction accepted by {eventData.ProcessorName}",
                eventData.Evidence,
                cancellationToken);
        }

        public async Task<PaymentFinalityResult> RecordInterbankSettlementAsync(string koreId, InterbankSettlementEvent eventData, CancellationToken cancellationToken = default)
        {
            // TRUTH CONTROL: interbank settlement is a bank-evidence claim. The event
            // must carry a reference to the underlying bank artifact, and the settled
            // flag may only be persisted when the captured bank confirmation
            // (inward-confirmations evidence) verifies this payment's UETR/amount/
            // currency. Caller-asserted claims are still recorded for audit, but are
            // stamped UNVERIFIED and never set InterbankSettled.
            var evidenceRef = ExtractEvidenceReference(eventData.Evidence)
                ?? FirstNonEmpty(eventData.SettlementReference, eventData.RawArtifactHash);

            if (string.IsNullOrWhiteSpace(evidenceRef))
            {
                _logger.LogWarning(
                    "Interbank settlement claim for {KoreId} rejected: no evidence reference supplied", koreId);
                return new PaymentFinalityResult
                {
                    Success = false,
                    KoreId = koreId,
                    ErrorMessage = "Interbank settlement claim requires an evidence reference " +
                                   "(EvidenceId/ConfirmationRef/BankReference/SettlementReference/artifact ref)",
                    ValidationErrors = new List<string> { "missing-evidence-reference" }
                };
            }

            var payment = await _dbContext.PaymentFinalities
                .AsNoTracking()
                .FirstOrDefaultAsync(p => p.KoreId == koreId, cancellationToken);

            var bankVerified = payment != null && await VerifyBankConfirmationAsync(payment, cancellationToken);

            var evidence = CopyEvidence(eventData.Evidence);
            evidence["evidenceRef"] = evidenceRef;
            evidence["evidenceVerification"] = bankVerified ? "VERIFIED" : "UNVERIFIED";
            evidence["evidenceStatus"] = bankVerified ? "BANK_CONFIRMED" : "CALLER_ASSERTED";

            return await TransitionStateAsync(
                koreId,
                PaymentFinalityStates.INSTRUCTION_ACCEPTED,
                PaymentFinalityStates.INTERBANK_SETTLED,
                entity =>
                {
                    entity.SettlementReference = eventData.SettlementReference;
                    entity.SettlementSystem = eventData.SettlementSystem;
                    entity.SettlementArtifactType = eventData.ArtifactType;
                    entity.InterbankSettledAt = bankVerified ? eventData.SettledAt : null;
                    entity.SettlementArtifactHash = eventData.RawArtifactHash?.Length > 64 ? eventData.RawArtifactHash[^64..] : eventData.RawArtifactHash;
                    // Fail-closed: only bank-verified evidence may assert settlement.
                    entity.InterbankSettled = bankVerified;
                },
                $"Interbank settlement {(bankVerified ? "confirmed" : "claimed — evidence UNVERIFIED")} via {eventData.SettlementSystem}",
                evidence,
                cancellationToken);
        }

        public async Task<PaymentFinalityResult> RecordNostroConfirmationAsync(string koreId, NostroConfirmationEvent eventData, CancellationToken cancellationToken = default)
        {
            // TRUTH CONTROL: nostro confirmation is external bank/statement evidence.
            // Same fail-closed contract as interbank settlement — an evidence
            // reference is mandatory, and NostroConfirmed is only persisted when the
            // bank-confirmation lookup verifies the payment identity. Unverified
            // claims are audited as CALLER_ASSERTED without setting the flag.
            var evidenceRef = ExtractEvidenceReference(eventData.Evidence)
                ?? FirstNonEmpty(eventData.StatementRef);

            if (string.IsNullOrWhiteSpace(evidenceRef))
            {
                _logger.LogWarning(
                    "Nostro confirmation claim for {KoreId} rejected: no evidence reference supplied", koreId);
                return new PaymentFinalityResult
                {
                    Success = false,
                    KoreId = koreId,
                    ErrorMessage = "Nostro confirmation claim requires an evidence reference " +
                                   "(EvidenceId/ConfirmationRef/BankReference/StatementRef)",
                    ValidationErrors = new List<string> { "missing-evidence-reference" }
                };
            }

            var payment = await _dbContext.PaymentFinalities
                .AsNoTracking()
                .FirstOrDefaultAsync(p => p.KoreId == koreId, cancellationToken);

            var bankVerified = payment != null && await VerifyBankConfirmationAsync(payment, cancellationToken);

            var evidence = CopyEvidence(eventData.Evidence);
            evidence["evidenceRef"] = evidenceRef;
            evidence["evidenceVerification"] = bankVerified ? "VERIFIED" : "UNVERIFIED";
            evidence["evidenceStatus"] = bankVerified ? "BANK_CONFIRMED" : "CALLER_ASSERTED";

            return await TransitionStateAsync(
                koreId,
                PaymentFinalityStates.INTERBANK_SETTLED,
                PaymentFinalityStates.NOSTRO_CONFIRMED,
                entity =>
                {
                    entity.NostroAccountRef = eventData.NostroAccountRef;
                    entity.NostroStatementRef = eventData.StatementRef;
                    entity.NostroConfirmedAt = bankVerified ? eventData.ConfirmedAt : null;
                    // Fail-closed: only bank-verified evidence may assert nostro confirmation.
                    entity.NostroConfirmed = bankVerified;
                },
                $"Nostro account {eventData.NostroAccountRef} {(bankVerified ? "confirmed" : "claimed — evidence UNVERIFIED")}",
                evidence,
                cancellationToken);
        }

        public async Task<PaymentFinalityResult> RecordTreasuryBookingAsync(string koreId, TreasuryBookingEvent eventData, CancellationToken cancellationToken = default)
        {
            return await TransitionStateAsync(
                koreId,
                PaymentFinalityStates.NOSTRO_CONFIRMED,
                PaymentFinalityStates.TREASURY_BOOKED,
                entity =>
                {
                    entity.BookingInstructionId = eventData.BookingInstructionId;
                    entity.BookingClass = eventData.BookingClass;
                    entity.PostingGLAccount = eventData.PostingGLAccount;
                    entity.TreasuryBookedAt = eventData.BookedAt;
                    entity.TreasuryBooked = true;
                },
                $"Treasury booking completed: {eventData.BookingClass}",
                eventData.Evidence,
                cancellationToken);
        }

        public async Task<PaymentFinalityResult> RecordGLPostingAsync(string koreId, GLPostingEvent eventData, CancellationToken cancellationToken = default)
        {
            return await TransitionStateAsync(
                koreId,
                PaymentFinalityStates.TREASURY_BOOKED,
                PaymentFinalityStates.GL_POSTED,
                entity =>
                {
                    entity.GLPostingRef = eventData.GLPostingRef;
                    entity.GLPostedAt = eventData.PostedAt;
                    entity.GLPosted = true;
                },
                $"GL posted to {eventData.GLAccount}",
                eventData.Evidence,
                cancellationToken);
        }

        public async Task<PaymentFinalityResult> RecordSubledgerPostingAsync(string koreId, SubledgerPostingEvent eventData, CancellationToken cancellationToken = default)
        {
            return await TransitionStateAsync(
                koreId,
                PaymentFinalityStates.GL_POSTED,
                PaymentFinalityStates.SUBLEDGER_POSTED,
                entity =>
                {
                    entity.SubledgerPostingRef = eventData.SubledgerPostingRef;
                    entity.SubledgerPostedAt = eventData.PostedAt;
                    entity.SubledgerPosted = true;
                },
                $"Sub-ledger posted to {eventData.SubledgerAccount}",
                eventData.Evidence,
                cancellationToken);
        }

        public async Task<PaymentFinalityResult> RecordReconciliationAsync(string koreId, ReconciliationEvent eventData, CancellationToken cancellationToken = default)
        {
            // Verify reconciliation conditions
            if (!eventData.NostroGLBalanced || !eventData.GLSubledgerBalanced)
            {
                return new PaymentFinalityResult
                {
                    Success = false,
                    KoreId = koreId,
                    ErrorMessage = "Reconciliation failed: balances do not match",
                    ValidationErrors = new List<string>
                    {
                        !eventData.NostroGLBalanced ? "Nostro != GL" : null,
                        !eventData.GLSubledgerBalanced ? "GL != Sum(Sub-ledgers)" : null
                    }.Where(e => e != null).ToList()!
                };
            }

            return await TransitionStateAsync(
                koreId,
                PaymentFinalityStates.SUBLEDGER_POSTED,
                PaymentFinalityStates.RECONCILED,
                entity =>
                {
                    entity.ReconciliationRecordId = eventData.ReconciliationRecordId;
                    entity.ReconciliationRef = eventData.ReconciliationRef;
                    entity.ReconciledAt = eventData.ReconciledAt;
                    entity.Reconciled = true;
                    entity.NostroGLBalanced = eventData.NostroGLBalanced;
                    entity.GLSubledgerBalanced = eventData.GLSubledgerBalanced;
                },
                "Reconciliation completed: all balances verified",
                eventData.Evidence,
                cancellationToken);
        }

        public async Task<PaymentFinalityResult> RecordEconomicFinalityAsync(string koreId, EconomicFinalityEvent eventData, CancellationToken cancellationToken = default)
        {
            // Verify ALL economic finality conditions
            var failedConditions = new List<string>();
            if (!eventData.ClientCanWithdraw) failedConditions.Add("Client cannot withdraw funds");
            if (!eventData.ClientCanPledge) failedConditions.Add("Client cannot pledge/collateralize");
            if (!eventData.FundsVisibleInPortal) failedConditions.Add("Funds not visible in client portal");
            if (!eventData.FundsNotReversible) failedConditions.Add("Funds are still reversible");
            if (!eventData.LegalOwnershipEstablished) failedConditions.Add("Legal ownership not established");

            if (failedConditions.Any())
            {
                _logger.LogWarning("Economic finality check failed for {KoreId}: {Conditions}", koreId, string.Join(", ", failedConditions));
                return new PaymentFinalityResult
                {
                    Success = false,
                    KoreId = koreId,
                    ErrorMessage = "Economic finality conditions not met",
                    ValidationErrors = failedConditions
                };
            }

            // TRUTH CONTROL: the five economic-finality booleans are caller-asserted.
            // Check whether the bank-confirmation evidence store independently
            // verifies this payment; the persisted record must say so either way.
            var payment = await _dbContext.PaymentFinalities
                .AsNoTracking()
                .FirstOrDefaultAsync(p => p.KoreId == koreId, cancellationToken);
            var bankVerified = payment != null && await VerifyBankConfirmationAsync(payment, cancellationToken);

            // TRUTH CONTROL: economic finality is the completion claim — issue the
            // decision record authorising it, carried in the transition evidence.
            var finalityDecision = Common.Fabric.SettlementTruth.PaymentTruthControls.AcceptForPurpose(
                scope: "EconomicFinality",
                evidenceRef: eventData.LegalOwnershipRef ?? koreId,
                decider: "PAYMENT_FINALITY_ENGINE",
                reason: "All economic-finality conditions verified: withdraw, pledge, portal-visible, non-reversible, legal ownership.",
                nextAuthorisedAction: "RELEASE_FUNDS_TO_CLIENT");

            var evidence = CopyEvidence(eventData.Evidence);
            evidence["decisionRecordId"] = finalityDecision.DecisionRecordId;
            evidence["decision"] = finalityDecision.Decision.ToString();
            evidence["decisionScope"] = finalityDecision.Scope;
            evidence["ruleId"] = finalityDecision.RuleId;
            evidence["ruleVersion"] = finalityDecision.RuleVersion;
            // Caller-asserted unless the verification port confirms bank evidence.
            evidence["evidenceVerification"] = bankVerified ? "VERIFIED" : "UNVERIFIED";
            evidence["evidenceStatus"] = bankVerified ? "BANK_CONFIRMED" : "CALLER_ASSERTED";

            return await TransitionStateAsync(
                koreId,
                PaymentFinalityStates.RECONCILED,
                PaymentFinalityStates.ECONOMICALLY_FINAL,
                entity =>
                {
                    entity.EconomicallyFinalAt = eventData.FinalAt;
                    entity.EconomicallyFinal = true;
                    entity.ClientCanWithdraw = eventData.ClientCanWithdraw;
                    entity.ClientCanPledge = eventData.ClientCanPledge;
                    entity.FundsVisibleInPortal = eventData.FundsVisibleInPortal;
                    entity.FundsNotReversible = eventData.FundsNotReversible;
                    entity.LegalOwnershipEstablished = eventData.LegalOwnershipEstablished;
                    entity.LegalOwnershipRef = eventData.LegalOwnershipRef;
                },
                "ECONOMICALLY FINAL: Money is real. Client can withdraw, pledge, and legally owns the funds.",
                evidence,
                cancellationToken);
        }

        #endregion

        #region Booking Instructions

        public async Task<BookingInstructionEntity> CreateBookingInstructionAsync(CreateBookingInstructionRequest request, CancellationToken cancellationToken = default)
        {
            var now = DateTime.UtcNow;
            var correlationId = Guid.NewGuid();

            // Validate booking class - no silent suspense allowed
            if (request.BookingClass == BookingClassification.UNKNOWN)
            {
                _logger.LogWarning("Booking instruction for {KoreId} has UNKNOWN classification - requires human review", request.KoreId);
            }

            var entity = new BookingInstructionEntity
            {
                Id = Guid.NewGuid(),
                PaymentFinalityId = request.PaymentFinalityId,
                KoreId = request.KoreId,
                CorrelationId = correlationId,
                PostingGLAccount = request.PostingGLAccount,
                SubledgerTarget = request.SubledgerTarget,
                AssetClassification = request.AssetClassification,
                LegalOwnershipClass = request.LegalOwnershipClass,
                ComplianceState = request.ComplianceState,
                BookingClass = request.BookingClass,
                Amount = request.Amount,
                Currency = request.Currency,
                ValueDate = request.ValueDate ?? now.Date,
                OriginatorName = request.OriginatorName,
                OriginatorAccount = request.OriginatorAccount,
                BeneficiaryName = request.BeneficiaryName,
                BeneficiaryAccount = request.BeneficiaryAccount,
                Source = request.Source,
                SourceReference = request.SourceReference,
                Status = BookingInstructionStatus.PENDING,
                RequiresHumanReview = request.BookingClass == BookingClassification.UNKNOWN,
                CreatedAt = now,
                CreatedBy = request.CreatedBy ?? "SYSTEM"
            };

            _dbContext.BookingInstructions.Add(entity);
            await _dbContext.SaveChangesAsync(cancellationToken);

            _logger.LogInformation("Created booking instruction {Id} for payment {KoreId}", entity.Id, request.KoreId);

            return entity;
        }

        public async Task<BookingValidationResult> ValidateBookingInstructionAsync(Guid bookingInstructionId, CancellationToken cancellationToken = default)
        {
            var instruction = await _dbContext.BookingInstructions
                .FirstOrDefaultAsync(b => b.Id == bookingInstructionId, cancellationToken);

            if (instruction == null)
            {
                return new BookingValidationResult
                {
                    IsValid = false,
                    Errors = new List<string> { "Booking instruction not found" }
                };
            }

            var errors = new List<string>();
            var warnings = new List<string>();

            // Validate required fields
            if (string.IsNullOrEmpty(instruction.PostingGLAccount))
                errors.Add("Posting GL account is required");
            if (string.IsNullOrEmpty(instruction.SubledgerTarget))
                errors.Add("Sub-ledger target is required");
            if (string.IsNullOrEmpty(instruction.AssetClassification))
                errors.Add("Asset classification is required");
            if (string.IsNullOrEmpty(instruction.LegalOwnershipClass))
                errors.Add("Legal ownership class is required");

            // Validate booking class
            if (instruction.BookingClass == BookingClassification.UNKNOWN)
            {
                errors.Add("Booking class is UNKNOWN - requires human review");
            }

            // Validate compliance state
            if (instruction.ComplianceState != ComplianceStates.CLEARED)
            {
                warnings.Add($"Compliance state is {instruction.ComplianceState}, not CLEARED");
            }

            var isValid = !errors.Any();

            if (isValid)
            {
                instruction.Status = BookingInstructionStatus.VALIDATED;
                instruction.ValidatedAt = DateTime.UtcNow;
                await _dbContext.SaveChangesAsync(cancellationToken);
            }

            return new BookingValidationResult
            {
                IsValid = isValid,
                Errors = errors,
                Warnings = warnings,
                ValidatedAt = DateTime.UtcNow
            };
        }

        public async Task<BookingInstructionEntity> ApproveBookingInstructionAsync(Guid bookingInstructionId, string approvedBy, CancellationToken cancellationToken = default)
        {
            var instruction = await _dbContext.BookingInstructions
                .FirstOrDefaultAsync(b => b.Id == bookingInstructionId, cancellationToken)
                ?? throw new KeyNotFoundException($"Booking instruction {bookingInstructionId} not found");

            if (instruction.Status != BookingInstructionStatus.VALIDATED)
            {
                throw new InvalidOperationException($"Booking instruction must be VALIDATED before approval. Current status: {instruction.Status}");
            }

            instruction.Status = BookingInstructionStatus.APPROVED;
            instruction.ApprovedAt = DateTime.UtcNow;
            instruction.ApprovedBy = approvedBy;
            instruction.UpdatedAt = DateTime.UtcNow;
            instruction.UpdatedBy = approvedBy;

            await _dbContext.SaveChangesAsync(cancellationToken);

            _logger.LogInformation("Booking instruction {Id} approved by {ApprovedBy}", bookingInstructionId, approvedBy);

            return instruction;
        }

        public async Task<BookingExecutionResult> ExecuteBookingInstructionAsync(Guid bookingInstructionId, CancellationToken cancellationToken = default)
        {
            var instruction = await _dbContext.BookingInstructions
                .FirstOrDefaultAsync(b => b.Id == bookingInstructionId, cancellationToken)
                ?? throw new KeyNotFoundException($"Booking instruction {bookingInstructionId} not found");

            if (instruction.Status != BookingInstructionStatus.APPROVED)
            {
                return new BookingExecutionResult
                {
                    Success = false,
                    ErrorMessage = $"Booking instruction must be APPROVED before execution. Current status: {instruction.Status}"
                };
            }

            var now = DateTime.UtcNow;

            // TRUTH CONTROL: this method previously fabricated GL/sub-ledger posting
            // references (GL-…/SL-… strings) and marked the instruction EXECUTED without
            // any posting having occurred — a DestinationPosting claim with no evidence.
            // No GL/sub-ledger posting executor is injected into this service. Under the
            // settlement-truth contract the claim fails closed: the instruction remains
            // APPROVED and the missing dependency is reported truthfully.
            var postingDecision = Common.Fabric.SettlementTruth.PaymentTruthControls.EvaluateCompletionClaim(
                scope: nameof(Common.Fabric.SettlementTruth.SettlementFactKind.DestinationPosting),
                paymentIdentity: instruction.KoreId,
                evidenceRef: string.Empty,
                decider: "PAYMENT_FINALITY_BOOKING",
                suppliedDecision: null);

            if (!Common.Fabric.SettlementTruth.PaymentTruthControls.IsAuthoritativeFor(
                    postingDecision, nameof(Common.Fabric.SettlementTruth.SettlementFactKind.DestinationPosting)))
            {
                _logger.LogWarning(
                    "Booking instruction {Id} for {KoreId} NOT executed: {Reason}",
                    bookingInstructionId, instruction.KoreId, postingDecision.Reason);

                return new BookingExecutionResult
                {
                    Success = false,
                    ErrorMessage = $"blocked: gl-posting-executor — booking instruction is APPROVED but no GL/sub-ledger posting channel is wired; " +
                                   $"fabricated posting references were refused. Decision {postingDecision.DecisionRecordId} ({postingDecision.Decision})."
                };
            }

            // Unreachable until a real GL/sub-ledger posting executor is wired and can
            // produce the evidence an AcceptForPurpose decision record requires.
            throw new InvalidOperationException(
                "blocked: gl-posting-executor — authorised posting path reached with no executor wired.");
        }

        #endregion

        #region Reconciliation

        public async Task<ReconciliationRecordEntity> PerformReconciliationAsync(string koreId, CancellationToken cancellationToken = default)
        {
            return await _reconciliationEngine.PerformFullChainReconciliationAsync(koreId, cancellationToken);
        }

        public async Task<IEnumerable<ReconciliationRecordEntity>> GetReconciliationRecordsAsync(string koreId, CancellationToken cancellationToken = default)
        {
            return await _dbContext.FinalityReconciliationRecords
                .AsNoTracking()
                .Where(r => r.KoreId == koreId)
                .OrderByDescending(r => r.CreatedAt)
                .ToListAsync(cancellationToken);
        }

        public async Task<IEnumerable<ReconciliationRecordEntity>> GetReconciliationExceptionsAsync(int limit = 100, CancellationToken cancellationToken = default)
        {
            return await _dbContext.FinalityReconciliationRecords
                .AsNoTracking()
                .Where(r => r.HasMismatch && !r.Resolved)
                .OrderByDescending(r => r.CreatedAt)
                .Take(limit)
                .ToListAsync(cancellationToken);
        }

        #endregion

        #region Economic Finality Gate

        public async Task<EconomicFinalityCheckResult> CheckEconomicFinalityConditionsAsync(string koreId, CancellationToken cancellationToken = default)
        {
            var entity = await _dbContext.PaymentFinalities
                .AsNoTracking()
                .FirstOrDefaultAsync(p => p.KoreId == koreId, cancellationToken)
                ?? throw new KeyNotFoundException($"Payment {koreId} not found");

            var failedConditions = new List<string>();

            // Check all economic finality conditions
            var clientCanWithdraw = entity.GLPosted && entity.SubledgerPosted && entity.Reconciled;
            var clientCanPledge = entity.GLPosted && entity.SubledgerPosted && entity.Reconciled;
            var fundsVisibleInPortal = entity.SubledgerPosted;
            var fundsNotReversible = entity.InterbankSettled && entity.NostroConfirmed;
            var legalOwnershipEstablished = !string.IsNullOrEmpty(entity.LegalOwnershipRef);

            if (!clientCanWithdraw) failedConditions.Add("Client cannot withdraw: GL/Sub-ledger not posted or not reconciled");
            if (!clientCanPledge) failedConditions.Add("Client cannot pledge: GL/Sub-ledger not posted or not reconciled");
            if (!fundsVisibleInPortal) failedConditions.Add("Funds not visible: Sub-ledger not posted");
            if (!fundsNotReversible) failedConditions.Add("Funds reversible: Interbank settlement or nostro not confirmed");
            if (!legalOwnershipEstablished) failedConditions.Add("Legal ownership not established");

            return new EconomicFinalityCheckResult
            {
                AllConditionsMet = !failedConditions.Any(),
                ClientCanWithdraw = clientCanWithdraw,
                ClientCanPledge = clientCanPledge,
                FundsVisibleInPortal = fundsVisibleInPortal,
                FundsNotReversible = fundsNotReversible,
                LegalOwnershipEstablished = legalOwnershipEstablished,
                FailedConditions = failedConditions,
                CheckedAt = DateTime.UtcNow
            };
        }

        public async Task<PaymentFinalityResult> EstablishLegalOwnershipAsync(string koreId, LegalOwnershipEvent eventData, CancellationToken cancellationToken = default)
        {
            var entity = await _dbContext.PaymentFinalities
                .FirstOrDefaultAsync(p => p.KoreId == koreId, cancellationToken)
                ?? throw new KeyNotFoundException($"Payment {koreId} not found");

            entity.LegalOwnershipClass = eventData.LegalOwnershipClass;
            entity.LegalOwnershipRef = eventData.OwnershipRef;
            entity.LegalOwnershipEstablished = true;
            entity.LegalOwnershipEstablishedAt = eventData.EstablishedAt;
            entity.UpdatedAt = DateTime.UtcNow;

            await _dbContext.SaveChangesAsync(cancellationToken);

            _logger.LogInformation("Legal ownership established for {KoreId}: {OwnershipClass}", koreId, eventData.LegalOwnershipClass);

            return new PaymentFinalityResult
            {
                Success = true,
                KoreId = koreId,
                CurrentState = entity.CurrentState,
                EconomicallyFinal = entity.EconomicallyFinal,
                Timestamp = DateTime.UtcNow
            };
        }

        #endregion

        #region Queries

        public async Task<IEnumerable<PaymentFinalityEntity>> GetPaymentsByStateAsync(string state, int limit = 100, CancellationToken cancellationToken = default)
        {
            return await _dbContext.PaymentFinalities
                .AsNoTracking()
                .Where(p => p.CurrentState == state)
                .OrderByDescending(p => p.CreatedAt)
                .Take(limit)
                .ToListAsync(cancellationToken);
        }

        public async Task<IEnumerable<PaymentFinalityEntity>> GetPendingPaymentsAsync(int limit = 100, CancellationToken cancellationToken = default)
        {
            return await _dbContext.PaymentFinalities
                .AsNoTracking()
                .Where(p => !p.EconomicallyFinal)
                .OrderByDescending(p => p.CreatedAt)
                .Take(limit)
                .ToListAsync(cancellationToken);
        }

        public async Task<IEnumerable<PaymentFinalityEntity>> GetSlaBreachedPaymentsAsync(int limit = 100, CancellationToken cancellationToken = default)
        {
            return await _dbContext.PaymentFinalities
                .AsNoTracking()
                .Where(p => p.SlaBreached)
                .OrderByDescending(p => p.CreatedAt)
                .Take(limit)
                .ToListAsync(cancellationToken);
        }

        #endregion

        #region Private Methods

        /// <summary>
        /// Evidence-dictionary keys recognised as pointers to underlying bank or
        /// settlement artefacts. Matched case-insensitively.
        /// </summary>
        private static readonly HashSet<string> EvidenceReferenceKeys = new(StringComparer.OrdinalIgnoreCase)
        {
            "evidenceid", "confirmationref", "bankreference", "bankref", "statementref",
            "settlementreference", "artifactref", "imad", "omad", "chipsref", "uetr", "trn"
        };

        /// <summary>Extracts an evidence reference from an event evidence dictionary, if present.</summary>
        private static string? ExtractEvidenceReference(Dictionary<string, object>? evidence)
        {
            if (evidence == null)
            {
                return null;
            }

            foreach (var pair in evidence)
            {
                if (!EvidenceReferenceKeys.Contains(pair.Key) || pair.Value == null)
                {
                    continue;
                }

                var value = pair.Value.ToString();
                if (!string.IsNullOrWhiteSpace(value))
                {
                    return value;
                }
            }

            return null;
        }

        private static string? FirstNonEmpty(params string?[] values)
            => values.FirstOrDefault(v => !string.IsNullOrWhiteSpace(v));

        private static Dictionary<string, object> CopyEvidence(Dictionary<string, object>? evidence)
            => evidence != null
                ? new Dictionary<string, object>(evidence)
                : new Dictionary<string, object>();

        /// <summary>
        /// Verifies a payment's bank evidence via <see cref="IBankConfirmationLookup"/>.
        /// Fails CLOSED: no verification port, no UETR, or a lookup failure all
        /// resolve to unverified — never to confirmed.
        /// </summary>
        private async Task<bool> VerifyBankConfirmationAsync(PaymentFinalityEntity payment, CancellationToken cancellationToken)
        {
            if (_bankConfirmations == null || payment.UETR == null)
            {
                return false;
            }

            try
            {
                return await _bankConfirmations.HasConfirmationAsync(
                    payment.UETR.Value.ToString("D"),
                    payment.Amount,
                    payment.Currency,
                    cancellationToken);
            }
            catch (Exception ex)
            {
                _logger.LogWarning(ex,
                    "Bank confirmation lookup failed for {KoreId} (UETR {Uetr}); claim recorded as unverified",
                    payment.KoreId, payment.UETR);
                return false;
            }
        }

        private async Task<PaymentFinalityResult> TransitionStateAsync(
            string koreId,
            string expectedFromState,
            string toState,
            Action<PaymentFinalityEntity> updateEntity,
            string transitionReason,
            Dictionary<string, object>? evidence,
            CancellationToken cancellationToken)
        {
            var entity = await _dbContext.PaymentFinalities
                .FirstOrDefaultAsync(p => p.KoreId == koreId, cancellationToken);

            if (entity == null)
            {
                return new PaymentFinalityResult
                {
                    Success = false,
                    KoreId = koreId,
                    ErrorMessage = $"Payment {koreId} not found"
                };
            }

            // IDEMPOTENCY: a retried/callback re-delivery of an already-recorded fact is
            // not a second execution. If the entity is already in the target state,
            // acknowledge the replay instead of erroring.
            if (entity.CurrentState == toState)
            {
                _logger.LogInformation(
                    "Idempotent replay for {KoreId}: already in state {State}; no re-execution",
                    koreId, toState);
                return new PaymentFinalityResult
                {
                    Success = true,
                    KoreId = koreId,
                    CurrentState = entity.CurrentState,
                    EconomicallyFinal = entity.EconomicallyFinal,
                    ErrorMessage = "idempotent-replay — fact already recorded; no state change",
                    Timestamp = DateTime.UtcNow
                };
            }

            // Validate state transition
            if (entity.CurrentState != expectedFromState)
            {
                return new PaymentFinalityResult
                {
                    Success = false,
                    KoreId = koreId,
                    CurrentState = entity.CurrentState,
                    ErrorMessage = $"Invalid state transition. Expected {expectedFromState}, but current state is {entity.CurrentState}"
                };
            }

            if (!PaymentFinalityStates.CanTransition(entity.CurrentState, toState))
            {
                return new PaymentFinalityResult
                {
                    Success = false,
                    KoreId = koreId,
                    CurrentState = entity.CurrentState,
                    ErrorMessage = $"Cannot transition from {entity.CurrentState} to {toState}. No skipping states allowed."
                };
            }

            var previousState = entity.CurrentState;
            var now = DateTime.UtcNow;

            // Update entity
            entity.CurrentState = toState;
            entity.UpdatedAt = now;
            updateEntity(entity);

            // Create transition record
            var transition = CreateTransition(entity, previousState, toState, transitionReason, entity.CorrelationId, null, evidence);
            _dbContext.PaymentFinalityTransitions.Add(transition);

            await _dbContext.SaveChangesAsync(cancellationToken);

            _logger.LogInformation("Payment {KoreId} transitioned from {FromState} to {ToState}: {Reason}",
                koreId, previousState, toState, transitionReason);

            return new PaymentFinalityResult
            {
                Success = true,
                KoreId = koreId,
                CurrentState = toState,
                PreviousState = previousState,
                EconomicallyFinal = entity.EconomicallyFinal,
                TransitionId = transition.Id,
                Timestamp = now
            };
        }

        private PaymentFinalityTransitionEntity CreateTransition(
            PaymentFinalityEntity entity,
            string? fromState,
            string toState,
            string reason,
            Guid correlationId,
            string? triggeredBy,
            Dictionary<string, object>? evidence = null)
        {
            var now = DateTime.UtcNow;
            var transition = new PaymentFinalityTransitionEntity
            {
                Id = Guid.NewGuid(),
                PaymentFinalityId = entity.Id,
                KoreId = entity.KoreId,
                CorrelationId = correlationId,
                FromState = fromState ?? "NONE",
                ToState = toState,
                TransitionReason = reason,
                TransitionedAt = now,
                TriggeredBy = triggeredBy ?? "SYSTEM",
                EvidenceJson = evidence != null ? JsonSerializer.Serialize(evidence) : null,
                CreatedAt = now
            };

            // Generate audit hash
            var hashInput = $"{transition.Id}|{transition.KoreId}|{transition.FromState}|{transition.ToState}|{transition.TransitionedAt:O}";
            using var sha256 = SHA256.Create();
            var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(hashInput));
            transition.AuditHash = Convert.ToHexString(hashBytes);

            return transition;
        }

        private void SetSlaDeadlines(PaymentFinalityEntity entity, DateTime now)
        {
            // Set SLA deadlines based on rail type
            var interbankSlaMinutes = entity.Rail switch
            {
                PaymentRails.SWIFT => 120,
                PaymentRails.FEDWIRE => 30,
                PaymentRails.CHIPS => 60,
                PaymentRails.SEPA => 60,
                PaymentRails.TARGET2 => 30,
                _ => 120
            };

            entity.InterbankSlaDeadline = now.AddMinutes(interbankSlaMinutes);
            entity.GLPostingSlaDeadline = now.AddMinutes(interbankSlaMinutes + 60);
            entity.SubledgerSlaDeadline = now.AddMinutes(interbankSlaMinutes + 90);
            entity.ReconciliationSlaDeadline = now.AddMinutes(interbankSlaMinutes + 120);
        }

        private PaymentFinalityStatus MapToFinalityStatus(PaymentFinalityEntity entity)
        {
            var now = DateTime.UtcNow;
            return new PaymentFinalityStatus
            {
                KoreId = entity.KoreId,
                UETR = entity.UETR,
                TRN = entity.TRN,
                Rail = entity.Rail,
                Amount = entity.Amount,
                Currency = entity.Currency,
                CurrentState = entity.CurrentState,
                RailSettlementStatus = new SettlementStatus
                {
                    Settled = entity.InterbankSettled,
                    SettledAt = entity.InterbankSettledAt,
                    SettlementReference = entity.SettlementReference,
                    SettlementSystem = entity.SettlementSystem,
                    ArtifactType = entity.SettlementArtifactType,
                    NostroConfirmed = entity.NostroConfirmed,
                    NostroConfirmedAt = entity.NostroConfirmedAt,
                    NostroAccountRef = entity.NostroAccountRef
                },
                GLPostingStatus = new PostingStatus
                {
                    Posted = entity.GLPosted,
                    PostedAt = entity.GLPostedAt,
                    PostingReference = entity.GLPostingRef,
                    Account = entity.PostingGLAccount,
                    Amount = entity.Amount,
                    Currency = entity.Currency
                },
                SubledgerPostingStatus = new PostingStatus
                {
                    Posted = entity.SubledgerPosted,
                    PostedAt = entity.SubledgerPostedAt,
                    PostingReference = entity.SubledgerPostingRef,
                    Account = entity.SubledgerTarget,
                    Amount = entity.Amount,
                    Currency = entity.Currency
                },
                ReconciliationState = new ReconciliationState
                {
                    Reconciled = entity.Reconciled,
                    ReconciledAt = entity.ReconciledAt,
                    ReconciliationRef = entity.ReconciliationRef,
                    NostroGLBalanced = entity.NostroGLBalanced,
                    GLSubledgerBalanced = entity.GLSubledgerBalanced
                },
                EconomicallyFinal = entity.EconomicallyFinal,
                LegalOwnershipState = new LegalOwnershipState
                {
                    Established = entity.LegalOwnershipEstablished,
                    EstablishedAt = entity.LegalOwnershipEstablishedAt,
                    OwnershipClass = entity.LegalOwnershipClass,
                    OwnershipRef = entity.LegalOwnershipRef
                },
                BookingClass = entity.BookingClass,
                SlaStatus = new SlaStatus
                {
                    Breached = entity.SlaBreached,
                    BreachType = entity.SlaBreachType,
                    BreachedAt = entity.SlaBreachedAt,
                    EscalationLevel = entity.EscalationLevel,
                    InterbankDeadline = entity.InterbankSlaDeadline,
                    GLPostingDeadline = entity.GLPostingSlaDeadline,
                    SubledgerDeadline = entity.SubledgerSlaDeadline,
                    ReconciliationDeadline = entity.ReconciliationSlaDeadline
                },
                StatusAt = now
            };
        }

        private static string GenerateKoreId()
        {
            return $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Guid.NewGuid().ToString("N")[..12].ToUpperInvariant()}";
        }

        #endregion
    }
}
