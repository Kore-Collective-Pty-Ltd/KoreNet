using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;

namespace Common.Fabric.Services
{
    /// <summary>
    /// Sovereign Layer (Layer 6) - Domain Authority - Version 1.0.0
    /// Makes KoreNet the canonical reference frame for settlement reality.
    /// 
    /// Core Capabilities:
    /// 1. Canonical definitions - define what "received", "posted", "settled", "visible", "final" mean
    /// 2. Truth APIs - authoritative queries about transaction state, ownership, stalls, responsibility
    /// 3. Dispute resolution - system state as arbiter, no external narrative overrides
    /// 4. Rule evolution - validate new rules for coherence before adoption
    /// 
    /// The domain aligns to KoreNet because no other reference frame remains coherent.
    /// </summary>
    public interface ISovereignLayerService
    {
        /// <summary>
        /// Define a canonical state in the settlement domain.
        /// </summary>
        Task<CanonicalDefinitionResult> DefineCanonicalStateAsync(CanonicalStateDefinition definition, CancellationToken ct = default);

        /// <summary>
        /// Get all canonical state definitions.
        /// </summary>
        Task<CanonicalDefinitionsResult> GetCanonicalDefinitionsAsync(CancellationToken ct = default);

        /// <summary>
        /// Truth API: Query if a transaction is settled.
        /// </summary>
        Task<TruthQueryResult> QueryIsTransactionSettledAsync(string transactionId, CancellationToken ct = default);

        /// <summary>
        /// Truth API: Query fund ownership.
        /// </summary>
        Task<TruthQueryResult> QueryFundOwnershipAsync(string fundId, CancellationToken ct = default);

        /// <summary>
        /// Truth API: Query where a transaction stalled.
        /// </summary>
        Task<TruthQueryResult> QueryWhereDidStallAsync(string transactionId, CancellationToken ct = default);

        /// <summary>
        /// Truth API: Query who is responsible for a transaction state.
        /// </summary>
        Task<TruthQueryResult> QueryWhoIsResponsibleAsync(string transactionId, CancellationToken ct = default);

        /// <summary>
        /// Truth API: Get authoritative transaction state.
        /// </summary>
        Task<AuthoritativeStateResult> GetAuthoritativeStateAsync(string transactionId, CancellationToken ct = default);

        /// <summary>
        /// Resolve a dispute using system state as arbiter.
        /// </summary>
        Task<DisputeResolutionResult> ResolveDisputeAsync(DisputeResolutionRequest request, CancellationToken ct = default);

        /// <summary>
        /// Validate a new rule for coherence before adoption.
        /// </summary>
        Task<RuleValidationResult> ValidateRuleForCoherenceAsync(RuleDefinition rule, CancellationToken ct = default);

        /// <summary>
        /// Evolve rules with coherence validation.
        /// </summary>
        Task<RuleEvolutionResult> EvolveRulesAsync(List<RuleDefinition> newRules, CancellationToken ct = default);

        /// <summary>
        /// Get the current domain authority status.
        /// </summary>
        Task<DomainAuthorityStatusResult> GetDomainAuthorityStatusAsync(CancellationToken ct = default);

        /// <summary>
        /// Assert domain sovereignty over a transaction.
        /// </summary>
        Task<SovereignDomainAssertionResult> AssertSovereigntyAsync(SovereignDomainAssertionRequest request, CancellationToken ct = default);
    }

    public class SovereignLayerService : ISovereignLayerService
    {
        private readonly ILogger<SovereignLayerService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IFoundationalInvariantsLayerService _filService;

        // Canonical state definitions
        private readonly ConcurrentDictionary<string, CanonicalState> _canonicalStates;

        // Transaction state registry (authoritative source of truth)
        private readonly ConcurrentDictionary<string, TransactionState> _transactionStates;

        // Fund ownership registry
        private readonly ConcurrentDictionary<string, FundOwnership> _fundOwnership;

        // Rule registry
        private readonly ConcurrentDictionary<string, RuleRecord> _rules;

        // Dispute registry
        private readonly ConcurrentDictionary<string, DisputeRecord> _disputes;

        // Sovereignty assertions
        private readonly ConcurrentDictionary<string, SovereigntyAssertion> _sovereigntyAssertions;

        public SovereignLayerService(
            ILogger<SovereignLayerService> logger,
            IAuditTrail auditTrail,
            IFoundationalInvariantsLayerService filService)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _filService = filService;

            _canonicalStates = new ConcurrentDictionary<string, CanonicalState>();
            _transactionStates = new ConcurrentDictionary<string, TransactionState>();
            _fundOwnership = new ConcurrentDictionary<string, FundOwnership>();
            _rules = new ConcurrentDictionary<string, RuleRecord>();
            _disputes = new ConcurrentDictionary<string, DisputeRecord>();
            _sovereigntyAssertions = new ConcurrentDictionary<string, SovereigntyAssertion>();

            InitializeCanonicalStates();
            _logger.LogInformation("SOVEREIGN LAYER: Initialized - Domain Authority active");
        }

