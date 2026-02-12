using System;
using System.Collections.Generic;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Sentinel.ForceClear.Domain.Models;
using Sentinel.ForceClear.Domain.Rules;
using Sentinel.ForceClear.Infrastructure.Adapters;
using Sentinel.ForceClear.Infrastructure.BlobStorage;
using Sentinel.ForceClear.Infrastructure.CosmosDb;
using Sentinel.ForceClear.Infrastructure.ServiceBus;

namespace Sentinel.ForceClear.Application.Services;

/// <summary>
/// Core Sentinel Force Clear service implementing the main business logic
/// </summary>
public interface ISentinelForceClearService
{
    Task<EvaluateResult> EvaluateAsync(FundEvent fundEvent);
    Task<AppendEvidenceResult> AppendEvidenceAsync(string decisionId, string eventId, string evidenceType, byte[] payload, string contentType, Dictionary<string, object>? metadata = null);
    Task<EvidencePackage> PackageEvidenceAsync(string decisionId, bool includePdfLayout = true, bool includeZip = true);
    Task<DispatchClearanceResult> DispatchClearanceAsync(string decisionId, string bankName, string accountNumber, List<ClearanceAction> actions, string lickSignature, string userApprovalId);
    Task<Decision?> GetDecisionAsync(string decisionId);
    Task<MerkleRootRecord?> GetMerkleRootAsync(DateTime periodStart, DateTime periodEnd);
}

/// <summary>
/// Implementation of the Sentinel Force Clear service
/// </summary>
public class SentinelForceClearServiceImpl : ISentinelForceClearService
{
    private readonly ILogger<SentinelForceClearServiceImpl> _logger;
    private readonly RuleEngine _ruleEngine;
    private readonly TuningPackLoader _tuningPackLoader;
    private readonly IDecisionRepository _decisionRepository;
    private readonly IEvidenceRepository _evidenceRepository;
    private readonly IMerkleRootRepository _merkleRootRepository;
    private readonly IBlobStorageService _blobStorageService;
    private readonly IServiceBusPublisher _serviceBusPublisher;
    private readonly IBankAdapterFactory _bankAdapterFactory;

    public SentinelForceClearServiceImpl(
        ILogger<SentinelForceClearServiceImpl> logger,
        RuleEngine ruleEngine,
        TuningPackLoader tuningPackLoader,
        IDecisionRepository decisionRepository,
        IEvidenceRepository evidenceRepository,
        IMerkleRootRepository merkleRootRepository,
        IBlobStorageService blobStorageService,
        IServiceBusPublisher serviceBusPublisher,
        IBankAdapterFactory bankAdapterFactory)
    {
        _logger = logger;
        _ruleEngine = ruleEngine;
        _tuningPackLoader = tuningPackLoader;
        _decisionRepository = decisionRepository;
        _evidenceRepository = evidenceRepository;
        _merkleRootRepository = merkleRootRepository;
        _blobStorageService = blobStorageService;
        _serviceBusPublisher = serviceBusPublisher;
        _bankAdapterFactory = bankAdapterFactory;
    }

