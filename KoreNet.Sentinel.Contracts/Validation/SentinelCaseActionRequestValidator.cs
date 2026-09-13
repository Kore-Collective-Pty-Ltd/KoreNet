using FluentValidation;
using KoreNet.Sentinel.Contracts.DTOs;
using KoreNet.Sentinel.Contracts.Enums;

namespace KoreNet.Sentinel.Contracts.Validation;

/// <summary>
/// FluentValidation validator for SentinelCaseActionRequestDto.
/// Enforces all non-negotiable rules:
/// - Monotonic escalation (Tier N → Tier N+1 only)
/// - Evidence required for escalation
/// - Bryan-only human gate for Tier 5 and abort actions
/// - Tier 5 is PREP-ONLY
/// </summary>
public sealed class SentinelCaseActionRequestValidator : AbstractValidator<SentinelCaseActionRequestDto>
{
    private const string BRYAN_EMAIL = "bryan@korenet.cloud";

    public SentinelCaseActionRequestValidator()
    {
        // A) Required fields
        RuleFor(x => x.RequestId)
            .NotEmpty()
            .WithMessage("request_id is required");

        RuleFor(x => x.TimestampUtc)
            .NotEmpty()
            .WithMessage("timestamp_utc is required");

        RuleFor(x => x.Actor)
            .NotNull()
            .WithMessage("actor is required");

        RuleFor(x => x.HumanGate)
            .NotNull()
            .WithMessage("human_gate is required");

        RuleFor(x => x.Case)
            .NotNull()
            .WithMessage("case is required");

        RuleFor(x => x.Action)
            .NotNull()
            .WithMessage("action is required");

        // Case required fields
        When(x => x.Case != null, () =>
        {
            RuleFor(x => x.Case.KoreId)
                .NotEmpty()
                .WithMessage("case.kore_id is required");

            RuleFor(x => x.Case.CorrelationId)
                .NotEmpty()
                .WithMessage("case.correlation_id is required");

            RuleFor(x => x.Case.PostedAtUtc)
                .NotEmpty()
                .WithMessage("case.posted_at_utc is required");

            RuleFor(x => x.Case.LedgerHashSha256)
                .NotEmpty()
                .WithMessage("case.ledger_hash_sha256 is required")
                .Length(64)
                .WithMessage("case.ledger_hash_sha256 must be exactly 64 hex characters")
                .Matches("^[a-fA-F0-9]{64}$")
                .WithMessage("case.ledger_hash_sha256 must be a valid SHA256 hex string");

            // F) Currency and dates
            RuleFor(x => x.Case.Currency)
                .NotEmpty()
                .WithMessage("case.currency is required")
                .Length(3)
                .WithMessage("case.currency must be exactly 3 characters (ISO 4217)");

            RuleFor(x => x.Case.ValueDate)
                .NotEmpty()
                .WithMessage("case.value_date is required");

            RuleFor(x => x.Case.Bank)
                .NotEmpty()
                .WithMessage("case.bank is required");

            RuleFor(x => x.Case.Channel)
                .NotEmpty()
                .WithMessage("case.channel is required");
        });

        // Action required fields
        When(x => x.Action != null, () =>
        {
            RuleFor(x => x.Action.Reason)
                .NotEmpty()
                .WithMessage("action.reason is required");
        });

        // B) Evidence minimums - absence_of_ack_proof is escalation evidence, so it is required
        // for the escalation actions only. MARK_READY_FOR_SUBMISSION and ABORT_AND_ROLLBACK are
        // authorised by the Bryan-only human gate and its ack below, not by absence-of-ack proof.
        When(x => x.Action != null
                  && x.Action.Type != TierActionType.CLOSE_CASE
                  && x.Action.Type != TierActionType.MARK_READY_FOR_SUBMISSION
                  && x.Action.Type != TierActionType.ABORT_AND_ROLLBACK, () =>
        {
            RuleFor(x => x.Action.Evidence)
                .NotNull()
                .WithMessage("action.evidence is required for escalation actions");

            When(x => x.Action.Evidence != null, () =>
            {
                RuleFor(x => x.Action.Evidence!.AbsenceOfAckProof)
                    .NotEmpty()
                    .WithMessage("action.evidence.absence_of_ack_proof is required for escalation");
            });
        });

        // B) Evidence minimums - For ENTER_TIER with target_tier >= 1
        When(x => x.Action != null && 
                  x.Action.Type == TierActionType.ENTER_TIER && 
                  x.Action.TargetTier.HasValue && 
                  x.Action.TargetTier.Value >= 1, () =>
        {
            RuleFor(x => x.Action.Evidence)
                .NotNull()
                .WithMessage("action.evidence is required for tier escalation to tier >= 1");

            When(x => x.Action.Evidence != null, () =>
            {
                RuleFor(x => x.Action.Evidence!.AbsenceOfAckProof)
                    .NotEmpty()
                    .WithMessage("action.evidence.absence_of_ack_proof is required for tier escalation");
            });
        });

        // B) Evidence integrity - an attachment whose hash is not a real SHA-256 cannot be
        // proven intact, so accepting it would defeat the point of attaching evidence at all.
        When(x => x.Action != null && x.Action.Evidence != null && x.Action.Evidence.Attachments != null, () =>
        {
            RuleForEach(x => x.Action.Evidence!.Attachments)
                .ChildRules(attachment =>
                {
                    attachment.RuleFor(a => a.Sha256)
                        .NotEmpty()
                        .WithMessage("action.evidence.attachments[].sha256 is required")
                        .Matches("^[a-fA-F0-9]{64}$")
                        .WithMessage("action.evidence.attachments[].sha256 must be a valid SHA256 hex string");
                });
        });

        // C) Monotonic tiers - When action.type == ENTER_TIER
        When(x => x.Action != null && 
                  x.Action.Type == TierActionType.ENTER_TIER && 
                  x.Action.TargetTier.HasValue && 
                  x.Case != null, () =>
        {
            RuleFor(x => x)
                .Must(x => ValidateMonotonicTierEscalation(x))
                .WithMessage(x => GetMonotonicTierErrorMessage(x));
        });

        // D) Bryan-only gate for MARK_READY_FOR_SUBMISSION
        When(x => x.Action != null && x.Action.Type == TierActionType.MARK_READY_FOR_SUBMISSION, () =>
        {
            RuleFor(x => x.Actor.Type)
                .Equal(ActorType.HUMAN)
                .WithMessage("MARK_READY_FOR_SUBMISSION requires actor.type == HUMAN");

            RuleFor(x => x.Actor.Email)
                .Equal(BRYAN_EMAIL)
                .WithMessage($"MARK_READY_FOR_SUBMISSION requires actor.email == {BRYAN_EMAIL}");

            RuleFor(x => x.HumanGate.Ack.Present)
                .Equal(true)
                .WithMessage("MARK_READY_FOR_SUBMISSION requires human_gate.ack.present == true");

            RuleFor(x => x.HumanGate.Ack.Actor)
                .Equal(BRYAN_EMAIL)
                .WithMessage($"MARK_READY_FOR_SUBMISSION requires human_gate.ack.actor == {BRYAN_EMAIL}");

            RuleFor(x => x.HumanGate.Mode)
                .Equal("SINGLE_STEP")
                .WithMessage("MARK_READY_FOR_SUBMISSION requires human_gate.mode == SINGLE_STEP");

            RuleFor(x => x.HumanGate.AllowedActors)
                .Must(actors => actors.Contains(BRYAN_EMAIL))
                .WithMessage($"MARK_READY_FOR_SUBMISSION requires human_gate.allowed_actors to contain {BRYAN_EMAIL}");
        });

        // D) Bryan-only gate for ABORT_AND_ROLLBACK
        When(x => x.Action != null && x.Action.Type == TierActionType.ABORT_AND_ROLLBACK, () =>
        {
            RuleFor(x => x.Actor.Type)
                .Equal(ActorType.HUMAN)
                .WithMessage("ABORT_AND_ROLLBACK requires actor.type == HUMAN");

            RuleFor(x => x.Actor.Email)
                .Equal(BRYAN_EMAIL)
                .WithMessage($"ABORT_AND_ROLLBACK requires actor.email == {BRYAN_EMAIL}");

            RuleFor(x => x.HumanGate.Ack.Present)
                .Equal(true)
                .WithMessage("ABORT_AND_ROLLBACK requires human_gate.ack.present == true");

            RuleFor(x => x.HumanGate.Ack.Actor)
                .Equal(BRYAN_EMAIL)
                .WithMessage($"ABORT_AND_ROLLBACK requires human_gate.ack.actor == {BRYAN_EMAIL}");

            RuleFor(x => x.HumanGate.Mode)
                .Equal("SINGLE_STEP")
                .WithMessage("ABORT_AND_ROLLBACK requires human_gate.mode == SINGLE_STEP");

            RuleFor(x => x.HumanGate.AllowedActors)
                .Must(actors => actors.Contains(BRYAN_EMAIL))
                .WithMessage($"ABORT_AND_ROLLBACK requires human_gate.allowed_actors to contain {BRYAN_EMAIL}");
        });

        // E) Tier 5 behavior - PREP_TIER5_REGULATORY_PACK allowed only if current_tier == 4 or 5
        When(x => x.Action != null && x.Action.Type == TierActionType.PREP_TIER5_REGULATORY_PACK, () =>
        {
            RuleFor(x => x.Case.CurrentTier)
                .Must(tier => tier == 4 || tier == 5)
                .WithMessage("PREP_TIER5_REGULATORY_PACK is only allowed when case.current_tier is 4 or 5");
        });

        // E) Tier 5 behavior - MARK_READY_FOR_SUBMISSION allowed only if current_state == TIER_5_REGULATORY_READY_DRAFT
        When(x => x.Action != null && x.Action.Type == TierActionType.MARK_READY_FOR_SUBMISSION, () =>
        {
            RuleFor(x => x.Case.CurrentState)
                .Equal(SentinelState.TIER_5_REGULATORY_READY_DRAFT)
                .WithMessage("MARK_READY_FOR_SUBMISSION is only allowed when case.current_state == TIER_5_REGULATORY_READY_DRAFT");
        });
    }