        private void InitializeCanonicalStates()
        {
            // Define the canonical settlement states
            var canonicalStates = new List<CanonicalState>
            {
                new CanonicalState
                {
                    StateCode = "RECEIVED",
                    StateName = "Received",
                    Description = "Transaction has been received by the system and assigned a KoreID. The sender's intent is recorded but no value movement has occurred.",
                    Preconditions = new List<string> { "Valid identity", "Valid transaction format", "Compliance pre-check passed" },
                    Postconditions = new List<string> { "KoreID assigned", "Transaction logged", "Sender notified" },
                    IsTerminal = false,
                    AllowedTransitions = new List<string> { "ACKNOWLEDGED", "REJECTED" },
                    DefinedAt = DateTime.UtcNow
                },
                new CanonicalState
                {
                    StateCode = "ACKNOWLEDGED",
                    StateName = "Acknowledged",
                    Description = "Transaction has been acknowledged by the receiving party or intermediary. Value is in transit but not yet posted.",
                    Preconditions = new List<string> { "RECEIVED state completed", "Receiver identity verified", "Route established" },
                    Postconditions = new List<string> { "ACK recorded", "SLA timer started", "Escrow may be active" },
                    IsTerminal = false,
                    AllowedTransitions = new List<string> { "POSTED", "ESCALATED", "REJECTED" },
                    DefinedAt = DateTime.UtcNow
                },
                new CanonicalState
                {
                    StateCode = "POSTED",
                    StateName = "Posted",
                    Description = "Transaction has been posted to the receiver's ledger. Value is credited but may not yet be spendable.",
                    Preconditions = new List<string> { "ACKNOWLEDGED state completed", "Ledger write successful", "Compliance final check passed" },
                    Postconditions = new List<string> { "Ledger entry created", "Balance updated", "Visibility confirmed" },
                    IsTerminal = false,
                    AllowedTransitions = new List<string> { "VISIBLE", "SETTLED" },
                    DefinedAt = DateTime.UtcNow
                },
                new CanonicalState
                {
                    StateCode = "VISIBLE",
                    StateName = "Visible",
                    Description = "Transaction is visible to the receiver in their account. Value can be seen but spendability depends on settlement.",
                    Preconditions = new List<string> { "POSTED state completed", "UI/API visibility confirmed" },
                    Postconditions = new List<string> { "Receiver can view balance", "Transaction appears in history" },
                    IsTerminal = false,
                    AllowedTransitions = new List<string> { "SETTLED", "DEPENDABLE" },
                    DefinedAt = DateTime.UtcNow
                },
                new CanonicalState
                {
                    StateCode = "DEPENDABLE",
                    StateName = "Dependable",
                    Description = "Transaction value is dependable - can be used as collateral or for further transactions but not yet fully spendable.",
                    Preconditions = new List<string> { "VISIBLE state completed", "Risk assessment passed", "Partial settlement confirmed" },
                    Postconditions = new List<string> { "Value can be leveraged", "Conditional spendability" },
                    IsTerminal = false,
                    AllowedTransitions = new List<string> { "SETTLED", "AVAILABLE" },
                    DefinedAt = DateTime.UtcNow
                },
                new CanonicalState
                {
                    StateCode = "AVAILABLE",
                    StateName = "Available",
                    Description = "Transaction value is available for use. Spendability is enabled but final settlement may still be pending.",
                    Preconditions = new List<string> { "DEPENDABLE state completed", "Spendability switch enabled" },
                    Postconditions = new List<string> { "Funds can be spent", "Withdrawal enabled" },
                    IsTerminal = false,
                    AllowedTransitions = new List<string> { "SETTLED", "SPENDABLE" },
                    DefinedAt = DateTime.UtcNow
                },
                new CanonicalState
                {
                    StateCode = "SPENDABLE",
                    StateName = "Spendable",
                    Description = "Transaction value is fully spendable. All holds released, funds can be freely used.",
                    Preconditions = new List<string> { "AVAILABLE state completed", "All holds released", "Final compliance cleared" },
                    Postconditions = new List<string> { "Full spendability", "No restrictions" },
                    IsTerminal = false,
                    AllowedTransitions = new List<string> { "SETTLED", "FINAL" },
                    DefinedAt = DateTime.UtcNow
                },
                new CanonicalState
                {
                    StateCode = "SETTLED",
                    StateName = "Settled",
                    Description = "Transaction is fully settled. Interbank settlement complete, all parties reconciled.",
                    Preconditions = new List<string> { "Interbank settlement confirmed", "Nostro/Vostro reconciled", "All parties acknowledged" },
                    Postconditions = new List<string> { "Settlement finality", "Irrevocable transfer", "Audit trail complete" },
                    IsTerminal = false,
                    AllowedTransitions = new List<string> { "FINAL" },
                    DefinedAt = DateTime.UtcNow
                },
                new CanonicalState
                {
                    StateCode = "FINAL",
                    StateName = "Final",
                    Description = "Transaction has reached destination finality. No further state changes possible. This is the terminal state.",
                    Preconditions = new List<string> { "SETTLED state completed", "Destination finality switch enabled", "All escalations resolved" },
                    Postconditions = new List<string> { "Immutable state", "Cryptographic proof generated", "Archived" },
                    IsTerminal = true,
                    AllowedTransitions = new List<string>(),
                    DefinedAt = DateTime.UtcNow
                },
                new CanonicalState
                {
                    StateCode = "REJECTED",
                    StateName = "Rejected",
                    Description = "Transaction has been rejected. No value transfer occurred. Funds returned to sender if applicable.",
                    Preconditions = new List<string> { "Rejection reason documented", "Compliance or validation failure" },
                    Postconditions = new List<string> { "No value transferred", "Sender notified", "Rejection logged" },
                    IsTerminal = true,
                    AllowedTransitions = new List<string>(),
                    DefinedAt = DateTime.UtcNow
                },
                new CanonicalState
                {
                    StateCode = "ESCALATED",
                    StateName = "Escalated",
                    Description = "Transaction has been escalated due to SLA breach, compliance issue, or other trigger. Requires resolution.",
                    Preconditions = new List<string> { "Escalation trigger fired", "SLA breach or compliance flag" },
                    Postconditions = new List<string> { "Escalation logged", "Resolution workflow initiated" },
                    IsTerminal = false,
                    AllowedTransitions = new List<string> { "ACKNOWLEDGED", "POSTED", "REJECTED" },
                    DefinedAt = DateTime.UtcNow
                }
            };

            foreach (var state in canonicalStates)
            {
                _canonicalStates[state.StateCode] = state;
            }
        }

        public async Task<CanonicalDefinitionResult> DefineCanonicalStateAsync(
            CanonicalStateDefinition definition,
            CancellationToken ct = default)
        {
            var result = new CanonicalDefinitionResult
            {
                DefinitionId = $"SOV-DEF-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}",
                DefinedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation("SOVEREIGN: Defining canonical state {StateCode}", definition.StateCode);

                // Validate the state definition
                if (string.IsNullOrEmpty(definition.StateCode))
                {
                    result.Success = false;
                    result.Errors.Add("StateCode is required");
                    return result;
                }

                // Check for coherence with existing states
                foreach (var transition in definition.AllowedTransitions)
                {
                    if (!_canonicalStates.ContainsKey(transition) && transition != definition.StateCode)
                    {
                        result.Warnings.Add($"Transition target '{transition}' is not yet defined");
                    }
                }

                var canonicalState = new CanonicalState
                {
                    StateCode = definition.StateCode,
                    StateName = definition.StateName,
                    Description = definition.Description,
                    Preconditions = definition.Preconditions,
                    Postconditions = definition.Postconditions,
                    IsTerminal = definition.IsTerminal,
                    AllowedTransitions = definition.AllowedTransitions,
                    DefinedAt = DateTime.UtcNow
                };

                _canonicalStates[definition.StateCode] = canonicalState;

                result.StateCode = definition.StateCode;
                result.Success = true;

                _logger.LogInformation("SOVEREIGN: Canonical state {StateCode} defined successfully", definition.StateCode);

                await _auditTrail.LogAsync("CanonicalStateDefined", result);
                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SOVEREIGN: Failed to define canonical state");
                result.Success = false;
                result.Errors.Add($"Definition failed: {ex.Message}");
                return result;
            }
        }