    /// <summary>
    /// Evaluate a fund event for suppression triggers
    /// </summary>
    public async Task<EvaluateResult> EvaluateAsync(FundEvent fundEvent)
    {
        _logger.LogInformation("Evaluating fund event {EventId} for bank {BankName}", fundEvent.EventId, fundEvent.BankName);

        try
        {
            // Get tuning pack for the bank
            var tuningPack = _tuningPackLoader.GetPack(fundEvent.BankName);

            // Evaluate rules
            var ruleResult = _ruleEngine.Evaluate(fundEvent, tuningPack);

            // Create decision
            var decision = new Decision
            {
                EventId = fundEvent.EventId,
                BankName = fundEvent.BankName,
                AccountNumber = fundEvent.AccountNumber,
                AccountType = fundEvent.AccountType,
                KoreId = fundEvent.KoreId,
                Uetr = fundEvent.Uetr,
                Trn = fundEvent.Trn,
                Amount = fundEvent.Amount,
                Currency = fundEvent.Currency,
                Classification = ruleResult.PrimaryClassification,
                FundStatus = ruleResult.FundStatus,
                TriggeredRules = ruleResult.TriggeredRules,
                RequiredActions = ruleResult.RequiredActions,
                CorrelationId = fundEvent.CorrelationId
            };

            // Determine outcome based on rules triggered
            if (ruleResult.HasTriggeredRules)
            {
                // Rules triggered - needs clearance
                decision.Outcome = OutcomeType.Unspecified; // Will be set after clearance
            }
            else
            {
                // No rules triggered - already cleared
                decision.Outcome = OutcomeType.Cleared;
            }

            // Save decision to Cosmos DB
            await _decisionRepository.CreateAsync(decision);

            // Append initial evidence
            var evidencePayload = JsonSerializer.SerializeToUtf8Bytes(new
            {
                fundEvent,
                ruleResult,
                evaluatedAt = DateTime.UtcNow
            });

            var evidenceResult = await AppendEvidenceAsync(
                decision.Id,
                fundEvent.EventId,
                "EVALUATION",
                evidencePayload,
                "application/json");

            decision.EvidenceIds.Add(evidenceResult.EvidenceId);
            await _decisionRepository.UpdateAsync(decision);

            // Publish decision to Service Bus
            await _serviceBusPublisher.PublishDecisionAsync(decision);

            _logger.LogInformation("Evaluation complete for {EventId}: Classification={Classification}, Outcome={Outcome}, TriggeredRules={RuleCount}",
                fundEvent.EventId, decision.Classification, decision.Outcome, decision.TriggeredRules.Count);

            return new EvaluateResult
            {
                Success = true,
                DecisionId = decision.Id,
                Classification = decision.Classification,
                Outcome = decision.Outcome,
                FundStatus = decision.FundStatus,
                TriggeredRules = decision.TriggeredRules,
                RequiredActions = decision.RequiredActions,
                EvidenceHash = evidenceResult.Hash
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error evaluating fund event {EventId}", fundEvent.EventId);
            return new EvaluateResult
            {
                Success = false,
                ErrorMessage = ex.Message
            };
        }
    }

    /// <summary>
    /// Append evidence record to the tamper-evident log
    /// </summary>
    public async Task<AppendEvidenceResult> AppendEvidenceAsync(
        string decisionId,
        string eventId,
        string evidenceType,
        byte[] payload,
        string contentType,
        Dictionary<string, object>? metadata = null)
    {
        _logger.LogInformation("Appending evidence for decision {DecisionId}, type {EvidenceType}", decisionId, evidenceType);

        try
        {
            // Get the last evidence record for chain integrity
            var lastEvidence = await _evidenceRepository.GetLastByDecisionIdAsync(decisionId);
            var prevHash = lastEvidence?.Hash ?? "GENESIS";
            var sequenceNumber = (lastEvidence?.SequenceNumber ?? 0) + 1;

            // Compute payload hash
            var payloadHash = EvidenceRecord.ComputePayloadHash(payload);

            // Upload payload to blob storage
            var blobUri = await _blobStorageService.UploadEvidenceAsync(decisionId, eventId, evidenceType, payload, contentType);

            // Create evidence record
            var evidence = new EvidenceRecord
            {
                DecisionId = decisionId,
                EventId = eventId,
                EvidenceType = evidenceType,
                ContentType = contentType,
                PayloadHash = payloadHash,
                BlobUri = blobUri,
                SequenceNumber = sequenceNumber,
                PrevHash = prevHash,
                Metadata = metadata ?? new Dictionary<string, object>()
            };

            // Compute hash (includes prevHash for chain integrity)
            evidence.Hash = evidence.ComputeHash();

            // Save to Cosmos DB
            await _evidenceRepository.CreateAsync(evidence);

            // Publish evidence event to Service Bus
            await _serviceBusPublisher.PublishEvidenceEventAsync(evidence);

            _logger.LogInformation("Evidence appended: {EvidenceId}, Hash={Hash}, Sequence={Sequence}",
                evidence.Id, evidence.Hash, evidence.SequenceNumber);

            return new AppendEvidenceResult
            {
                Success = true,
                EvidenceId = evidence.Id,
                Hash = evidence.Hash,
                PrevHash = evidence.PrevHash,
                SequenceNumber = evidence.SequenceNumber
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error appending evidence for decision {DecisionId}", decisionId);
            return new AppendEvidenceResult
            {
                Success = false,
                ErrorMessage = ex.Message
            };
        }
    }

    /// <summary>
    /// Package evidence for regulator submission
    /// </summary>
    public async Task<EvidencePackage> PackageEvidenceAsync(string decisionId, bool includePdfLayout = true, bool includeZip = true)
    {
        _logger.LogInformation("Packaging evidence for decision {DecisionId}", decisionId);

        var decision = await _decisionRepository.GetByIdAsync(decisionId);
        if (decision == null)
        {
            throw new InvalidOperationException($"Decision not found: {decisionId}");
        }

        var evidenceRecords = await _evidenceRepository.GetByDecisionIdAsync(decisionId);

        // Build merkle root from evidence hashes
        var hashes = evidenceRecords.Select(e => e.Hash).ToList();
        var merkleRoot = MerkleTreeBuilder.BuildMerkleRoot(hashes);

        var package = new EvidencePackage
        {
            DecisionId = decisionId,
            Decision = decision,
            EvidenceRecords = evidenceRecords.ToList(),
            MerkleRoot = merkleRoot
        };

        // Compute package hash
        var packageJson = JsonSerializer.Serialize(package);
        package.PackageHash = EvidenceRecord.ComputePayloadHash(System.Text.Encoding.UTF8.GetBytes(packageJson));

        _logger.LogInformation("Evidence package created: {PackageId}, MerkleRoot={MerkleRoot}, EvidenceCount={Count}",
            package.PackageId, package.MerkleRoot, package.EvidenceRecords.Count);

        return package;
    }

    /// <summary>
    /// Dispatch clearance commands to bank adapters
    /// </summary>
    public async Task<DispatchClearanceResult> DispatchClearanceAsync(
        string decisionId,
        string bankName,
        string accountNumber,
        List<ClearanceAction> actions,
        string lickSignature,
        string userApprovalId)
    {
        _logger.LogInformation("Dispatching clearance for decision {DecisionId} to bank {BankName}", decisionId, bankName);

        try
        {
            var decision = await _decisionRepository.GetByIdAsync(decisionId);
            if (decision == null)
            {
                return new DispatchClearanceResult
                {
                    Success = false,
                    ErrorMessage = $"Decision not found: {decisionId}"
                };
            }

            // Get tuning pack for validation
            var tuningPack = _tuningPackLoader.GetPack(bankName);

            // Validate LICK signature if required
            if (tuningPack.RequireLickSignature && string.IsNullOrEmpty(lickSignature))
            {
                return new DispatchClearanceResult
                {
                    Success = false,
                    ErrorMessage = "LICK signature required but not provided"
                };
            }

            // Validate user approval if required
            if (tuningPack.RequireUserApproval && string.IsNullOrEmpty(userApprovalId))
            {
                return new DispatchClearanceResult
                {
                    Success = false,
                    ErrorMessage = "User approval required but not provided"
                };
            }

            // Create clearance command
            var command = new ClearanceCommand
            {
                DecisionId = decisionId,
                BankName = bankName,
                AccountNumber = accountNumber,
                Actions = actions,
                LickSignature = lickSignature,
                UserApprovalId = userApprovalId,
                CorrelationId = decision.CorrelationId
            };

            // Get bank adapter
            var adapter = _bankAdapterFactory.GetAdapter(bankName);

            // Execute clearance actions
            var actionResults = new List<ActionResult>();
            var allSuccess = true;

            foreach (var action in actions)
            {
                var result = await adapter.ExecuteActionAsync(command, action);
                actionResults.Add(result);
                if (!result.Success)
                {
                    allSuccess = false;
                }
            }

            // Update decision based on results
            if (allSuccess)
            {
                decision.Outcome = OutcomeType.Cleared;
                decision.ClearanceId = command.CommandId;
            }
            else
            {
                // Generate refusal record
                decision.Outcome = OutcomeType.Refusal;
                decision.RefusalRecord = new RefusalRecord
                {
                    DecisionMaker = "Bank Adapter",
                    Department = bankName,
                    LegalBasisCitation = "Clearance action failed",
                    Duration = "Indefinite",
                    Scope = accountNumber,
                    RegulatoryEscalationReady = true
                };
            }

            decision.UpdatedAt = DateTime.UtcNow;
            await _decisionRepository.UpdateAsync(decision);

            // Append clearance evidence
            var evidencePayload = JsonSerializer.SerializeToUtf8Bytes(new
            {
                command,
                actionResults,
                outcome = decision.Outcome,
                clearedAt = DateTime.UtcNow
            });

            await AppendEvidenceAsync(
                decisionId,
                decision.EventId,
                "CLEARANCE",
                evidencePayload,
                "application/json");

            // Publish clearance command to Service Bus
            await _serviceBusPublisher.PublishClearanceCommandAsync(command);

            _logger.LogInformation("Clearance dispatched for {DecisionId}: Outcome={Outcome}, Actions={ActionCount}",
                decisionId, decision.Outcome, actionResults.Count);

            return new DispatchClearanceResult
            {
                Success = allSuccess,
                ClearanceId = command.CommandId,
                Outcome = decision.Outcome,
                ActionResults = actionResults,
                RefusalRecord = decision.RefusalRecord
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error dispatching clearance for decision {DecisionId}", decisionId);
            return new DispatchClearanceResult
            {
                Success = false,
                ErrorMessage = ex.Message
            };
        }
    }

    /// <summary>
    /// Get decision by ID
    /// </summary>
    public async Task<Decision?> GetDecisionAsync(string decisionId)
    {
        return await _decisionRepository.GetByIdAsync(decisionId);
    }

    /// <summary>
    /// Get merkle root for a time period
    /// </summary>
    public async Task<MerkleRootRecord?> GetMerkleRootAsync(DateTime periodStart, DateTime periodEnd)
    {
        return await _merkleRootRepository.GetByPeriodAsync(periodStart, periodEnd);
    }
}

/// <summary>
/// Result of evaluation
/// </summary>
public class EvaluateResult
{
    public bool Success { get; set; }
    public string DecisionId { get; set; } = string.Empty;
    public ClassificationType Classification { get; set; }
    public OutcomeType Outcome { get; set; }
    public FundStatus FundStatus { get; set; }
    public List<string> TriggeredRules { get; set; } = new();
    public List<ClearanceAction> RequiredActions { get; set; } = new();
    public string EvidenceHash { get; set; } = string.Empty;
    public string? ErrorMessage { get; set; }
}

/// <summary>
/// Result of appending evidence
/// </summary>
public class AppendEvidenceResult
{
    public bool Success { get; set; }
    public string EvidenceId { get; set; } = string.Empty;
    public string Hash { get; set; } = string.Empty;
    public string PrevHash { get; set; } = string.Empty;
    public long SequenceNumber { get; set; }
    public string? ErrorMessage { get; set; }
}

/// <summary>
/// Result of dispatching clearance
/// </summary>
public class DispatchClearanceResult
{
    public bool Success { get; set; }
    public string ClearanceId { get; set; } = string.Empty;
    public OutcomeType Outcome { get; set; }
    public List<ActionResult> ActionResults { get; set; } = new();
    public RefusalRecord? RefusalRecord { get; set; }
    public string? ErrorMessage { get; set; }
}
