using Common.Fabric.SettlementTruth;
using Microsoft.Data.SqlClient;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using PaymentFinality.Module.Models;

namespace PaymentFinality.Module.Services
{
    /// <summary>
    /// Evidence carried by an RTN (bank-agent) callback, already anchored by the
    /// caller into KoreIdAnchors. Nothing here is minted — every value was
    /// observed at the bank node.
    /// </summary>
    public sealed class RtnFinalityProjectionInput
    {
        public string? KoreId { get; set; }
        public string? Uetr { get; set; }
        public string? InstructionId { get; set; }
        public string? EndToEndId { get; set; }
        public string? TransferId { get; set; }
        public string? ProviderReference { get; set; }
        public string? UpstreamDigest { get; set; }
        public string? BankCode { get; set; }
        public string? NodeId { get; set; }
        public decimal? Amount { get; set; }
        public string? Currency { get; set; }
        public string RtnClass { get; set; } = string.Empty;
        public string? CorrelationId { get; set; }
        public DateTime ObservedAt { get; set; } = DateTime.UtcNow;

        /// <summary>
        /// Institution-bound authentication from the inbound boundary. Null means the
        /// evidence is unauthenticated for credit purposes — see <see cref="RtnEvidenceAuthority"/>.
        /// </summary>
        public RtnInstitutionalAttestation? Attestation { get; set; }

        // Canonical instruction details — used only when the payment_finalities
        // row has to be minted (backfill); never needed for live projection.
        /// <summary>Instruction-of-record amount; used for minting only, never as evidence.</summary>
        public decimal? InstructionAmount { get; set; }
        /// <summary>Instruction-of-record currency; used for minting only, never as evidence.</summary>
        public string? InstructionCurrency { get; set; }
        public string? Trn { get; set; }
        public string? Rail { get; set; }
        public string? SourceVaultId { get; set; }
        public string? SenderInstitution { get; set; }
        public string? ReceiverInstitution { get; set; }
        public string? BeneficiaryName { get; set; }
        public string? BeneficiaryAccount { get; set; }
    }

    /// <summary>Deepest state the carried evidence warrants.</summary>
    public enum RtnWalkLevel
    {
        /// <summary>Mint/resolve the tracking row only — no state transition.</summary>
        Tracked = 0,
        /// <summary>Walk to INSTRUCTION_ACCEPTED.</summary>
        Accepted = 1,
        /// <summary>Walk to INTERBANK_SETTLED (posting/debit evidence class).</summary>
        Settled = 2,
        /// <summary>Walk the full chain to ECONOMICALLY_FINAL (credit evidence).</summary>
        Credit = 3
    }

    public sealed class RtnFinalityProjectionResult
    {
        public bool EntityFound { get; set; }
        public bool Projected { get; set; }
        public string? KoreId { get; set; }
        public string? FinalState { get; set; }
        public List<string> Transitions { get; set; } = new();
        public string? BlockReason { get; set; }
        /// <summary>Set for credit-level walks: the institutional-authentication verdict.</summary>
        public RtnCreditAssessment? CreditAssessment { get; set; }
    }

    /// <summary>
    /// Projects anchored bank-truth RTN ACKs into the payment_finalities
    /// state machine.
    /// </summary>
    public interface IRtnFinalityProjectionService
    {
        /// <summary>Mints the tracking row when missing; no state transition.</summary>
        Task<RtnFinalityProjectionResult> EnsureTrackedAsync(
            RtnFinalityProjectionInput input, CancellationToken cancellationToken = default);

        /// <summary>Mints if missing, then walks to INSTRUCTION_ACCEPTED.</summary>
        Task<RtnFinalityProjectionResult> ProjectInstructionAcceptedAsync(
            RtnFinalityProjectionInput input, CancellationToken cancellationToken = default);

        /// <summary>Mints if missing, then walks only to INSTRUCTION_ACCEPTED; acceptance is not rail settlement.</summary>
        Task<RtnFinalityProjectionResult> ProjectPostingAcceptanceAsync(
            RtnFinalityProjectionInput input, CancellationToken cancellationToken = default);