        public async Task<CanonicalDefinitionsResult> GetCanonicalDefinitionsAsync(CancellationToken ct = default)
        {
            var result = new CanonicalDefinitionsResult
            {
                QueryId = $"SOV-DEFS-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}",
                QueriedAt = DateTime.UtcNow
            };

            try
            {
                result.Definitions = _canonicalStates.Values
                    .Select(s => new CanonicalStateInfo
                    {
                        StateCode = s.StateCode,
                        StateName = s.StateName,
                        Description = s.Description,
                        Preconditions = s.Preconditions,
                        Postconditions = s.Postconditions,
                        IsTerminal = s.IsTerminal,
                        AllowedTransitions = s.AllowedTransitions,
                        DefinedAt = s.DefinedAt
                    })
                    .OrderBy(s => GetStateOrder(s.StateCode))
                    .ToList();

                result.TotalDefinitions = result.Definitions.Count;
                result.TerminalStates = result.Definitions.Count(d => d.IsTerminal);
                result.Success = true;

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SOVEREIGN: Failed to get canonical definitions");
                result.Success = false;
                result.Errors.Add($"Query failed: {ex.Message}");
                return result;
            }
        }

        public async Task<TruthQueryResult> QueryIsTransactionSettledAsync(
            string transactionId,
            CancellationToken ct = default)
        {
            var result = new TruthQueryResult
            {
                QueryId = $"SOV-TRUTH-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}",
                QueriedAt = DateTime.UtcNow,
                QueryType = "IS_SETTLED",
                TransactionId = transactionId
            };

            try
            {
                _logger.LogInformation("SOVEREIGN: Truth query - Is transaction {TransactionId} settled?", transactionId);

                if (_transactionStates.TryGetValue(transactionId, out var state))
                {
                    var isSettled = state.CurrentState == "SETTLED" || state.CurrentState == "FINAL";
                    
                    result.Answer = isSettled ? "YES" : "NO";
                    result.Confidence = 1.0; // Authoritative answer
                    result.Evidence = new TruthEvidence
                    {
                        CurrentState = state.CurrentState,
                        StateTimestamp = state.LastUpdatedAt,
                        StateHistory = state.StateHistory,
                        CryptographicProof = GenerateStateProof(state)
                    };
                    result.Explanation = isSettled 
                        ? $"Transaction {transactionId} is in {state.CurrentState} state, which indicates settlement is complete."
                        : $"Transaction {transactionId} is in {state.CurrentState} state, which precedes settlement.";
                }
                else
                {
                    result.Answer = "UNKNOWN";
                    result.Confidence = 0.0;
                    result.Explanation = $"Transaction {transactionId} is not registered in the sovereign domain.";
                }

                result.IsAuthoritative = true;
                result.Success = true;

                await _auditTrail.LogAsync("TruthQuery", result);
                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SOVEREIGN: Truth query failed");
                result.Success = false;
                result.Errors.Add($"Query failed: {ex.Message}");
                return result;
            }
        }

        public async Task<TruthQueryResult> QueryFundOwnershipAsync(
            string fundId,
            CancellationToken ct = default)
        {
            var result = new TruthQueryResult
            {
                QueryId = $"SOV-TRUTH-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}",
                QueriedAt = DateTime.UtcNow,
                QueryType = "FUND_OWNERSHIP",
                TransactionId = fundId
            };

            try
            {
                _logger.LogInformation("SOVEREIGN: Truth query - Who owns fund {FundId}?", fundId);

                if (_fundOwnership.TryGetValue(fundId, out var ownership))
                {
                    result.Answer = ownership.CurrentOwner;
                    result.Confidence = 1.0;
                    result.Evidence = new TruthEvidence
                    {
                        CurrentState = "OWNED",
                        StateTimestamp = ownership.LastTransferAt,
                        OwnershipChain = ownership.OwnershipHistory,
                        CryptographicProof = GenerateOwnershipProof(ownership)
                    };
                    result.Explanation = $"Fund {fundId} is owned by {ownership.CurrentOwner} as of {ownership.LastTransferAt:O}.";
                }
                else
                {
                    result.Answer = "UNREGISTERED";
                    result.Confidence = 0.0;
                    result.Explanation = $"Fund {fundId} is not registered in the sovereign domain.";
                }

                result.IsAuthoritative = true;
                result.Success = true;

                await _auditTrail.LogAsync("TruthQuery", result);
                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SOVEREIGN: Truth query failed");
                result.Success = false;
                result.Errors.Add($"Query failed: {ex.Message}");
                return result;
            }
        }

        public async Task<TruthQueryResult> QueryWhereDidStallAsync(
            string transactionId,
            CancellationToken ct = default)
        {
            var result = new TruthQueryResult
            {
                QueryId = $"SOV-TRUTH-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}",
                QueriedAt = DateTime.UtcNow,
                QueryType = "WHERE_STALLED",
                TransactionId = transactionId
            };

            try
            {
                _logger.LogInformation("SOVEREIGN: Truth query - Where did transaction {TransactionId} stall?", transactionId);

                if (_transactionStates.TryGetValue(transactionId, out var state))
                {
                    if (state.IsStalled)
                    {
                        result.Answer = state.StallLocation ?? state.CurrentState;
                        result.Confidence = 1.0;
                        result.Evidence = new TruthEvidence
                        {
                            CurrentState = state.CurrentState,
                            StateTimestamp = state.LastUpdatedAt,
                            StallDetails = new StallDetails
                            {
                                StallLocation = state.StallLocation,
                                StallReason = state.StallReason,
                                StalledAt = state.StalledAt,
                                StalledDuration = state.StalledAt.HasValue ? DateTime.UtcNow - state.StalledAt.Value : TimeSpan.Zero
                            },
                            CryptographicProof = GenerateStateProof(state)
                        };
                        result.Explanation = $"Transaction {transactionId} stalled at {state.StallLocation} due to: {state.StallReason}";
                    }
                    else
                    {
                        result.Answer = "NOT_STALLED";
                        result.Confidence = 1.0;
                        result.Explanation = $"Transaction {transactionId} is not stalled. Current state: {state.CurrentState}";
                    }
                }
                else
                {
                    result.Answer = "UNKNOWN";
                    result.Confidence = 0.0;
                    result.Explanation = $"Transaction {transactionId} is not registered in the sovereign domain.";
                }

                result.IsAuthoritative = true;
                result.Success = true;

                await _auditTrail.LogAsync("TruthQuery", result);
                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SOVEREIGN: Truth query failed");
                result.Success = false;
                result.Errors.Add($"Query failed: {ex.Message}");
                return result;
            }
        }

