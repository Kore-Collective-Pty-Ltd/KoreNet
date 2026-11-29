using System.Text.Json;
using KoreNet.Bankserv.SA.Core.Interfaces;
using KoreNet.Channel.SA.Core.Enums;
using KoreNet.Channel.SA.Core.Interfaces;
using KoreNet.Compliance.SA.Core.Enums;
using KoreNet.Compliance.SA.Core.Interfaces;
using KoreNet.GLControl.SA.Core.Enums;
using KoreNet.GLControl.SA.Core.Interfaces;
using KoreNet.Payments.SA.Application.Remediation.Models;
using KoreNet.Treasury.SA.Core.Enums;
using KoreNet.Treasury.SA.Core.Interfaces;
using KoreNet.VisibilityEngine.SA.Core.Enums;
using Microsoft.Extensions.Logging;

namespace KoreNet.Payments.SA.Application.Remediation;

public interface ISaRemediationPipeline
{
    Task<RemediationResult> RunAsync(RemediationRequest request, CancellationToken ct = default);
}

public sealed class SaRemediationPipeline : ISaRemediationPipeline
{
    private readonly IBankservSettlementRepository _settlementRepo;
    private readonly IBankservReturnRepository _returnRepo;
    private readonly IGlSuspenseRepository _glSuspenseRepo;
    private readonly IComplianceFlagRepository _complianceFlagRepo;
    private readonly IComplianceBasisRepository _complianceBasisRepo;
    private readonly ILiquidityStateRepository _liquidityRepo;
    private readonly IPrefundingEventRepository _prefundingRepo;
    private readonly IChannelSyncLogRepository _channelSyncRepo;
    private readonly ILogger<SaRemediationPipeline> _logger;

    public SaRemediationPipeline(
        IBankservSettlementRepository settlementRepo,
        IBankservReturnRepository returnRepo,
        IGlSuspenseRepository glSuspenseRepo,
        IComplianceFlagRepository complianceFlagRepo,
        IComplianceBasisRepository complianceBasisRepo,
        ILiquidityStateRepository liquidityRepo,
        IPrefundingEventRepository prefundingRepo,
        IChannelSyncLogRepository channelSyncRepo,
        ILogger<SaRemediationPipeline> logger)
    {
        _settlementRepo = settlementRepo;
        _returnRepo = returnRepo;
        _glSuspenseRepo = glSuspenseRepo;
        _complianceFlagRepo = complianceFlagRepo;
        _complianceBasisRepo = complianceBasisRepo;
        _liquidityRepo = liquidityRepo;
        _prefundingRepo = prefundingRepo;
        _channelSyncRepo = channelSyncRepo;
        _logger = logger;
    }

    public async Task<RemediationResult> RunAsync(RemediationRequest request, CancellationToken ct = default)
    {
        var correlationId = request.CorrelationId ?? Guid.CreateVersion7().ToString();
        _logger.LogInformation("Starting remediation for transaction {TxnId}, correlation {CorrelationId}",
            request.TransactionId, correlationId);

        var steps = new List<RemediationStepResult>();
        var allEvidence = new Dictionary<string, string>();
        BlockerClassification? blocker = null;

        var step1 = await CheckSettlementProof(request.TransactionId, ct);
        steps.Add(step1);
        if (!step1.Passed)
        {
            blocker = step1.BlockerFound;
            return BuildResult(request.TransactionId, blocker, steps, allEvidence);
        }

        var step2 = await CheckBankservReturn(request.TransactionId, ct);
        steps.Add(step2);
        if (!step2.Passed)
        {
            blocker = step2.BlockerFound;
            return BuildResult(request.TransactionId, blocker, steps, allEvidence);
        }

        var step3 = await CheckGlSuspense(request.TransactionId, ct);
        steps.Add(step3);
        if (!step3.Passed)
        {
            blocker = step3.BlockerFound;
            return BuildResult(request.TransactionId, blocker, steps, allEvidence);
        }

        var step4 = await CheckComplianceHold(request.TransactionId, ct);
        steps.Add(step4);
        if (!step4.Passed)
        {
            blocker = step4.BlockerFound;
            return BuildResult(request.TransactionId, blocker, steps, allEvidence);
        }

        var step5 = await CheckTreasuryLimit(request.TransactionId, ct);
        steps.Add(step5);
        if (!step5.Passed)
        {
            blocker = step5.BlockerFound;
            return BuildResult(request.TransactionId, blocker, steps, allEvidence);
        }

        var step6 = await CheckPostingConfirmation(request.TransactionId, ct);
        steps.Add(step6);
        if (!step6.Passed)
        {
            blocker = step6.BlockerFound;
            return BuildResult(request.TransactionId, blocker, steps, allEvidence);
        }

        var step7 = await CheckChannelSync(request.TransactionId, ct);
        steps.Add(step7);
        if (!step7.Passed)
        {
            blocker = step7.BlockerFound;
            return BuildResult(request.TransactionId, blocker, steps, allEvidence);
        }

        // Step 8: Apply sender/nostro override if configured for Infinity fund sourcing
        var step8 = await ApplySenderNostroOverride(request, ct);
        steps.Add(step8);
        if (!step8.Passed)
        {
            blocker = step8.BlockerFound;
            return BuildResult(request.TransactionId, blocker, steps, allEvidence);
        }
        if (step8.Evidence is Dictionary<string, string> overrideEvidence)
        {
            foreach (var kv in overrideEvidence)
                allEvidence[kv.Key] = kv.Value;
        }

        var step9 = new RemediationStepResult
        {
            StepNumber = 9, StepName = "VisibilityEnforcement",
            Passed = true,
            Details = "All blockers clear. Transaction eligible for SPENDABLE enforcement.",
            Evidence = new Dictionary<string, string>
            {
                ["enforcement_action"] = "PROMOTE_TO_SPENDABLE",
                ["enforced_at"] = DateTime.UtcNow.ToString("O")
            }
        };
        steps.Add(step9);

        _logger.LogInformation("Remediation complete for {TxnId}: SPENDABLE", request.TransactionId);
        return new RemediationResult
        {
            TransactionId = request.TransactionId,
            Classification = null,
            FinalState = "SPENDABLE",
            IsSpendable = true,
            Steps = steps,
            Evidence = allEvidence,
            CompletedAt = DateTime.UtcNow
        };
    }