        /// <summary>Mints if missing, then walks the chain to ECONOMICALLY_FINAL.</summary>
        Task<RtnFinalityProjectionResult> ProjectBeneficiaryCreditAsync(
            RtnFinalityProjectionInput input, CancellationToken cancellationToken = default);
    }

    /// <summary>
    /// Projects anchored bank-truth RTN evidence into the payment finality
    /// state machine. This is the missing link: the two-ACK contract lands on
    /// the transfer ledger as KoreIdAnchors, and this service translates it
    /// into the strict linear chain on payment_finalities.
    ///
    /// POSTING_ACCEPTED / EARLY_ACK  → walks only to INSTRUCTION_ACCEPTED
    /// CREDIT_EVIDENCE               → assessed by RtnEvidenceAuthority:
    ///                                contradicting evidence advances nothing;
    ///                                unauthenticated evidence carries no more
    ///                                weight than a posting acceptance
    ///                                (INSTRUCTION_ACCEPTED at most); only
    ///                                institution-authenticated evidence walks
    ///                                toward ECONOMICALLY_FINAL, stopping
    ///                                (fail-closed) at the first step that lacks
    ///                                evidence: an unresolvable GL or nostro
    ///                                account, a recon mismatch, or unmet
    ///                                finality conditions.
    ///
    /// Bank-observed evidence drives INTERBANK_SETTLED and NOSTRO_CONFIRMED;
    /// internal posting states carry the internal USETTLE/escrow references the
    /// caller supplies; RECONCILED is only recorded when the real
    /// reconciliation engine returns MATCHED; ECONOMICALLY_FINAL is only
    /// recorded when the real finality condition check passes.
    /// Idempotent: a payment already at or past a state is not re-transitioned.
    /// </summary>
    public sealed class RtnFinalityProjectionService : IRtnFinalityProjectionService
    {
        private static readonly string[] StateOrder =
        {
            PaymentFinalityStates.INITIATED,
            PaymentFinalityStates.INSTRUCTION_ACCEPTED,
            PaymentFinalityStates.INTERBANK_SETTLED,
            PaymentFinalityStates.NOSTRO_CONFIRMED,
            PaymentFinalityStates.TREASURY_BOOKED,
            PaymentFinalityStates.GL_POSTED,
            PaymentFinalityStates.SUBLEDGER_POSTED,
            PaymentFinalityStates.RECONCILED,
            PaymentFinalityStates.ECONOMICALLY_FINAL
        };

        /// <summary>
        /// The tracking-row key minted for an instruction/transfer reference when
        /// the caller supplies no KoreId. Resync callers must use this to find the
        /// row this service minted, so the derivation lives in one place.
        /// </summary>
        public static string ReferenceKoreId(string reference) => $"KORE-US-{reference}";

        private readonly FabricDbContext _dbContext;
        private readonly IPaymentFinalityService _finality;
        private readonly IReconciliationEngineService _reconciliation;
        private readonly IBookingClassificationService _booking;
        private readonly ILogger<RtnFinalityProjectionService> _logger;

        public RtnFinalityProjectionService(
            FabricDbContext dbContext,
            IPaymentFinalityService finality,
            IReconciliationEngineService reconciliation,
            IBookingClassificationService booking,
            ILogger<RtnFinalityProjectionService> logger)
        {
            _dbContext = dbContext;
            _finality = finality;
            _reconciliation = reconciliation;
            _booking = booking;
            _logger = logger;
        }

        public Task<RtnFinalityProjectionResult> EnsureTrackedAsync(
            RtnFinalityProjectionInput input, CancellationToken cancellationToken = default)
            => WalkAsync(input, RtnWalkLevel.Tracked, cancellationToken);

        public Task<RtnFinalityProjectionResult> ProjectInstructionAcceptedAsync(
            RtnFinalityProjectionInput input, CancellationToken cancellationToken = default)
            => WalkAsync(input, RtnWalkLevel.Accepted, cancellationToken);