        public async Task<TruthQueryResult> QueryWhoIsResponsibleAsync(
            string transactionId,
            CancellationToken ct = default)
        {
            var result = new TruthQueryResult
            {
                QueryId = $"SOV-TRUTH-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}",
                QueriedAt = DateTime.UtcNow,
                QueryType = "WHO_RESPONSIBLE",
                TransactionId = transactionId
            };

            try
            {
                _logger.LogInformation("SOVEREIGN: Truth query - Who is responsible for transaction {TransactionId}?", transactionId);

                if (_transactionStates.TryGetValue(transactionId, out var state))
                {
                    var responsibleParty = DetermineResponsibleParty(state);
                    
                    result.Answer = responsibleParty.Party;
                    result.Confidence = responsibleParty.Confidence;
                    result.Evidence = new TruthEvidence
                    {
                        CurrentState = state.CurrentState,
                        StateTimestamp = state.LastUpdatedAt,
                        ResponsibilityChain = state.ResponsibilityChain,
                        CryptographicProof = GenerateStateProof(state)
                    };
                    result.Explanation = responsibleParty.Explanation;
                }
                else
                {
                    result.Answer = "UNKNOWN";
                    result.Confidence = 0.0;
                    result.Explanation = $"Transaction {transactionId} is not registered in the sovereign domain.";
                }

                result.IsAuthoritative = true;
                result.Success = true;

                await _auditTrail.LogAsync("TruthQuery", result);
                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SOVEREIGN: Truth query failed");
                result.Success = false;
                result.Errors.Add($"Query failed: {ex.Message}");
                return result;
            }
        }

        public async Task<AuthoritativeStateResult> GetAuthoritativeStateAsync(
            string transactionId,
            CancellationToken ct = default)
        {
            var result = new AuthoritativeStateResult
            {
                QueryId = $"SOV-AUTH-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}",
                QueriedAt = DateTime.UtcNow,
                TransactionId = transactionId
            };

            try
            {
                _logger.LogInformation("SOVEREIGN: Getting authoritative state for transaction {TransactionId}", transactionId);

                if (_transactionStates.TryGetValue(transactionId, out var state))
                {
                    result.CurrentState = state.CurrentState;
                    result.StateDefinition = _canonicalStates.TryGetValue(state.CurrentState, out var def) 
                        ? new CanonicalStateInfo
                        {
                            StateCode = def.StateCode,
                            StateName = def.StateName,
                            Description = def.Description,
                            IsTerminal = def.IsTerminal,
                            AllowedTransitions = def.AllowedTransitions
                        }
                        : null;
                    result.StateHistory = state.StateHistory;
                    result.IsStalled = state.IsStalled;
                    result.StallDetails = state.IsStalled ? new StallDetails
                    {
                        StallLocation = state.StallLocation,
                        StallReason = state.StallReason,
                        StalledAt = state.StalledAt,
                        StalledDuration = state.StalledAt.HasValue ? DateTime.UtcNow - state.StalledAt.Value : TimeSpan.Zero
                    } : null;
                    result.ResponsibilityChain = state.ResponsibilityChain;
                    result.CryptographicProof = GenerateStateProof(state);
                    result.IsAuthoritative = true;
                    result.Found = true;
                }
                else
                {
                    result.Found = false;
                    result.IsAuthoritative = true;
                }

                result.Success = true;
                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SOVEREIGN: Failed to get authoritative state");
                result.Success = false;
                result.Errors.Add($"Query failed: {ex.Message}");
                return result;
            }
        }

        public async Task<DisputeResolutionResult> ResolveDisputeAsync(
            DisputeResolutionRequest request,
            CancellationToken ct = default)
        {
            var result = new DisputeResolutionResult
            {
                ResolutionId = $"SOV-DISP-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}",
                ResolvedAt = DateTime.UtcNow,
                DisputeId = request.DisputeId
            };

            try
            {
                _logger.LogWarning("SOVEREIGN: Resolving dispute {DisputeId} for transaction {TransactionId}", 
                    request.DisputeId, request.TransactionId);

                // Get authoritative state
                var authState = await GetAuthoritativeStateAsync(request.TransactionId, ct);
                
                if (!authState.Found)
                {
                    result.Resolution = "CANNOT_RESOLVE";
                    result.Explanation = "Transaction not found in sovereign domain - cannot arbitrate.";
                    result.Success = true;
                    return result;
                }

                // System state is the arbiter - no external narrative overrides
                var disputeRecord = new DisputeRecord
                {
                    DisputeId = request.DisputeId,
                    TransactionId = request.TransactionId,
                    ClaimantId = request.ClaimantId,
                    RespondentId = request.RespondentId,
                    ClaimantNarrative = request.ClaimantNarrative,
                    RespondentNarrative = request.RespondentNarrative,
                    SystemState = authState.CurrentState,
                    FiledAt = DateTime.UtcNow
                };

                // Determine resolution based on system state (not narratives)
                var resolution = DetermineDisputeResolution(disputeRecord, authState);

                result.Resolution = resolution.Outcome;
                result.ResponsibleParty = resolution.ResponsibleParty;
                result.Explanation = resolution.Explanation;
                result.SystemStateEvidence = new SystemStateEvidence
                {
                    CurrentState = authState.CurrentState,
                    StateHistory = authState.StateHistory,
                    ResponsibilityChain = authState.ResponsibilityChain,
                    CryptographicProof = authState.CryptographicProof
                };
                result.NarrativeOverrideAttempted = !string.IsNullOrEmpty(request.ClaimantNarrative) || 
                                                    !string.IsNullOrEmpty(request.RespondentNarrative);
                result.NarrativeOverrideRejected = result.NarrativeOverrideAttempted; // Always reject narrative overrides

                // Record the dispute
                disputeRecord.Resolution = result.Resolution;
                disputeRecord.ResolvedAt = DateTime.UtcNow;
                _disputes[request.DisputeId] = disputeRecord;

                result.Success = true;

                _logger.LogWarning("SOVEREIGN: Dispute {DisputeId} resolved - {Resolution}. Responsible: {Party}", 
                    request.DisputeId, result.Resolution, result.ResponsibleParty);

                await _auditTrail.LogAsync("DisputeResolution", result);
                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SOVEREIGN: Dispute resolution failed");
                result.Success = false;
                result.Errors.Add($"Resolution failed: {ex.Message}");
                return result;
            }
        }