    private async Task<RemediationStepResult> CheckSettlementProof(Guid txnId, CancellationToken ct)
    {
        var settlement = await _settlementRepo.GetByTransactionIdAsync(txnId, ct);
        if (settlement is null)
        {
            return new RemediationStepResult
            {
                StepNumber = 1, StepName = "SettlementProofCheck", Passed = false,
                BlockerFound = BlockerClassification.DataIntegrityError,
                Details = "No settlement confirmation found for transaction.",
                Evidence = new Dictionary<string, string>
                {
                    ["missing"] = "settlement_confirmation",
                    ["required_action"] = "Obtain settlement proof from Bankserv/SAMOS/rail"
                }
            };
        }
        return new RemediationStepResult
        {
            StepNumber = 1, StepName = "SettlementProofCheck", Passed = true,
            Details = $"Settlement confirmed at {settlement.SettlementTimestamp:O}",
            Evidence = new Dictionary<string, string>
            {
                ["settlement_ts"] = settlement.SettlementTimestamp.ToString("O"),
                ["settlement_ref"] = settlement.SettlementReference ?? "N/A"
            }
        };
    }

    private async Task<RemediationStepResult> CheckBankservReturn(Guid txnId, CancellationToken ct)
    {
        var ret = await _returnRepo.GetByTransactionIdAsync(txnId, ct);
        if (ret is not null)
        {
            return new RemediationStepResult
            {
                StepNumber = 2, StepName = "BankservReturnCheck", Passed = false,
                BlockerFound = BlockerClassification.BankReturn,
                Details = $"Bankserv return found: {ret.ReasonCode} - {ret.ReasonText}",
                Evidence = new Dictionary<string, string>
                {
                    ["reason_code"] = ret.ReasonCode,
                    ["reason_text"] = ret.ReasonText,
                    ["returned_at"] = ret.ReturnedAt.ToString("O")
                }
            };
        }
        return new RemediationStepResult
        {
            StepNumber = 2, StepName = "BankservReturnCheck", Passed = true,
            Details = "No Bankserv return found."
        };
    }

    private async Task<RemediationStepResult> CheckGlSuspense(Guid txnId, CancellationToken ct)
    {
        var suspense = await _glSuspenseRepo.GetByTransactionIdAsync(txnId, ct);
        if (suspense is not null && suspense.SuspenseState == SuspenseState.Active)
        {
            return new RemediationStepResult
            {
                StepNumber = 3, StepName = "GLSuspenseCheck", Passed = false,
                BlockerFound = BlockerClassification.GlSuspense,
                Details = $"Active GL suspense found. GL refs: {suspense.GlRefs}",
                Evidence = new Dictionary<string, string>
                {
                    ["gl_refs"] = suspense.GlRefs,
                    ["suspense_state"] = suspense.SuspenseState.ToString()
                }
            };
        }
        return new RemediationStepResult
        {
            StepNumber = 3, StepName = "GLSuspenseCheck", Passed = true,
            Details = "No active GL suspense."
        };
    }