        public Task<RtnFinalityProjectionResult> ProjectPostingAcceptanceAsync(
            RtnFinalityProjectionInput input, CancellationToken cancellationToken = default)
            => WalkAsync(input, RtnWalkLevel.Accepted, cancellationToken);

        public Task<RtnFinalityProjectionResult> ProjectBeneficiaryCreditAsync(
            RtnFinalityProjectionInput input, CancellationToken cancellationToken = default)
            => WalkAsync(input, RtnWalkLevel.Credit, cancellationToken);

        private async Task<RtnFinalityProjectionResult> WalkAsync(
            RtnFinalityProjectionInput input, RtnWalkLevel level, CancellationToken ct)
        {
            var result = new RtnFinalityProjectionResult();
            var entity = await ResolveEntityAsync(input, ct);
            if (entity is null)
            {
                var refusal = RtnEvidenceAuthority.MintRefusal(input);
                if (refusal is not null)
                {
                    result.BlockReason = $"no payment_finalities row matched and mint refused: {refusal}";
                    _logger.LogWarning(
                        "RTN finality projection: no finality entity for KoreId={KoreId} UETR={Uetr} Instruction={InstructionId}; mint refused: {Reason}",
                        input.KoreId, input.Uetr, input.InstructionId, refusal);
                    return result;
                }

                // Backfill mint: the deal exists in the canonical instruction /
                // transfer ledgers (that's what carried this evidence) but the
                // finality tracking row was never armed — e.g. deals that
                // pre-date the rail-provider lifecycle hook. Minting creates
                // only the INITIATED tracking row; every subsequent transition
                // still requires real evidence below.
                PaymentFinalityEntity? minted;
                try
                {
                    minted = await MintEntityAsync(input, ct);
                }
                catch (DbUpdateException ex) when (IsDuplicateKey(ex))
                {
                    // Competing consumer minted the same kore_id first — the row
                    // now exists, so re-resolve and continue the walk.
                    _logger.LogInformation(
                        "RTN finality mint raced a competing consumer for KoreId={KoreId}; re-resolving",
                        input.KoreId);
                    minted = await ResolveEntityAsync(input, ct);
                }
                if (minted is null)
                {
                    result.BlockReason = "no payment_finalities row matched KoreId/UETR/InstructionId and mint failed";
                    _logger.LogWarning(
                        "RTN finality projection: no finality entity and mint failed for KoreId={KoreId} UETR={Uetr} Instruction={InstructionId}",
                        input.KoreId, input.Uetr, input.InstructionId);
                    return result;
                }
                entity = minted;
                result.Projected = true;
                result.Transitions.Add($"->INITIATED(minted)");
            }

            if (level == RtnWalkLevel.Tracked)
            {
                result.EntityFound = true;
                result.KoreId = entity.KoreId;
                result.FinalState = entity.CurrentState;
                return result;
            }

            result.EntityFound = true;
            result.KoreId = entity.KoreId;
            var koreId = entity.KoreId;

            // Terminal rows are the honest record of non-settlement. A terminal
            // state is not part of the linear chain (Rank == -1), so without this
            // guard the walk below would treat the row as pre-chain and resurrect
            // it — fabricating progression on a payment that can never settle.
            // Fail closed: never re-project a terminated payment.
            if (PaymentFinalityStates.IsTerminalState(entity.CurrentState))
            {
                result.BlockReason = $"payment is terminated ({entity.CurrentState}) — terminal rows are never re-projected";
                result.FinalState = entity.CurrentState;
                _logger.LogWarning(
                    "RTN finality projection refused for {KoreId}: row is in terminal state {State}",
                    koreId, entity.CurrentState);
                return result;
            }

            var evidence = BuildEvidence(input);

            // TRUTH CONTROL: RTN-observed evidence is recorded as independent
            // settlement-evidence facts — never collapsed into "settled".
            // Beneficiary credit requires institution-bound authentication
            // (RtnEvidenceAuthority) — arriving via an internal bank agent or
            // being anchored inside KoreNet is NOT authentication. Evidence that
            // contradicts the instruction of record advances nothing;
            // unauthenticated credit claims may evidence the rail leg only.
            var factCorrelationId = string.IsNullOrWhiteSpace(input.CorrelationId) ? koreId : input.CorrelationId;
            var uetrText = entity.UETR?.ToString() ?? input.Uetr;
            var expected = new PaymentIdentity(koreId, entity.Amount, entity.Currency, uetrText);
            var observationIssuer = RtnEvidenceAuthority.ObservationIssuer(input);
            var creditEvidence = false;
            string? creditHoldReason = null;

            if (level == RtnWalkLevel.Credit)
            {
                var assessment = RtnEvidenceAuthority.AssessCredit(input, entity.Amount, entity.Currency);
                result.CreditAssessment = assessment;

                if (assessment.Disposition == RtnCreditDisposition.Contradicted)
                {
                    result.BlockReason = $"credit evidence contradicts instruction of record: {assessment.Code} — {assessment.Detail}";
                    result.FinalState = entity.CurrentState;
                    _logger.LogWarning(
                        "RTN finality projection blocked for {KoreId}: {Reason}", koreId, result.BlockReason);
                    return result;
                }

                if (assessment.Authenticated)
                {
                    var creditFact = await FinalityTruthGuards.RecordRtnEvidenceAsync(
                        SettlementEvidenceClass.BeneficiaryCredit, expected, input.Amount, input.Currency,
                        assessment.Issuer!, assessment.PayloadHash!, factCorrelationId,
                        authenticated: true, ct);
                    if (!creditFact.Accepted)
                    {
                        result.BlockReason =
                            $"beneficiary-credit evidence rejected by settlement-truth register: {creditFact.Code} — {creditFact.Detail}";
                        result.FinalState = entity.CurrentState;
                        _logger.LogWarning(
                            "RTN finality projection blocked for {KoreId}: {Reason}", koreId, result.BlockReason);
                        return result;
                    }
                    creditEvidence = true;
                }
                else
                {
                    // Downgrade: an unauthenticated credit claim carries no more
                    // weight than a posting acceptance — walk to INTERBANK_SETTLED
                    // at most and record why credit was not promoted.
                    level = RtnWalkLevel.Accepted;
                    creditHoldReason = $"beneficiary credit not promoted: {assessment.Code} — {assessment.Detail}";
                    _logger.LogWarning(
                        "RTN credit evidence for {KoreId} held at INSTRUCTION_ACCEPTED: {Reason}", koreId, creditHoldReason);
                }
            }

            async Task RecordObservation(SettlementEvidenceClass evidenceClass)
            {
                // Non-promoting observation facts are only recorded when the
                // evidence itself names an observer and carries a payload digest;
                // neither is ever synthesised.
                if (observationIssuer is null || string.IsNullOrWhiteSpace(input.UpstreamDigest))
                {
                    _logger.LogInformation(
                        "RTN {Class} observation for {KoreId} not recorded as a fact: evidence lacks issuer or payload digest",
                        evidenceClass, koreId);
                    return;
                }
                await FinalityTruthGuards.RecordRtnEvidenceAsync(
                    evidenceClass, expected, input.Amount, input.Currency, observationIssuer,
                    input.UpstreamDigest.Trim(), factCorrelationId, authenticated: false, ct);
            }

            async Task<bool> Step(string targetState, Func<Task<PaymentFinalityResult>> act)
            {
                var current = (await ReloadAsync(koreId, ct))!.CurrentState;
                if (Rank(current) >= Rank(targetState)) return true; // already at/past — idempotent
                var step = await act();
                if (step.Success)
                {
                    result.Projected = true;
                    result.Transitions.Add($"{current}->{targetState}");
                    return true;
                }
                result.BlockReason = $"{targetState} failed: {step.ErrorMessage}";
                _logger.LogWarning("RTN finality projection blocked for {KoreId} at {State}: {Reason}",
                    koreId, targetState, step.ErrorMessage);
                return false;
            }

            var observerLabel = observationIssuer ?? "RTN:UNATTRIBUTED";

            // Bank-observed evidence: the instruction exists and was accepted.
            if (!await Step(PaymentFinalityStates.INSTRUCTION_ACCEPTED, () =>
                    _finality.RecordInstructionAcceptedAsync(koreId, new InstructionAcceptedEvent
                    {
                        ProcessorReference = input.ProviderReference ?? input.UpstreamDigest ?? input.InstructionId ?? koreId,
                        ProcessorName = observerLabel,
                        AcceptedAt = input.ObservedAt,
                        AckReference = input.ProviderReference,
                        Evidence = evidence
                    }, ct))) return await Finish(result, koreId, ct);

            // Transport acknowledgement — delivery mechanics only, never settlement.
            await RecordObservation(SettlementEvidenceClass.TransportAck);

            if (level == RtnWalkLevel.Accepted)
            {
                result.BlockReason ??= creditHoldReason;
                return await Finish(result, koreId, ct);
            }

            if (!await Step(PaymentFinalityStates.INTERBANK_SETTLED, () =>
                    _finality.RecordInterbankSettlementAsync(koreId, new InterbankSettlementEvent
                    {
                        SettlementReference = input.ProviderReference ?? input.UpstreamDigest ?? input.InstructionId ?? koreId,
                        SettlementSystem = observerLabel,
                        // Truthful labeling: a bank ACK is labeled as such;
                        // legacy provider-status evidence keeps its own class
                        // rather than masquerading as a two-ACK anchor.
                        ArtifactType = creditEvidence ? "ACK_BENEFICIARY_CREDITED"
                            : (input.RtnClass is "POSTING_ACCEPTED" or "EARLY_ACK"
                                ? "ACK_POSTING_ACCEPTED" : input.RtnClass),
                        SettledAt = input.ObservedAt,
                        SettlementAmount = input.Amount,
                        SettlementCurrency = input.Currency,
                        RawArtifactHash = input.UpstreamDigest,
                        Evidence = evidence
                    }, ct))) return await Finish(result, koreId, ct);

            // Rail settlement — the interbank/rail leg settled. Recorded for
            // credit-evidence walks only; independent rail evidence is still required
            // by the truth boundary. A rail observation is never promoted to
            // beneficiary credit on its own.
            await RecordObservation(SettlementEvidenceClass.RailSettlement);

            if (!creditEvidence)
            {
                return await Finish(result, koreId, ct);
            }

            // CREDIT_EVIDENCE — MT910/camt.054 IS the nostro credit advice. The
            // nostro account must be the one of record; it is never synthesised.
            var latest = (await ReloadAsync(koreId, ct))!;
            if (string.IsNullOrWhiteSpace(latest.NostroAccountRef))
            {
                await _booking.FlagForHumanReviewAsync(koreId,
                    "authenticated RTN credit evidence received but no nostro account of record is set", ct);
                result.BlockReason = "nostro account of record unresolved — flagged for human review";
                result.FinalState = latest.CurrentState;
                return result;
            }
            if (!await Step(PaymentFinalityStates.NOSTRO_CONFIRMED, () =>
                    _finality.RecordNostroConfirmationAsync(koreId, new NostroConfirmationEvent
                    {
                        NostroAccountRef = latest.NostroAccountRef,
                        StatementRef = input.ProviderReference ?? input.UpstreamDigest!,
                        Balance = input.Amount!.Value,
                        ConfirmedAt = input.ObservedAt,
                        StatementType = "ACK_BENEFICIARY_CREDITED",
                        Evidence = evidence
                    }, ct))) return await Finish(result, koreId, ct);

            // Internal posting states — resolve the GL account; an UNKNOWN
            // booking with no account is flagged for human review, not faked.
            latest = (await ReloadAsync(koreId, ct))!;
            var glAccount = latest.PostingGLAccount;
            if (string.IsNullOrWhiteSpace(glAccount))
            {
                glAccount = _booking.GetTargetGLAccount(latest.BookingClass);
            }
            if (string.IsNullOrWhiteSpace(glAccount))
            {
                await _booking.FlagForHumanReviewAsync(koreId,
                    "RTN CREDIT_EVIDENCE received but no posting GL account is resolvable", ct);
                result.BlockReason = "posting GL account unresolvable — flagged for human review";
                result.FinalState = latest.CurrentState;
                return result;
            }

            var internalRef = input.TransferId ?? input.InstructionId ?? koreId;
            if (!await Step(PaymentFinalityStates.TREASURY_BOOKED, () =>
                    _finality.RecordTreasuryBookingAsync(koreId, new TreasuryBookingEvent
                    {
                        BookingInstructionId = latest.BookingInstructionId ?? Guid.Empty,
                        BookingReference = $"USETTLE-{internalRef}",
                        BookingClass = latest.BookingClass,
                        PostingGLAccount = glAccount,
                        BookedAt = input.ObservedAt,
                        Evidence = evidence
                    }, ct))) return await Finish(result, koreId, ct);

            if (!await Step(PaymentFinalityStates.GL_POSTED, () =>
                    _finality.RecordGLPostingAsync(koreId, new GLPostingEvent
                    {
                        GLPostingRef = $"USETTLE-GL-{internalRef}",
                        GLAccount = glAccount,
                        Amount = latest.Amount,
                        Currency = latest.Currency,
                        PostedAt = input.ObservedAt,
                        JournalRef = input.ProviderReference,
                        Evidence = evidence
                    }, ct))) return await Finish(result, koreId, ct);

            if (!await Step(PaymentFinalityStates.SUBLEDGER_POSTED, () =>
                    _finality.RecordSubledgerPostingAsync(koreId, new SubledgerPostingEvent
                    {
                        SubledgerPostingRef = $"USETTLE-SL-{internalRef}",
                        SubledgerAccount = latest.SubledgerTarget ?? latest.BeneficiaryAccount ?? internalRef,
                        Amount = latest.Amount,
                        Currency = latest.Currency,
                        PostedAt = input.ObservedAt,
                        Evidence = evidence
                    }, ct))) return await Finish(result, koreId, ct);

            // RECONCILED only when the real engine verifies balances.
            var recon = await _reconciliation.PerformFullChainReconciliationAsync(koreId, ct);
            if (recon.Status != ReconciliationStatus.MATCHED)
            {
                result.BlockReason = $"reconciliation {recon.Status}: {recon.ExceptionDescription}";
                result.FinalState = (await ReloadAsync(koreId, ct))!.CurrentState;
                _logger.LogWarning("RTN finality projection held at RECONCILED for {KoreId}: {Reason}",
                    koreId, result.BlockReason);
                return result;
            }

            if (!await Step(PaymentFinalityStates.RECONCILED, () =>
                    _finality.RecordReconciliationAsync(koreId, new ReconciliationEvent
                    {
                        ReconciliationRecordId = recon.Id,
                        ReconciliationRef = recon.SettlementArtifactRef ?? $"RECON-{recon.Id}",
                        NostroGLBalanced = true,
                        GLSubledgerBalanced = true,
                        ReconciledAt = DateTime.UtcNow,
                        Evidence = evidence
                    }, ct))) return await Finish(result, koreId, ct);

            // ECONOMICALLY_FINAL only when the real conditions check passes.
            var check = await _finality.CheckEconomicFinalityConditionsAsync(koreId, ct);
            if (!check.AllConditionsMet)
            {
                result.BlockReason = $"economic finality conditions unmet: {string.Join(", ", check.FailedConditions)}";
                result.FinalState = (await ReloadAsync(koreId, ct))!.CurrentState;
                return result;
            }

            // TRUTH CONTROL: ECONOMICALLY_FINAL is the completion claim — a
            // durable internal-outcome decision must authorise
            // RECORD_ECONOMICALLY_FINAL before the state may advance;
            // absent, conflicting or ambiguous authority fails closed.
            var finalityVerdict = await FinalityTruthGuards.AuthorizeEconomicFinalityAsync(
                koreId, $"rtn-econ-finality:{koreId}", "RTN-FINALITY-PROJECTION", ct);
            if (!finalityVerdict.Allowed)
            {
                result.BlockReason =
                    $"economic finality blocked by settlement-truth guard: {finalityVerdict.Code} — {finalityVerdict.Detail}";
                result.FinalState = (await ReloadAsync(koreId, ct))!.CurrentState;
                _logger.LogWarning(
                    "RTN finality projection held before ECONOMICALLY_FINAL for {KoreId}: {Reason}",
                    koreId, result.BlockReason);
                return result;
            }

            latest = (await ReloadAsync(koreId, ct))!;
            await Step(PaymentFinalityStates.ECONOMICALLY_FINAL, () =>
                _finality.RecordEconomicFinalityAsync(koreId, new EconomicFinalityEvent
                {
                    ClientCanWithdraw = check.ClientCanWithdraw,
                    ClientCanPledge = check.ClientCanPledge,
                    FundsVisibleInPortal = check.FundsVisibleInPortal,
                    FundsNotReversible = check.FundsNotReversible,
                    LegalOwnershipEstablished = check.LegalOwnershipEstablished,
                    FinalAt = DateTime.UtcNow,
                    LegalOwnershipRef = latest.LegalOwnershipRef,
                    Evidence = evidence
                }, ct));

            return await Finish(result, koreId, ct);
        }