        public async Task<RuleValidationResult> ValidateRuleForCoherenceAsync(
            RuleDefinition rule,
            CancellationToken ct = default)
        {
            var result = new RuleValidationResult
            {
                ValidationId = $"SOV-RULE-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}",
                ValidatedAt = DateTime.UtcNow,
                RuleId = rule.RuleId
            };

            try
            {
                _logger.LogInformation("SOVEREIGN: Validating rule {RuleId} for coherence", rule.RuleId);

                var coherenceChecks = new List<CoherenceCheck>();

                // Check 1: Rule does not introduce discretionary human overrides
                var noHumanOverride = !rule.AllowsHumanOverride;
                coherenceChecks.Add(new CoherenceCheck
                {
                    CheckName = "NO_HUMAN_OVERRIDE",
                    Passed = noHumanOverride,
                    Description = "Rule must not introduce discretionary human overrides",
                    FailureReason = noHumanOverride ? null : "Rule allows human override which violates coherence"
                });

                // Check 2: Rule respects canonical state transitions
                var validTransitions = ValidateStateTransitions(rule);
                coherenceChecks.Add(new CoherenceCheck
                {
                    CheckName = "VALID_STATE_TRANSITIONS",
                    Passed = validTransitions.IsValid,
                    Description = "Rule must respect canonical state transition rules",
                    FailureReason = validTransitions.IsValid ? null : validTransitions.Reason
                });

                // Check 3: Rule does not bypass regulatory visibility
                var maintainsVisibility = !rule.BypassesRegulatoryVisibility;
                coherenceChecks.Add(new CoherenceCheck
                {
                    CheckName = "REGULATORY_VISIBILITY",
                    Passed = maintainsVisibility,
                    Description = "Rule must maintain regulatory visibility",
                    FailureReason = maintainsVisibility ? null : "Rule bypasses regulatory visibility"
                });

                // Check 4: Rule is deterministic
                var isDeterministic = rule.IsDeterministic;
                coherenceChecks.Add(new CoherenceCheck
                {
                    CheckName = "DETERMINISTIC",
                    Passed = isDeterministic,
                    Description = "Rule must produce deterministic outcomes",
                    FailureReason = isDeterministic ? null : "Rule produces non-deterministic outcomes"
                });

                // Check 5: Rule is auditable
                var isAuditable = rule.IsAuditable;
                coherenceChecks.Add(new CoherenceCheck
                {
                    CheckName = "AUDITABLE",
                    Passed = isAuditable,
                    Description = "Rule must be fully auditable",
                    FailureReason = isAuditable ? null : "Rule is not fully auditable"
                });

                // Check 6: Rule does not conflict with existing rules
                var noConflict = await CheckRuleConflicts(rule, ct);
                coherenceChecks.Add(new CoherenceCheck
                {
                    CheckName = "NO_CONFLICTS",
                    Passed = noConflict.NoConflicts,
                    Description = "Rule must not conflict with existing rules",
                    FailureReason = noConflict.NoConflicts ? null : $"Conflicts with: {string.Join(", ", noConflict.ConflictingRules)}"
                });

                result.CoherenceChecks = coherenceChecks;
                result.IsCoherent = coherenceChecks.All(c => c.Passed);
                result.PassedChecks = coherenceChecks.Count(c => c.Passed);
                result.FailedChecks = coherenceChecks.Count(c => !c.Passed);
                result.CanBeAdopted = result.IsCoherent;
                result.Success = true;

                _logger.LogInformation("SOVEREIGN: Rule {RuleId} coherence validation: {Result} ({Passed}/{Total} checks passed)", 
                    rule.RuleId, result.IsCoherent ? "COHERENT" : "INCOHERENT", result.PassedChecks, coherenceChecks.Count);

                await _auditTrail.LogAsync("RuleValidation", result);
                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SOVEREIGN: Rule validation failed");
                result.Success = false;
                result.Errors.Add($"Validation failed: {ex.Message}");
                return result;
            }
        }

        public async Task<RuleEvolutionResult> EvolveRulesAsync(
            List<RuleDefinition> newRules,
            CancellationToken ct = default)
        {
            var result = new RuleEvolutionResult
            {
                EvolutionId = $"SOV-EVOL-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}",
                EvolvedAt = DateTime.UtcNow
            };

            try
            {
                _logger.LogInformation("SOVEREIGN: Evolving rules - {Count} new rules proposed", newRules.Count);

                var adoptedRules = new List<string>();
                var rejectedRules = new List<RejectedRule>();

                foreach (var rule in newRules)
                {
                    var validation = await ValidateRuleForCoherenceAsync(rule, ct);

                    if (validation.CanBeAdopted)
                    {
                        // Adopt the rule
                        var ruleRecord = new RuleRecord
                        {
                            RuleId = rule.RuleId,
                            RuleName = rule.RuleName,
                            RuleDefinition = rule,
                            AdoptedAt = DateTime.UtcNow,
                            IsActive = true
                        };
                        _rules[rule.RuleId] = ruleRecord;
                        adoptedRules.Add(rule.RuleId);

                        _logger.LogInformation("SOVEREIGN: Rule {RuleId} adopted", rule.RuleId);
                    }
                    else
                    {
                        rejectedRules.Add(new RejectedRule
                        {
                            RuleId = rule.RuleId,
                            RuleName = rule.RuleName,
                            RejectionReasons = validation.CoherenceChecks
                                .Where(c => !c.Passed)
                                .Select(c => c.FailureReason ?? c.CheckName)
                                .ToList()
                        });

                        _logger.LogWarning("SOVEREIGN: Rule {RuleId} rejected - incoherent", rule.RuleId);
                    }
                }

                result.AdoptedRules = adoptedRules;
                result.RejectedRules = rejectedRules;
                result.TotalProposed = newRules.Count;
                result.TotalAdopted = adoptedRules.Count;
                result.TotalRejected = rejectedRules.Count;
                result.Success = true;

                _logger.LogInformation("SOVEREIGN: Rule evolution complete - {Adopted} adopted, {Rejected} rejected", 
                    result.TotalAdopted, result.TotalRejected);

                await _auditTrail.LogAsync("RuleEvolution", result);
                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SOVEREIGN: Rule evolution failed");
                result.Success = false;
                result.Errors.Add($"Evolution failed: {ex.Message}");
                return result;
            }
        }

        public async Task<DomainAuthorityStatusResult> GetDomainAuthorityStatusAsync(CancellationToken ct = default)
        {
            var result = new DomainAuthorityStatusResult
            {
                StatusId = $"SOV-STATUS-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}",
                QueriedAt = DateTime.UtcNow
            };

            try
            {
                result.IsActive = true;
                result.CanonicalStatesCount = _canonicalStates.Count;
                result.RegisteredTransactions = _transactionStates.Count;
                result.RegisteredFunds = _fundOwnership.Count;
                result.ActiveRules = _rules.Values.Count(r => r.IsActive);
                result.ResolvedDisputes = _disputes.Values.Count(d => d.ResolvedAt.HasValue);
                result.PendingDisputes = _disputes.Values.Count(d => !d.ResolvedAt.HasValue);
                result.SovereigntyAssertions = _sovereigntyAssertions.Count;

                result.DomainCapabilities = new List<string>
                {
                    "CANONICAL_STATE_DEFINITIONS",
                    "TRUTH_API_QUERIES",
                    "DISPUTE_RESOLUTION",
                    "RULE_EVOLUTION",
                    "SOVEREIGNTY_ASSERTION",
                    "CRYPTOGRAPHIC_PROOFS"
                };

                result.DomainGuarantees = new List<string>
                {
                    "No external narrative overrides",
                    "System state as sole arbiter",
                    "Deterministic outcomes",
                    "Full auditability",
                    "Coherence preservation",
                    "Regulatory visibility maintained"
                };

                result.Success = true;
                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SOVEREIGN: Failed to get domain authority status");
                result.Success = false;
                result.Errors.Add($"Query failed: {ex.Message}");
                return result;
            }
        }