    private static bool ValidateMonotonicTierEscalation(SentinelCaseActionRequestDto request)
    {
        if (request.Action?.TargetTier == null || request.Case == null)
            return true;

        var currentTier = EffectiveCurrentTier(request.Case);
        var targetTier = request.Action.TargetTier.Value;

        // Allow same-tier idempotent re-entry only if reason contains "retry"
        if (targetTier == currentTier)
        {
            return request.Action.Reason?.Contains("retry", StringComparison.OrdinalIgnoreCase) == true;
        }

        // Allow only +1 escalation (monotonic)
        if (targetTier == currentTier + 1)
        {
            return true;
        }

        // Reject tier downgrade or skip
        return false;
    }

    // A case still in CASE_OPEN has not entered any tier, so its reported CurrentTier of 0
    // means "none yet" rather than "in tier 0". Without this, entering tier 0 reads as a
    // same-tier re-entry and tier 0 is unreachable for every new case.
    private static int EffectiveCurrentTier(CaseDto @case) =>
        @case.CurrentState == SentinelState.CASE_OPEN ? -1 : @case.CurrentTier;

    private static string GetMonotonicTierErrorMessage(SentinelCaseActionRequestDto request)
    {
        // Messages name the offending field so a caller can attribute the failure to
        // action.targetTier rather than having to infer it from the prose.
        if (request.Action?.TargetTier == null || request.Case == null)
            return "Target Tier: invalid tier transition";

        var currentTier = EffectiveCurrentTier(request.Case);
        var targetTier = request.Action.TargetTier.Value;

        if (targetTier < currentTier)
        {
            return $"Target Tier: tier downgrade not allowed: cannot go from tier {currentTier} to tier {targetTier}. Escalation must be monotonic.";
        }

        if (targetTier == currentTier && request.Action.Reason?.Contains("retry", StringComparison.OrdinalIgnoreCase) != true)
        {
            return $"Target Tier: same-tier re-entry requires 'retry' in action.reason. Current tier: {currentTier}";
        }

        if (targetTier > currentTier + 1)
        {
            return $"Target Tier: tier skip not allowed: cannot go from tier {currentTier} to tier {targetTier}. Must escalate one tier at a time.";
        }

        return "Target Tier: invalid tier transition";
    }
}