        /// <summary>
        /// Mints the INITIATED tracking row from canonical instruction/transfer
        /// values supplied by the caller. Returns the minted entity, or null
        /// when initiation fails or a row materialized concurrently.
        /// </summary>
        private async Task<PaymentFinalityEntity?> MintEntityAsync(
            RtnFinalityProjectionInput input, CancellationToken ct)
        {
            var koreId = !string.IsNullOrWhiteSpace(input.KoreId)
                ? input.KoreId.Trim()
                : !string.IsNullOrWhiteSpace(input.InstructionId)
                    ? ReferenceKoreId(input.InstructionId.Trim())
                    : !string.IsNullOrWhiteSpace(input.TransferId)
                        ? ReferenceKoreId(input.TransferId.Trim())
                        : null;
            if (koreId is null) return null;

            var rail = !string.IsNullOrWhiteSpace(input.Rail) && PaymentRails.IsValidRail(input.Rail)
                ? input.Rail : PaymentRails.SWIFT;
            var initiate = await _finality.InitiatePaymentAsync(new InitiatePaymentRequest
            {
                KoreId = koreId,
                UETR = NormalizeUetr(input.Uetr),
                TRN = input.Trn,
                Rail = rail,
                Amount = (input.InstructionAmount ?? input.Amount)!.Value,
                Currency = (input.InstructionCurrency ?? input.Currency)!.Trim().ToUpperInvariant(),
                SourceVaultId = input.SourceVaultId,
                // Institution columns are BIC-width (11 chars) in the migrated schema.
                SenderInstitution = Clip(input.SenderInstitution ?? "KORENET", 11),
                ReceiverInstitution = Clip(input.ReceiverInstitution, 11),
                BeneficiaryName = input.BeneficiaryName,
                BeneficiaryAccount = input.BeneficiaryAccount,
                CreatedBy = nameof(RtnFinalityProjectionService),
                Metadata = new Dictionary<string, object>
                {
                    ["minted_by"] = nameof(RtnFinalityProjectionService),
                    ["rtn_class"] = input.RtnClass,
                    ["instruction_id"] = input.InstructionId ?? string.Empty,
                    ["transfer_id"] = input.TransferId ?? string.Empty,
                    ["correlation_id"] = input.CorrelationId ?? string.Empty
                }
            }, ct);

            if (!initiate.Success)
            {
                _logger.LogWarning(
                    "Finality mint failed for KoreId={KoreId}: {Error}", koreId, initiate.ErrorMessage);
                return null;
            }

            return await _dbContext.PaymentFinalities.AsNoTracking()
                .FirstOrDefaultAsync(p => p.KoreId == koreId, ct);
        }