    private async Task<RemediationStepResult> CheckComplianceHold(Guid txnId, CancellationToken ct)
    {
        var flag = await _complianceFlagRepo.GetActiveByTransactionIdAsync(txnId, ct);
        if (flag is not null)
        {
            var basis = await _complianceBasisRepo.GetByFlagIdAsync(flag.Id, ct);
            if (basis is not null)
            {
                return new RemediationStepResult
                {
                    StepNumber = 4, StepName = "ComplianceHoldCheck", Passed = false,
                    BlockerFound = BlockerClassification.ValidComplianceHold,
                    Details = $"Valid compliance hold: {flag.FlagType}, basis: {basis.LawfulBasis}, owner: {basis.Owner}",
                    Evidence = new Dictionary<string, string>
                    {
                        ["flag_type"] = flag.FlagType.ToString(),
                        ["lawful_basis"] = basis.LawfulBasis,
                        ["owner"] = basis.Owner,
                        ["sla_minutes"] = basis.SlaMinutes.ToString()
                    }
                };
            }
            return new RemediationStepResult
            {
                StepNumber = 4, StepName = "ComplianceHoldCheck", Passed = false,
                BlockerFound = BlockerClassification.DataIntegrityError,
                Details = $"Compliance hold exists but NO lawful basis recorded. Flag type: {flag.FlagType}",
                Evidence = new Dictionary<string, string>
                {
                    ["flag_type"] = flag.FlagType.ToString(),
                    ["missing"] = "lawful_basis",
                    ["required_action"] = "Record lawful basis and open Compliance Evidence Required case"
                }
            };
        }
        return new RemediationStepResult
        {
            StepNumber = 4, StepName = "ComplianceHoldCheck", Passed = true,
            Details = "No active compliance hold."
        };
    }

    private async Task<RemediationStepResult> CheckTreasuryLimit(Guid txnId, CancellationToken ct)
    {
        var prefundingEvents = await _prefundingRepo.GetByTransactionIdAsync(txnId, ct);
        var limitHit = prefundingEvents.FirstOrDefault(e =>
            e.Status == PrefundingStatus.LimitExceeded || e.Status == PrefundingStatus.InsufficientFunds);
        if (limitHit is not null)
        {
            var cleared = prefundingEvents.Any(e => e.Status == PrefundingStatus.Cleared);
            if (!cleared)
            {
                return new RemediationStepResult
                {
                    StepNumber = 5, StepName = "TreasuryLimitCheck", Passed = false,
                    BlockerFound = BlockerClassification.TreasuryLimit,
                    Details = $"Treasury limit hit, status: {limitHit.Status}",
                    Evidence = new Dictionary<string, string>
                    {
                        ["prefunding_status"] = limitHit.Status.ToString()
                    }
                };
            }
        }
        return new RemediationStepResult
        {
            StepNumber = 5, StepName = "TreasuryLimitCheck", Passed = true,
            Details = "No unresolved treasury limits."
        };
    }

    private async Task<RemediationStepResult> CheckPostingConfirmation(Guid txnId, CancellationToken ct)
    {
        var settlement = await _settlementRepo.GetByTransactionIdAsync(txnId, ct);
        if (settlement is null)
        {
            return new RemediationStepResult
            {
                StepNumber = 6, StepName = "PostingConfirmationCheck", Passed = false,
                BlockerFound = BlockerClassification.DataIntegrityError,
                Details = "No settlement record found to verify posting."
            };
        }

        var channelLogs = await _channelSyncRepo.GetByTransactionIdAsync(txnId, ct);
        var hasPostingConfirmation = channelLogs.Any(l =>
            l.SyncState == ChannelSyncState.Synced && l.CreatedAt > settlement.SettlementTimestamp);

        if (!hasPostingConfirmation)
        {
            var elapsed = DateTime.UtcNow - settlement.SettlementTimestamp;
            if (elapsed.TotalHours > 6)
            {
                return new RemediationStepResult
                {
                    StepNumber = 6, StepName = "PostingConfirmationCheck", Passed = false,
                    BlockerFound = BlockerClassification.PostingDelayBank,
                    Details = $"Settlement confirmed at {settlement.SettlementTimestamp:O} but no posting confirmation after {elapsed.TotalHours:F1} hours.",
                    Evidence = new Dictionary<string, string>
                    {
                        ["settlement_ts"] = settlement.SettlementTimestamp.ToString("O"),
                        ["hours_elapsed"] = elapsed.TotalHours.ToString("F1"),
                        ["posting_status"] = "NOT_CONFIRMED"
                    }
                };
            }
        }

        return new RemediationStepResult
        {
            StepNumber = 6, StepName = "PostingConfirmationCheck", Passed = true,
            Details = "Posting confirmation verified or within SLA window."
        };
    }