        public async Task<SovereignDomainAssertionResult> AssertSovereigntyAsync(
            SovereignDomainAssertionRequest request,
            CancellationToken ct = default)
        {
            var result = new SovereignDomainAssertionResult
            {
                AssertionId = $"SOV-ASSERT-{DateTime.UtcNow:yyyyMMddHHmmss}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}",
                AssertedAt = DateTime.UtcNow,
                TransactionId = request.TransactionId
            };

            try
            {
                _logger.LogInformation("SOVEREIGN: Asserting sovereignty over transaction {TransactionId}", request.TransactionId);

                // Register or update transaction state
                var state = _transactionStates.GetOrAdd(request.TransactionId, _ => new TransactionState
                {
                    TransactionId = request.TransactionId,
                    CurrentState = request.InitialState ?? "RECEIVED",
                    StateHistory = new List<StateTransition>(),
                    ResponsibilityChain = new List<ResponsibilityRecord>(),
                    CreatedAt = DateTime.UtcNow
                });

                // Update state if provided
                if (!string.IsNullOrEmpty(request.NewState) && request.NewState != state.CurrentState)
                {
                    // Validate transition
                    if (_canonicalStates.TryGetValue(state.CurrentState, out var currentDef))
                    {
                        if (!currentDef.AllowedTransitions.Contains(request.NewState))
                        {
                            result.Success = false;
                            result.Errors.Add($"Invalid state transition: {state.CurrentState} -> {request.NewState}");
                            return result;
                        }
                    }

                    state.StateHistory.Add(new StateTransition
                    {
                        FromState = state.CurrentState,
                        ToState = request.NewState,
                        TransitionedAt = DateTime.UtcNow,
                        Reason = request.TransitionReason
                    });
                    state.CurrentState = request.NewState;
                    state.LastUpdatedAt = DateTime.UtcNow;
                }

                // Update responsibility if provided
                if (!string.IsNullOrEmpty(request.ResponsibleParty))
                {
                    state.ResponsibilityChain.Add(new ResponsibilityRecord
                    {
                        Party = request.ResponsibleParty,
                        State = state.CurrentState,
                        AssignedAt = DateTime.UtcNow
                    });
                }

                // Update stall info if provided
                if (request.IsStalled.HasValue)
                {
                    state.IsStalled = request.IsStalled.Value;
                    state.StallLocation = request.StallLocation;
                    state.StallReason = request.StallReason;
                    state.StalledAt = request.IsStalled.Value ? DateTime.UtcNow : null;
                }

                _transactionStates[request.TransactionId] = state;

                // Create sovereignty assertion record
                var assertion = new SovereigntyAssertion
                {
                    AssertionId = result.AssertionId,
                    TransactionId = request.TransactionId,
                    AssertedState = state.CurrentState,
                    AssertedAt = DateTime.UtcNow,
                    CryptographicProof = GenerateStateProof(state)
                };
                _sovereigntyAssertions[result.AssertionId] = assertion;

                result.CurrentState = state.CurrentState;
                result.CryptographicProof = assertion.CryptographicProof;
                result.IsAuthoritative = true;
                result.Success = true;

                _logger.LogInformation("SOVEREIGN: Sovereignty asserted over {TransactionId} - State: {State}", 
                    request.TransactionId, state.CurrentState);

                await _auditTrail.LogAsync("SovereigntyAssertion", result);
                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "SOVEREIGN: Sovereignty assertion failed");
                result.Success = false;
                result.Errors.Add($"Assertion failed: {ex.Message}");
                return result;
            }
        }

        #region Private Helper Methods

        private int GetStateOrder(string stateCode)
        {
            return stateCode switch
            {
                "RECEIVED" => 1,
                "ACKNOWLEDGED" => 2,
                "POSTED" => 3,
                "VISIBLE" => 4,
                "DEPENDABLE" => 5,
                "AVAILABLE" => 6,
                "SPENDABLE" => 7,
                "SETTLED" => 8,
                "FINAL" => 9,
                "ESCALATED" => 10,
                "REJECTED" => 11,
                _ => 99
            };
        }

        private string GenerateStateProof(TransactionState state)
        {
            var proofData = JsonSerializer.Serialize(new
            {
                state.TransactionId,
                state.CurrentState,
                state.LastUpdatedAt,
                StateHistoryHash = ComputeHash(JsonSerializer.Serialize(state.StateHistory))
            });

            using var sha256 = SHA256.Create();
            var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(proofData));
            return Convert.ToHexString(hashBytes);
        }

        private string GenerateOwnershipProof(FundOwnership ownership)
        {
            var proofData = JsonSerializer.Serialize(new
            {
                ownership.FundId,
                ownership.CurrentOwner,
                ownership.LastTransferAt,
                OwnershipHistoryHash = ComputeHash(JsonSerializer.Serialize(ownership.OwnershipHistory))
            });

            using var sha256 = SHA256.Create();
            var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(proofData));
            return Convert.ToHexString(hashBytes);
        }

        private string ComputeHash(string input)
        {
            using var sha256 = SHA256.Create();
            var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(hashBytes);
        }

        private (string Party, double Confidence, string Explanation) DetermineResponsibleParty(TransactionState state)
        {
            if (state.ResponsibilityChain.Any())
            {
                var lastResponsible = state.ResponsibilityChain.Last();
                return (lastResponsible.Party, 1.0, 
                    $"Based on state {state.CurrentState}, {lastResponsible.Party} is responsible as of {lastResponsible.AssignedAt:O}");
            }

            // Determine based on state
            var party = state.CurrentState switch
            {
                "RECEIVED" => "SENDER",
                "ACKNOWLEDGED" => "INTERMEDIARY",
                "POSTED" => "RECEIVER_BANK",
                "VISIBLE" => "RECEIVER_BANK",
                "SETTLED" => "SETTLED_NO_PARTY",
                "FINAL" => "FINALIZED_NO_PARTY",
                "ESCALATED" => "ESCALATION_HANDLER",
                _ => "UNKNOWN"
            };

            return (party, 0.8, $"Inferred from state {state.CurrentState}");
        }

        private (string Outcome, string ResponsibleParty, string Explanation) DetermineDisputeResolution(
            DisputeRecord dispute, 
            AuthoritativeStateResult authState)
        {
            // System state is the arbiter - narratives are ignored
            var currentState = authState.CurrentState;

            if (currentState == "FINAL" || currentState == "SETTLED")
            {
                return ("RESOLVED_COMPLETE", "NONE", 
                    $"Transaction is in {currentState} state. Settlement is complete and irrevocable. No dispute grounds exist.");
            }

            if (currentState == "REJECTED")
            {
                return ("RESOLVED_REJECTED", "SENDER", 
                    "Transaction was rejected. Sender should verify compliance and resubmit if appropriate.");
            }

            if (authState.IsStalled)
            {
                var stallLocation = authState.StallDetails?.StallLocation ?? "UNKNOWN";
                var responsibleParty = stallLocation switch
                {
                    "SENDER" => dispute.ClaimantId,
                    "RECEIVER" => dispute.RespondentId,
                    "INTERMEDIARY" => "INTERMEDIARY_BANK",
                    _ => "REQUIRES_INVESTIGATION"
                };

                return ("STALL_IDENTIFIED", responsibleParty, 
                    $"Transaction stalled at {stallLocation}. Responsible party: {responsibleParty}. Reason: {authState.StallDetails?.StallReason}");
            }

            // Transaction is in progress
            return ("IN_PROGRESS", "NONE", 
                $"Transaction is in {currentState} state and progressing normally. No dispute grounds at this time.");
        }

        private (bool IsValid, string Reason) ValidateStateTransitions(RuleDefinition rule)
        {
            if (rule.AffectedStates == null || !rule.AffectedStates.Any())
                return (true, null);

            foreach (var transition in rule.StateTransitions ?? new List<StateTransitionRule>())
            {
                if (_canonicalStates.TryGetValue(transition.FromState, out var fromDef))
                {
                    if (!fromDef.AllowedTransitions.Contains(transition.ToState))
                    {
                        return (false, $"Invalid transition {transition.FromState} -> {transition.ToState}");
                    }
                }
            }

            return (true, null);
        }

        private async Task<(bool NoConflicts, List<string> ConflictingRules)> CheckRuleConflicts(
            RuleDefinition rule, 
            CancellationToken ct)
        {
            var conflicts = new List<string>();

            foreach (var existingRule in _rules.Values.Where(r => r.IsActive))
            {
                // Check for overlapping affected states with conflicting actions
                var overlap = rule.AffectedStates?.Intersect(existingRule.RuleDefinition.AffectedStates ?? new List<string>()).ToList();
                if (overlap != null && overlap.Any())
                {
                    // Simple conflict detection - could be more sophisticated
                    if (rule.Priority == existingRule.RuleDefinition.Priority)
                    {
                        conflicts.Add(existingRule.RuleId);
                    }
                }
            }

            return (conflicts.Count == 0, conflicts);
        }

        #endregion
    }

    #region Request/Response Models

    public class CanonicalStateDefinition
    {
        public string StateCode { get; set; } = string.Empty;
        public string StateName { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public List<string> Preconditions { get; set; } = new();
        public List<string> Postconditions { get; set; } = new();
        public bool IsTerminal { get; set; }
        public List<string> AllowedTransitions { get; set; } = new();
    }

    public class CanonicalDefinitionResult
    {
        public string DefinitionId { get; set; } = string.Empty;
        public DateTime DefinedAt { get; set; }
        public string StateCode { get; set; } = string.Empty;
        public bool Success { get; set; }
        public List<string> Errors { get; set; } = new();
        public List<string> Warnings { get; set; } = new();
    }

    public class CanonicalDefinitionsResult
    {
        public string QueryId { get; set; } = string.Empty;
        public DateTime QueriedAt { get; set; }
        public List<CanonicalStateInfo> Definitions { get; set; } = new();
        public int TotalDefinitions { get; set; }
        public int TerminalStates { get; set; }
        public bool Success { get; set; }
        public List<string> Errors { get; set; } = new();
    }

    public class CanonicalStateInfo
    {
        public string StateCode { get; set; } = string.Empty;
        public string StateName { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public List<string> Preconditions { get; set; } = new();
        public List<string> Postconditions { get; set; } = new();
        public bool IsTerminal { get; set; }
        public List<string> AllowedTransitions { get; set; } = new();
        public DateTime DefinedAt { get; set; }
    }

    public class TruthQueryResult
    {
        public string QueryId { get; set; } = string.Empty;
        public DateTime QueriedAt { get; set; }
        public string QueryType { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string Answer { get; set; } = string.Empty;
        public double Confidence { get; set; }
        public string Explanation { get; set; } = string.Empty;
        public TruthEvidence Evidence { get; set; } = new();
        public bool IsAuthoritative { get; set; }
        public bool Success { get; set; }
        public List<string> Errors { get; set; } = new();
    }

    public class TruthEvidence
    {
        public string CurrentState { get; set; } = string.Empty;
        public DateTime StateTimestamp { get; set; }
        public List<StateTransition> StateHistory { get; set; } = new();
        public List<string> OwnershipChain { get; set; } = new();
        public List<ResponsibilityRecord> ResponsibilityChain { get; set; } = new();
        public StallDetails StallDetails { get; set; } = new();
        public string CryptographicProof { get; set; } = string.Empty;
    }

    public class StallDetails
    {
        public string StallLocation { get; set; } = string.Empty;
        public string StallReason { get; set; } = string.Empty;
        public DateTime? StalledAt { get; set; }
        public TimeSpan StalledDuration { get; set; }
    }

    public class AuthoritativeStateResult
    {
        public string QueryId { get; set; } = string.Empty;
        public DateTime QueriedAt { get; set; }
        public string TransactionId { get; set; } = string.Empty;
        public bool Found { get; set; }
        public string CurrentState { get; set; } = string.Empty;
        public CanonicalStateInfo StateDefinition { get; set; } = new();
        public List<StateTransition> StateHistory { get; set; } = new();
        public bool IsStalled { get; set; }
        public StallDetails StallDetails { get; set; } = new();
        public List<ResponsibilityRecord> ResponsibilityChain { get; set; } = new();
        public string CryptographicProof { get; set; } = string.Empty;
        public bool IsAuthoritative { get; set; }
        public bool Success { get; set; }
        public List<string> Errors { get; set; } = new();
    }

    public class DisputeResolutionRequest
    {
        public string DisputeId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string ClaimantId { get; set; } = string.Empty;
        public string RespondentId { get; set; } = string.Empty;
        public string ClaimantNarrative { get; set; } = string.Empty;
        public string RespondentNarrative { get; set; } = string.Empty;
    }

    public class DisputeResolutionResult
    {
        public string ResolutionId { get; set; } = string.Empty;
        public DateTime ResolvedAt { get; set; }
        public string DisputeId { get; set; } = string.Empty;
        public string Resolution { get; set; } = string.Empty;
        public string ResponsibleParty { get; set; } = string.Empty;
        public string Explanation { get; set; } = string.Empty;
        public SystemStateEvidence SystemStateEvidence { get; set; } = new();
        public bool NarrativeOverrideAttempted { get; set; }
        public bool NarrativeOverrideRejected { get; set; }
        public bool Success { get; set; }
        public List<string> Errors { get; set; } = new();
    }

    public class SystemStateEvidence
    {
        public string CurrentState { get; set; } = string.Empty;
        public List<StateTransition> StateHistory { get; set; } = new();
        public List<ResponsibilityRecord> ResponsibilityChain { get; set; } = new();
        public string CryptographicProof { get; set; } = string.Empty;
    }

    public class RuleDefinition
    {
        public string RuleId { get; set; } = string.Empty;
        public string RuleName { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public List<string> AffectedStates { get; set; } = new();
        public List<StateTransitionRule> StateTransitions { get; set; } = new();
        public bool AllowsHumanOverride { get; set; }
        public bool BypassesRegulatoryVisibility { get; set; }
        public bool IsDeterministic { get; set; } = true;
        public bool IsAuditable { get; set; } = true;
        public int Priority { get; set; }
    }

    public class StateTransitionRule
    {
        public string FromState { get; set; } = string.Empty;
        public string ToState { get; set; } = string.Empty;
        public string Condition { get; set; } = string.Empty;
    }

    public class RuleValidationResult
    {
        public string ValidationId { get; set; } = string.Empty;
        public DateTime ValidatedAt { get; set; }
        public string RuleId { get; set; } = string.Empty;
        public bool IsCoherent { get; set; }
        public bool CanBeAdopted { get; set; }
        public List<CoherenceCheck> CoherenceChecks { get; set; } = new();
        public int PassedChecks { get; set; }
        public int FailedChecks { get; set; }
        public bool Success { get; set; }
        public List<string> Errors { get; set; } = new();
    }

    public class CoherenceCheck
    {
        public string CheckName { get; set; } = string.Empty;
        public bool Passed { get; set; }
        public string Description { get; set; } = string.Empty;
        public string FailureReason { get; set; } = string.Empty;
    }

    public class RuleEvolutionResult
    {
        public string EvolutionId { get; set; } = string.Empty;
        public DateTime EvolvedAt { get; set; }
        public List<string> AdoptedRules { get; set; } = new();
        public List<RejectedRule> RejectedRules { get; set; } = new();
        public int TotalProposed { get; set; }
        public int TotalAdopted { get; set; }
        public int TotalRejected { get; set; }
        public bool Success { get; set; }
        public List<string> Errors { get; set; } = new();
    }

    public class RejectedRule
    {
        public string RuleId { get; set; } = string.Empty;
        public string RuleName { get; set; } = string.Empty;
        public List<string> RejectionReasons { get; set; } = new();
    }

    public class DomainAuthorityStatusResult
    {
        public string StatusId { get; set; } = string.Empty;
        public DateTime QueriedAt { get; set; }
        public bool IsActive { get; set; }
        public int CanonicalStatesCount { get; set; }
        public int RegisteredTransactions { get; set; }
        public int RegisteredFunds { get; set; }
        public int ActiveRules { get; set; }
        public int ResolvedDisputes { get; set; }
        public int PendingDisputes { get; set; }
        public int SovereigntyAssertions { get; set; }
        public List<string> DomainCapabilities { get; set; } = new();
        public List<string> DomainGuarantees { get; set; } = new();
        public bool Success { get; set; }
        public List<string> Errors { get; set; } = new();
    }

    public class SovereignDomainAssertionRequest
    {
        public string TransactionId { get; set; } = string.Empty;
        public string InitialState { get; set; } = string.Empty;
        public string NewState { get; set; } = string.Empty;
        public string TransitionReason { get; set; } = string.Empty;
        public string ResponsibleParty { get; set; } = string.Empty;
        public bool? IsStalled { get; set; }
        public string StallLocation { get; set; } = string.Empty;
        public string StallReason { get; set; } = string.Empty;
    }

    public class SovereignDomainAssertionResult
    {
        public string AssertionId { get; set; } = string.Empty;
        public DateTime AssertedAt { get; set; }
        public string TransactionId { get; set; } = string.Empty;
        public string CurrentState { get; set; } = string.Empty;
        public string CryptographicProof { get; set; } = string.Empty;
        public bool IsAuthoritative { get; set; }
        public bool Success { get; set; }
        public List<string> Errors { get; set; } = new();
    }

    #endregion

    #region Internal State Classes

    internal class CanonicalState
    {
        public string StateCode { get; set; } = string.Empty;
        public string StateName { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public List<string> Preconditions { get; set; } = new();
        public List<string> Postconditions { get; set; } = new();
        public bool IsTerminal { get; set; }
        public List<string> AllowedTransitions { get; set; } = new();
        public DateTime DefinedAt { get; set; }
    }

    internal class TransactionState
    {
        public string TransactionId { get; set; } = string.Empty;
        public string CurrentState { get; set; } = string.Empty;
        public List<StateTransition> StateHistory { get; set; } = new();
        public List<ResponsibilityRecord> ResponsibilityChain { get; set; } = new();
        public bool IsStalled { get; set; }
        public string StallLocation { get; set; } = string.Empty;
        public string StallReason { get; set; } = string.Empty;
        public DateTime? StalledAt { get; set; }
        public DateTime CreatedAt { get; set; }
        public DateTime LastUpdatedAt { get; set; }
    }

    public class StateTransition
    {
        public string FromState { get; set; } = string.Empty;
        public string ToState { get; set; } = string.Empty;
        public DateTime TransitionedAt { get; set; }
        public string Reason { get; set; } = string.Empty;
    }

    public class ResponsibilityRecord
    {
        public string Party { get; set; } = string.Empty;
        public string State { get; set; } = string.Empty;
        public DateTime AssignedAt { get; set; }
    }

    internal class FundOwnership
    {
        public string FundId { get; set; } = string.Empty;
        public string CurrentOwner { get; set; } = string.Empty;
        public List<string> OwnershipHistory { get; set; } = new();
        public DateTime LastTransferAt { get; set; }
    }

    internal class RuleRecord
    {
        public string RuleId { get; set; } = string.Empty;
        public string RuleName { get; set; } = string.Empty;
        public RuleDefinition RuleDefinition { get; set; } = new();
        public DateTime AdoptedAt { get; set; }
        public bool IsActive { get; set; }
    }

    internal class DisputeRecord
    {
        public string DisputeId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string ClaimantId { get; set; } = string.Empty;
        public string RespondentId { get; set; } = string.Empty;
        public string ClaimantNarrative { get; set; } = string.Empty;
        public string RespondentNarrative { get; set; } = string.Empty;
        public string SystemState { get; set; } = string.Empty;
        public string Resolution { get; set; } = string.Empty;
        public DateTime FiledAt { get; set; }
        public DateTime? ResolvedAt { get; set; }
    }

    internal class SovereigntyAssertion
    {
        public string AssertionId { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
        public string AssertedState { get; set; } = string.Empty;
        public DateTime AssertedAt { get; set; }
        public string CryptographicProof { get; set; } = string.Empty;
    }

    #endregion
}