        private async Task<RtnFinalityProjectionResult> Finish(
            RtnFinalityProjectionResult result, string koreId, CancellationToken ct)
        {
            result.FinalState = (await ReloadAsync(koreId, ct))?.CurrentState;
            return result;
        }

        private Task<PaymentFinalityEntity?> ReloadAsync(string koreId, CancellationToken ct) =>
            _dbContext.PaymentFinalities.AsNoTracking()
                .FirstOrDefaultAsync(p => p.KoreId == koreId, ct);

        private static bool IsDuplicateKey(DbUpdateException ex) =>
            ex.InnerException is SqlException { Number: 2601 or 2627 };

        private async Task<PaymentFinalityEntity?> ResolveEntityAsync(
            RtnFinalityProjectionInput input, CancellationToken ct)
        {
            foreach (var key in new[] { input.KoreId, input.EndToEndId, input.InstructionId })
            {
                if (string.IsNullOrWhiteSpace(key)) continue;
                var byKoreId = await _dbContext.PaymentFinalities.AsNoTracking()
                    .FirstOrDefaultAsync(p => p.KoreId == key.Trim(), ct);
                if (byKoreId is not null) return byKoreId;
            }

            var uetr = NormalizeUetr(input.Uetr);
            if (uetr.HasValue)
            {
                var byUetr = await _dbContext.PaymentFinalities.AsNoTracking()
                    .FirstOrDefaultAsync(p => p.UETR == uetr.Value, ct);
                if (byUetr is not null) return byUetr;
            }

            if (!string.IsNullOrWhiteSpace(input.TransferId))
            {
                var byRef = await _dbContext.PaymentFinalities.AsNoTracking()
                    .FirstOrDefaultAsync(p =>
                        p.ProcessorReference == input.TransferId ||
                        p.SettlementReference == input.TransferId, ct);
                if (byRef is not null) return byRef;
            }

            return null;
        }

