using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Common.Fabric.Messaging;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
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
        /// <summary>Topic where payment termination events are published.</summary>
        private const string SettlementEventsTopic = "settlement-events";

        private readonly PaymentFinalityDbContext _dbContext;
        private readonly FabricDbContext _fabricDbContext;
        private readonly IBookingClassificationService _bookingClassification;
        private readonly IReconciliationEngineService _reconciliationEngine;
        private readonly IMessageBus _messageBus;
        private readonly ILogger<PaymentFinalityService> _logger;

        public PaymentFinalityService(
            PaymentFinalityDbContext dbContext,
            FabricDbContext fabricDbContext,
            IBookingClassificationService bookingClassification,
            IReconciliationEngineService reconciliationEngine,
            IMessageBus messageBus,
            ILogger<PaymentFinalityService> logger)
        {
            _dbContext = dbContext;
            _fabricDbContext = fabricDbContext;
            _bookingClassification = bookingClassification;
            _reconciliationEngine = reconciliationEngine;
            _messageBus = messageBus;
            _logger = logger;
        }

        #region Payment Lifecycle

        public async Task<PaymentFinalityResult> InitiatePaymentAsync(InitiatePaymentRequest request, CancellationToken cancellationToken = default)
        {
            var correlationId = Guid.NewGuid();
            var koreId = request.KoreId ?? GenerateKoreId();
            var now = DateTime.UtcNow;

            _logger.LogInformation("Initiating payment {KoreId} with correlation {CorrelationId}", koreId, correlationId);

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
            return await TransitionStateAsync(
                koreId,
                PaymentFinalityStates.INSTRUCTION_ACCEPTED,
                PaymentFinalityStates.INTERBANK_SETTLED,
                entity =>
                {
                    entity.SettlementReference = eventData.SettlementReference;
                    entity.SettlementSystem = eventData.SettlementSystem;
                    entity.SettlementArtifactType = eventData.ArtifactType;
                    entity.InterbankSettledAt = eventData.SettledAt;
                    entity.SettlementArtifactHash = eventData.RawArtifactHash?.Length > 64 ? eventData.RawArtifactHash[^64..] : eventData.RawArtifactHash;
                    entity.InterbankSettled = true;
                },
                $"Interbank settlement confirmed via {eventData.SettlementSystem}",
                eventData.Evidence,
                cancellationToken);
        }

        public async Task<PaymentFinalityResult> RecordNostroConfirmationAsync(string koreId, NostroConfirmationEvent eventData, CancellationToken cancellationToken = default)
        {
            return await TransitionStateAsync(
                koreId,
                PaymentFinalityStates.INTERBANK_SETTLED,
                PaymentFinalityStates.NOSTRO_CONFIRMED,
                entity =>
                {
                    entity.NostroAccountRef = eventData.NostroAccountRef;
                    entity.NostroStatementRef = eventData.StatementRef;
                    entity.NostroConfirmedAt = eventData.ConfirmedAt;
                    entity.NostroConfirmed = true;
                },
                $"Nostro account {eventData.NostroAccountRef} confirmed",
                eventData.Evidence,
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
            // gl_posted asserts the payment hit the general ledger. As with
            // BankBridgeController.ForcePosting, refuse (fail closed) when the
            // posting carries no bank-side evidence reference - posting to the
            // GL on our say-so alone is the defect the GL-posting guard stops.
            var evidenceRef = eventData?.Evidence;
            if (evidenceRef is null || evidenceRef.Count == 0)
            {
                _logger.LogWarning(
                    "GL posting refused for {KoreId}: no bank evidence reference supplied",
                    koreId);
                return new PaymentFinalityResult
                {
                    Success = false,
                    KoreId = koreId,
                    ErrorMessage = "GL posting refused: no bank evidence reference (evidenceRef) on the posting event",
                    ValidationErrors = new List<string> { "GL_POSTING_REQUIRES_BANK_EVIDENCE" }
                };
            }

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
                eventData.Evidence,
                cancellationToken);
        }

        public async Task<PaymentTerminationResult> TerminatePaymentAsync(string koreId, TerminatePaymentRequest request, CancellationToken cancellationToken = default)
        {
            // Termination is only the honest recording of non-settlement.
            // It never fabricates settlement, and it is fail-closed: when the
            // evidence is ambiguous, refuse.

            if (!TerminalOutcomes.IsValid(request.TerminalOutcome))
            {
                return new PaymentTerminationResult
                {
                    Success = false,
                    KoreId = koreId,
                    RefusalCode = "INVALID_OUTCOME",
                    ErrorMessage = $"Unknown terminal outcome '{request.TerminalOutcome}'. Valid outcomes: {string.Join(", ", TerminalOutcomes.All)}"
                };
            }

            if (string.IsNullOrWhiteSpace(request.EvidenceRef))
            {
                return new PaymentTerminationResult
                {
                    Success = false,
                    KoreId = koreId,
                    RefusalCode = "EVIDENCE_REQUIRED",
                    ErrorMessage = "evidenceRef is required: termination without evidence is refused"
                };
            }

            var entity = await _dbContext.PaymentFinalities
                .FirstOrDefaultAsync(p => p.KoreId == koreId, cancellationToken);

            if (entity == null)
            {
                return new PaymentTerminationResult
                {
                    Success = false,
                    KoreId = koreId,
                    RefusalCode = "NOT_FOUND",
                    ErrorMessage = $"Payment {koreId} not found"
                };
            }

            // Precondition 1: only pre-dispatch / pre-settlement rows may terminate.
            if (entity.CurrentState != PaymentFinalityStates.INITIATED &&
                entity.CurrentState != PaymentFinalityStates.INSTRUCTION_ACCEPTED)
            {
                return new PaymentTerminationResult
                {
                    Success = false,
                    KoreId = koreId,
                    CurrentState = entity.CurrentState,
                    RefusalCode = "INVALID_STATE",
                    ErrorMessage = $"Cannot terminate from state {entity.CurrentState}. Termination is only permitted from INITIATED or INSTRUCTION_ACCEPTED."
                };
            }

            if (entity.InterbankSettled)
            {
                return new PaymentTerminationResult
                {
                    Success = false,
                    KoreId = koreId,
                    CurrentState = entity.CurrentState,
                    RefusalCode = "INVALID_STATE",
                    ErrorMessage = "Cannot terminate: interbank settlement is already recorded. Termination never rewrites settlement truth."
                };
            }

            // Precondition 3: hard-refuse when any evidence indicates live
            // bank-side processing. Conservative: if in doubt, refuse.
            var liveSignals = await DetectLiveBankProcessingSignalsAsync(entity, cancellationToken);
            if (liveSignals.Count > 0)
            {
                _logger.LogWarning(
                    "Termination refused for {KoreId}: live bank-side processing signals detected: {Signals}",
                    koreId, string.Join("; ", liveSignals));
                return new PaymentTerminationResult
                {
                    Success = false,
                    KoreId = koreId,
                    CurrentState = entity.CurrentState,
                    RefusalCode = "LIVE_BANK_PROCESSING",
                    ErrorMessage = "Termination refused: evidence indicates live bank-side processing. If in doubt, refuse.",
                    LiveProcessingSignals = liveSignals,
                    ValidationErrors = liveSignals
                };
            }

            var terminalState = TerminalOutcomes.ToTerminalState(request.TerminalOutcome);
            var previousState = entity.CurrentState;
            var now = DateTime.UtcNow;
            var terminatedBy = string.IsNullOrWhiteSpace(request.TerminatedBy) ? "SYSTEM" : request.TerminatedBy;

            // Annotate metadata with the evidence ref, reason and outcome —
            // preserving any existing metadata.
            entity.MetadataJson = AnnotateTerminationMetadata(entity.MetadataJson, request, terminalState, terminatedBy, now);

            entity.CurrentState = terminalState;
            entity.PreviousState = previousState;
            entity.StateEnteredAt = now;
            entity.UpdatedAt = now;
            entity.UpdatedBy = terminatedBy;

            // Record the transition in the immutable audit trail with the same
            // hash-chained audit as every other transition.
            var evidence = new Dictionary<string, object>
            {
                { "terminal_outcome", request.TerminalOutcome },
                { "evidence_ref", request.EvidenceRef },
                { "reason", request.Reason ?? string.Empty },
                { "terminated_by", terminatedBy }
            };
            var transition = CreateTransition(
                entity, previousState, terminalState,
                $"Payment terminated ({request.TerminalOutcome}): {request.Reason}",
                entity.CorrelationId, terminatedBy, evidence);
            _dbContext.PaymentFinalityTransitions.Add(transition);

            await _dbContext.SaveChangesAsync(cancellationToken);

            _logger.LogInformation(
                "Payment {KoreId} terminated: {FromState} -> {ToState} ({Outcome}, evidence={EvidenceRef})",
                koreId, previousState, terminalState, request.TerminalOutcome, request.EvidenceRef);

            // Publish the termination to settlement-events. The database is the
            // system of record — a publish failure is logged, never rolled back.
            try
            {
                await _messageBus.PublishAsync(SettlementEventsTopic, new PaymentTerminatedEvent
                {
                    KoreId = koreId,
                    CorrelationId = entity.CorrelationId.ToString(),
                    TerminalOutcome = request.TerminalOutcome,
                    TerminalState = terminalState,
                    PreviousState = previousState ?? string.Empty,
                    Reason = request.Reason ?? string.Empty,
                    EvidenceRef = request.EvidenceRef,
                    TerminatedBy = terminatedBy,
                    TransitionId = transition.Id,
                    OccurredAt = now
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to publish termination event to {Topic} for {KoreId}", SettlementEventsTopic, koreId);
            }

            return new PaymentTerminationResult
            {
                Success = true,
                KoreId = koreId,
                CurrentState = terminalState,
                PreviousState = previousState,
                EconomicallyFinal = false,
                TerminalOutcome = request.TerminalOutcome,
                TransitionId = transition.Id,
                Timestamp = now
            };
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

            // Generate posting references
            var glPostingRef = $"GL-{instruction.KoreId}-{now:yyyyMMddHHmmss}";
            var subledgerPostingRef = $"SL-{instruction.KoreId}-{now:yyyyMMddHHmmss}";

            instruction.Status = BookingInstructionStatus.EXECUTED;
            instruction.ExecutedAt = now;
            instruction.GLPostingRef = glPostingRef;
            instruction.SubledgerPostingRef = subledgerPostingRef;
            instruction.UpdatedAt = now;

            await _dbContext.SaveChangesAsync(cancellationToken);

            _logger.LogInformation("Booking instruction {Id} executed. GL: {GLRef}, Sub-ledger: {SLRef}",
                bookingInstructionId, glPostingRef, subledgerPostingRef);

            return new BookingExecutionResult
            {
                Success = true,
                GLPostingRef = glPostingRef,
                SubledgerPostingRef = subledgerPostingRef,
                ExecutedAt = now
            };
        }

        #endregion

        #region Reconciliation

        public async Task<ReconciliationRecordEntity> PerformReconciliationAsync(string koreId, CancellationToken cancellationToken = default)
        {
            return await _reconciliationEngine.PerformFullChainReconciliationAsync(koreId, cancellationToken);
        }

        public async Task<IEnumerable<ReconciliationRecordEntity>> GetReconciliationRecordsAsync(string koreId, CancellationToken cancellationToken = default)
        {
            return await _dbContext.ReconciliationRecords
                .AsNoTracking()
                .Where(r => r.KoreId == koreId)
                .OrderByDescending(r => r.CreatedAt)
                .ToListAsync(cancellationToken);
        }

        public async Task<IEnumerable<ReconciliationRecordEntity>> GetReconciliationExceptionsAsync(int limit = 100, CancellationToken cancellationToken = default)
        {
            return await _dbContext.ReconciliationRecords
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
            // Terminal rows are not pending — they are honestly closed as
            // non-settled and must never resurface in pending/monitoring views.
            var terminalStates = PaymentFinalityStates.TerminalStates;
            return await _dbContext.PaymentFinalities
                .AsNoTracking()
                .Where(p => !p.EconomicallyFinal && !terminalStates.Contains(p.CurrentState))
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
        /// Conservative live bank-side processing detection for termination.
        /// Inspects every bank-truth surface the module knows about:
        ///  - settlement artifacts / references already anchored on the finality row
        ///  - the settlement-truth evidence register (RTN-observed facts:
        ///    transport acks, rail settlement, destination posting, beneficiary credit)
        ///  - provider dispatch status on the canonical transfer ledger
        /// If in doubt, refuse: any signal blocks termination.
        /// </summary>
        private async Task<List<string>> DetectLiveBankProcessingSignalsAsync(PaymentFinalityEntity entity, CancellationToken cancellationToken)
        {
            var signals = new List<string>();

            // 1) Settlement artifacts / references already anchored on the row.
            if (entity.InterbankSettled)
                signals.Add("interbank_settled flag is true");
            if (entity.NostroConfirmed)
                signals.Add("nostro_confirmed flag is true");
            if (!string.IsNullOrWhiteSpace(entity.SettlementReference))
                signals.Add($"settlement reference present: {entity.SettlementReference}");
            if (!string.IsNullOrWhiteSpace(entity.InterbankSettlementRef))
                signals.Add($"interbank settlement reference present: {entity.InterbankSettlementRef}");
            if (!string.IsNullOrWhiteSpace(entity.IMAD))
                signals.Add($"Fedwire IMAD present: {entity.IMAD}");
            if (!string.IsNullOrWhiteSpace(entity.OMAD))
                signals.Add($"Fedwire OMAD present: {entity.OMAD}");
            if (!string.IsNullOrWhiteSpace(entity.ChipsRef))
                signals.Add($"CHIPS reference present: {entity.ChipsRef}");
            if (!string.IsNullOrWhiteSpace(entity.SettlementArtifactHash))
                signals.Add("settlement artifact hash present");
            if (entity.SettlementArtifactData != null && entity.SettlementArtifactData.Length > 0)
                signals.Add("settlement artifact data present");

            // 2) Settlement-truth evidence register — RTN-observed independent facts.
            try
            {
                var projection = await FinalityTruthGuards.EvidenceRegister.ProjectAsync(entity.KoreId, cancellationToken);
                if (projection.TransportAcknowledged)
                    signals.Add("settlement-truth register: transport acknowledgement recorded (instruction delivered bank-side)");
                if (projection.RailSettled)
                    signals.Add("settlement-truth register: rail settlement evidence recorded");
                if (projection.DestinationPosted)
                    signals.Add("settlement-truth register: destination posting evidence recorded");
                if (projection.BeneficiaryCredited)
                    signals.Add("settlement-truth register: beneficiary credit evidence recorded");
                if (projection.EndToEndComplete)
                    signals.Add("settlement-truth register: end-to-end completion evidence recorded");
            }
            catch (Exception ex)
            {
                // If the truth register cannot be read, that is itself doubt — refuse.
                _logger.LogError(ex, "Settlement-truth evidence register unreadable for {KoreId}; treating as live-processing doubt", entity.KoreId);
                signals.Add($"settlement-truth register unreadable: {ex.GetType().Name}");
            }

            // 3) Provider dispatch status on the canonical transfer ledger.
            //    DISPATCHING/DISPATCHED/COMPLETED (or an in-flight movement status)
            //    means the instruction is live at the provider/bank — refuse.
            //    PENDING never reached the provider; FAILED/DLQ is dead — neither blocks.
            try
            {
                var uetrText = entity.UETR?.ToString();
                var referenceKoreIdPrefix = "KORE-US-";
                var transfers = await _fabricDbContext.TreasuryTransfers
                    .AsNoTracking()
                    .Where(t => (uetrText != null && t.Uetr == uetrText) ||
                                (referenceKoreIdPrefix + t.TransferId) == entity.KoreId)
                    .Select(t => new { t.TransferId, t.Status, t.MovementStatus, t.ProviderReference })
                    .ToListAsync(cancellationToken);

                foreach (var transfer in transfers)
                {
                    if (transfer.Status is TransferStatus.Dispatching or TransferStatus.Dispatched or TransferStatus.Completed)
                    {
                        signals.Add($"provider transfer {transfer.TransferId} status {transfer.Status}" +
                                    (string.IsNullOrWhiteSpace(transfer.ProviderReference) ? "" : $" (provider ref {transfer.ProviderReference})"));
                    }
                    else if (transfer.MovementStatus is "PROCESSING" or "SUBMITTING" or "DISPATCHED")
                    {
                        signals.Add($"provider transfer {transfer.TransferId} movement status {transfer.MovementStatus}");
                    }
                }
            }
            catch (Exception ex)
            {
                // Provider status unreadable is doubt — refuse.
                _logger.LogError(ex, "Provider transfer status unreadable for {KoreId}; treating as live-processing doubt", entity.KoreId);
                signals.Add($"provider transfer status unreadable: {ex.GetType().Name}");
            }

            return signals;
        }

        /// <summary>
        /// Annotates metadata_json with the termination evidence ref, reason and
        /// outcome, preserving any existing metadata keys.
        /// </summary>
        private static string AnnotateTerminationMetadata(string? existingMetadataJson, TerminatePaymentRequest request, string terminalState, string terminatedBy, DateTime terminatedAt)
        {
            JsonObject metadata;
            if (!string.IsNullOrWhiteSpace(existingMetadataJson))
            {
                try
                {
                    metadata = JsonNode.Parse(existingMetadataJson) as JsonObject ?? new JsonObject();
                }
                catch (JsonException)
                {
                    metadata = new JsonObject
                    {
                        ["original_metadata"] = existingMetadataJson
                    };
                }
            }
            else
            {
                metadata = new JsonObject();
            }

            metadata["termination"] = new JsonObject
            {
                ["terminalOutcome"] = request.TerminalOutcome,
                ["terminalState"] = terminalState,
                ["reason"] = request.Reason ?? string.Empty,
                ["evidenceRef"] = request.EvidenceRef,
                ["terminatedBy"] = terminatedBy,
                ["terminatedAt"] = terminatedAt.ToString("O")
            };

            return metadata.ToJsonString();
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