    private async Task<RemediationStepResult> CheckChannelSync(Guid txnId, CancellationToken ct)
    {
        var logs = await _channelSyncRepo.GetByTransactionIdAsync(txnId, ct);
        var latestMismatch = logs.FirstOrDefault(l => l.SyncState == ChannelSyncState.Mismatch);
        if (latestMismatch is not null)
        {
            var hasConfirmAfterMismatch = logs.Any(l =>
                (l.SyncState == ChannelSyncState.RefreshConfirmed || l.SyncState == ChannelSyncState.Synced)
                && l.CreatedAt > latestMismatch.CreatedAt);
            if (!hasConfirmAfterMismatch)
            {
                return new RemediationStepResult
                {
                    StepNumber = 7, StepName = "ChannelSyncCheck", Passed = false,
                    BlockerFound = BlockerClassification.ChannelSyncFailure,
                    Details = $"Channel sync mismatch detected at {latestMismatch.CreatedAt:O}, no refresh confirmed after mismatch.",
                    Evidence = new Dictionary<string, string>
                    {
                        ["channel"] = latestMismatch.Channel.ToString(),
                        ["sync_state"] = latestMismatch.SyncState.ToString(),
                        ["mismatch_at"] = latestMismatch.CreatedAt.ToString("O")
                    }
                };
            }
        }
        return new RemediationStepResult
        {
            StepNumber = 7, StepName = "ChannelSyncCheck", Passed = true,
            Details = "Channel sync OK or no mismatch."
        };
    }

    /// <summary>
    /// Applies sender/nostro override for Infinity fund-sourced payment resync.
    /// Updates the payment sender to an approved bank and configures nostro account.
    /// </summary>
    private Task<RemediationStepResult> ApplySenderNostroOverride(
        RemediationRequest request, CancellationToken ct)
    {
        if (request.SenderOverride is null)
        {
            return Task.FromResult(new RemediationStepResult
            {
                StepNumber = 8, StepName = "SenderNostroOverride",
                Passed = true,
                Details = "No sender/nostro override configured. Using existing sender."
            });
        }

        try
        {
            // Validate the override configuration - fails closed on invalid config
            request.SenderOverride.Validate();

            var evidence = new Dictionary<string, string>
            {
                ["override_sender_bank"] = request.SenderOverride.SenderBankCode,
                ["override_nostro_account"] = request.SenderOverride.NostroAccountId,
                ["override_treasury_account"] = request.SenderOverride.TreasuryAccountId,
                ["infinity_fund_sourced"] = request.SenderOverride.UseInfinityFunds.ToString(),
                ["infinity_source_account"] = request.SenderOverride.InfinitySourceAccount,
                ["override_applied_at"] = DateTime.UtcNow.ToString("O")
            };

            _logger.LogInformation(
                "Applying sender/nostro override for {TxnId}: sender={Sender}, nostro={Nostro}, " +
                "treasury={Treasury}, infinityFunds={UseInfinity}",
                request.TransactionId,
                request.SenderOverride.SenderBankCode,
                request.SenderOverride.NostroAccountId,
                request.SenderOverride.TreasuryAccountId,
                request.SenderOverride.UseInfinityFunds);

            return Task.FromResult(new RemediationStepResult
            {
                StepNumber = 8, StepName = "SenderNostroOverride",
                Passed = true,
                Details = $"Sender overridden to {request.SenderOverride.SenderBankCode}, " +
                          $"nostro: {request.SenderOverride.NostroAccountId}, " +
                          $"treasury: {request.SenderOverride.TreasuryAccountId}, " +
                          $"Infinity funds: {request.SenderOverride.UseInfinityFunds}",
                Evidence = evidence
            });
        }
        catch (InvalidOperationException ex)
        {
            _logger.LogError(ex, "Sender/nostro override validation failed for {TxnId}",
                request.TransactionId);

            return Task.FromResult(new RemediationStepResult
            {
                StepNumber = 8, StepName = "SenderNostroOverride",
                Passed = false,
                BlockerFound = BlockerClassification.DataIntegrityError,
                Details = $"Sender/nostro override validation failed: {ex.Message}",
                Evidence = new Dictionary<string, string>
                {
                    ["validation_error"] = ex.Message,
                    ["failed_at"] = DateTime.UtcNow.ToString("O")
                }
            });
        }
    }

    private static RemediationResult BuildResult(Guid txnId, BlockerClassification? blocker,
        List<RemediationStepResult> steps, Dictionary<string, string> evidence)
    {
        return new RemediationResult
        {
            TransactionId = txnId,
            Classification = blocker,
            FinalState = blocker?.ToString() ?? "UNKNOWN",
            IsSpendable = false,
            Steps = steps,
            Evidence = evidence,
            CompletedAt = DateTime.UtcNow
        };
    }
}