        /// <summary>
        /// Accepts dashed UUID, 32-hex and urn:uuid: forms — the same
        /// canonicalization the UETR validator applies.
        /// </summary>
        private static Guid? NormalizeUetr(string? raw)
        {
            if (string.IsNullOrWhiteSpace(raw)) return null;
            var v = raw.Trim();
            if (v.StartsWith("urn:uuid:", StringComparison.OrdinalIgnoreCase))
                v = v.Substring(9).Trim();
            var hex = v.Replace("-", string.Empty);
            if (hex.Length == 32 && Guid.TryParse(hex, out var g)) return g;
            return Guid.TryParse(v, out var g2) ? g2 : null;
        }

        private static Dictionary<string, object> BuildEvidence(RtnFinalityProjectionInput input) => new()
        {
            ["rtn_class"] = input.RtnClass,
            ["bank_code"] = input.BankCode ?? string.Empty,
            ["node_id"] = input.NodeId ?? string.Empty,
            ["instruction_id"] = input.InstructionId ?? string.Empty,
            ["uetr"] = input.Uetr ?? string.Empty,
            ["provider_reference"] = input.ProviderReference ?? string.Empty,
            ["upstream_digest"] = input.UpstreamDigest ?? string.Empty,
            ["correlation_id"] = input.CorrelationId ?? string.Empty,
            ["projected_by"] = nameof(RtnFinalityProjectionService)
        };

        private static int Rank(string state) => Array.IndexOf(StateOrder, state);

        private static string? Clip(string? value, int max) =>
            value is null ? null : value.Length <= max ? value : value[..max];
    }
}
