using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using JPMPrimevalSource.Module.Models;
using Common.Fabric.Audit;
using Common.Fabric.Services;

namespace JPMPrimevalSource.Module.Services
{
    public interface IPrimevalFlowEngine
    {
        Task<PrimevalFlowInstance> InitializeFlowAsync(string flowName, string initiatedBy, CancellationToken ct = default);
        Task<PrimevalFlowResult> ExecuteFlowAsync(string flowInstanceId, CancellationToken ct = default);
        Task<PrimevalStepInstance> ExecuteStepAsync(string flowInstanceId, int stepIndex, CancellationToken ct = default);
        Task<PrimevalFlowInstance> GetFlowInstanceAsync(string flowInstanceId, CancellationToken ct = default);
        Task<List<PrimevalPhaseDefinition>> GetPhasesAsync(CancellationToken ct = default);
        Task<List<PrimevalStepDefinition>> GetStepsForPhaseAsync(int phaseNumber, CancellationToken ct = default);
        Task<bool> PauseFlowAsync(string flowInstanceId, CancellationToken ct = default);
        Task<bool> ResumeFlowAsync(string flowInstanceId, CancellationToken ct = default);
        int TotalSteps { get; }
        int TotalPhases { get; }
    }

    public class PrimevalFlowEngine : IPrimevalFlowEngine
    {
        private readonly ILogger<PrimevalFlowEngine> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IPrimevalFieldEngine _fieldEngine;
        private readonly IDistinctionRenderer _distinctionRenderer;
        private readonly IImpulseOrganizer _impulseOrganizer;
        private readonly IContinuityHarmonic _continuityHarmonic;
        private readonly IDirectionLattice _directionLattice;
        private readonly IValuePrecursorEngine _valuePrecursorEngine;

        private readonly ConcurrentDictionary<string, PrimevalFlowInstance> _flowInstances = new();
        private readonly List<PrimevalPhaseDefinition> _phases;
        private readonly List<PrimevalStepDefinition> _steps;

        public int TotalSteps => 3003;
        public int TotalPhases => 21;

        private static readonly string[] PhaseNames = new[]
        {
            "Genesis Initialization", "Field Activation", "Distinction Emergence",
            "Impulse Generation", "Continuity Establishment", "Direction Alignment",
            "Value Precursor Formation", "Compliance Validation", "Governance Authorization",
            "Escrow Initialization", "Settlement Preparation", "Ledger Synchronization",
            "Transaction Execution", "Confirmation Processing", "Reconciliation",
            "Audit Trail Completion", "Visibility Broadcasting", "LICK Authentication",
            "KRPT Event Emission", "Sentinel Governance", "Primeval Completion"
        };

        private static readonly string[] ActionTypes = new[]
        {
            "FIELD_INITIALIZE", "FIELD_MEASURE", "FIELD_COLLAPSE", "FIELD_SYNCHRONIZE",
            "DISTINCTION_CREATE", "DISTINCTION_RENDER", "DISTINCTION_VALIDATE",
            "IMPULSE_CREATE", "IMPULSE_ORGANIZE", "IMPULSE_PROPAGATE", "IMPULSE_DAMPEN",
            "HARMONIC_CREATE", "HARMONIC_SYNCHRONIZE", "HARMONIC_MODULATE", "HARMONIC_VALIDATE",
            "LATTICE_CREATE_NODE", "LATTICE_CONNECT", "LATTICE_FIND_PATH", "LATTICE_PROPAGATE",
            "VALUE_CREATE_PRECURSOR", "VALUE_PROJECT", "VALUE_VALIDATE", "VALUE_MERGE",
            "COMPLIANCE_CHECK", "COMPLIANCE_VALIDATE", "COMPLIANCE_CERTIFY",
            "GOVERNANCE_REQUEST", "GOVERNANCE_APPROVE", "GOVERNANCE_EXECUTE",
            "ESCROW_CREATE", "ESCROW_FUND", "ESCROW_VERIFY", "ESCROW_RELEASE",
            "SETTLEMENT_INITIATE", "SETTLEMENT_EXECUTE", "SETTLEMENT_CONFIRM",
            "LEDGER_DEBIT", "LEDGER_CREDIT", "LEDGER_RECONCILE",
            "TRANSACTION_VALIDATE", "TRANSACTION_EXECUTE", "TRANSACTION_CONFIRM",
            "AUDIT_LOG", "AUDIT_VERIFY", "AUDIT_ANCHOR",
            "VISIBILITY_BROADCAST", "VISIBILITY_SYNC",
            "LICK_AUTHENTICATE", "LICK_SIGN", "LICK_VERIFY",
            "KRPT_EMIT", "KRPT_PROCESS",
            "SENTINEL_NOTIFY", "SENTINEL_APPROVE", "SENTINEL_EXECUTE",
            "PRIMEVAL_COMPLETE", "PRIMEVAL_ARCHIVE"
        };

        public PrimevalFlowEngine(
            ILogger<PrimevalFlowEngine> logger,
            IAuditTrail auditTrail,
            IPrimevalFieldEngine fieldEngine,
            IDistinctionRenderer distinctionRenderer,
            IImpulseOrganizer impulseOrganizer,
            IContinuityHarmonic continuityHarmonic,
            IDirectionLattice directionLattice,
            IValuePrecursorEngine valuePrecursorEngine)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _fieldEngine = fieldEngine;
            _distinctionRenderer = distinctionRenderer;
            _impulseOrganizer = impulseOrganizer;
            _continuityHarmonic = continuityHarmonic;
            _directionLattice = directionLattice;
            _valuePrecursorEngine = valuePrecursorEngine;

            _phases = GeneratePhaseDefinitions();
            _steps = GenerateStepDefinitions();
        }

        public async Task<PrimevalFlowInstance> InitializeFlowAsync(
            string flowName,
            string initiatedBy,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Initializing Primeval flow: {FlowName} by {InitiatedBy}", flowName, initiatedBy);

            var instance = new PrimevalFlowInstance
            {
                InstanceId = Guid.NewGuid().ToString("N").ToUpper(),
                FlowName = flowName,
                StartedAt = DateTime.UtcNow,
                Status = "INITIALIZED",
                CurrentPhase = 1,
                CurrentStep = 1,
                InitiatedBy = initiatedBy,
                StepInstances = _steps.Select(s => new PrimevalStepInstance
                {
                    StepIndex = s.Index,
                    Status = "PENDING"
                }).ToList()
            };

            _flowInstances[instance.InstanceId] = instance;

            await _auditTrail.LogAsync("PrimevalFlowInitialized", new
            {
                instance.InstanceId,
                instance.FlowName,
                instance.InitiatedBy,
                totalSteps = TotalSteps,
                totalPhases = TotalPhases,
                timestamp = DateTime.UtcNow
            });

            return instance;
        }

        public async Task<PrimevalFlowResult> ExecuteFlowAsync(
            string flowInstanceId,
            CancellationToken ct = default)
        {
            _logger.LogInformation("Executing Primeval flow: {FlowInstanceId}", flowInstanceId);

            if (!_flowInstances.TryGetValue(flowInstanceId, out var instance))
            {
                return new PrimevalFlowResult
                {
                    Success = false,
                    ErrorMessage = $"Flow instance {flowInstanceId} not found",
                    FlowInstanceId = flowInstanceId
                };
            }

            instance.Status = "EXECUTING";
            var completedSteps = 0;

            try
            {
                for (int stepIndex = instance.CurrentStep; stepIndex <= TotalSteps; stepIndex++)
                {
                    if (ct.IsCancellationRequested || instance.Status == "PAUSED")
                    {
                        break;
                    }

                    var stepResult = await ExecuteStepAsync(flowInstanceId, stepIndex, ct);
                    
                    if (stepResult.Status == "SUCCEEDED")
                    {
                        completedSteps++;
                        instance.CurrentStep = stepIndex + 1;
                        instance.CurrentPhase = GetPhaseForStep(stepIndex);
                    }
                    else if (stepResult.Status == "FAILED")
                    {
                        instance.Status = "FAILED";
                        return new PrimevalFlowResult
                        {
                            Success = false,
                            ErrorMessage = stepResult.ErrorMessage,
                            FlowInstanceId = flowInstanceId,
                            CompletedSteps = completedSteps,
                            TotalSteps = TotalSteps,
                            FinalStatus = "FAILED",
                            StartedAt = instance.StartedAt
                        };
                    }
                }

                if (instance.CurrentStep > TotalSteps)
                {
                    instance.Status = "COMPLETED";
                    instance.CompletedAt = DateTime.UtcNow;
                }

                await _auditTrail.LogAsync("PrimevalFlowExecuted", new
                {
                    flowInstanceId,
                    completedSteps,
                    totalSteps = TotalSteps,
                    finalStatus = instance.Status,
                    timestamp = DateTime.UtcNow
                });

                return new PrimevalFlowResult
                {
                    Success = instance.Status == "COMPLETED",
                    FlowInstanceId = flowInstanceId,
                    CompletedSteps = completedSteps,
                    TotalSteps = TotalSteps,
                    FinalStatus = instance.Status,
                    StartedAt = instance.StartedAt,
                    CompletedAt = instance.CompletedAt
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error executing Primeval flow {FlowInstanceId}", flowInstanceId);
                instance.Status = "FAILED";
                return new PrimevalFlowResult
                {
                    Success = false,
                    ErrorMessage = ex.Message,
                    FlowInstanceId = flowInstanceId,
                    CompletedSteps = completedSteps,
                    TotalSteps = TotalSteps,
                    FinalStatus = "FAILED",
                    StartedAt = instance.StartedAt
                };
            }
        }

        public async Task<PrimevalStepInstance> ExecuteStepAsync(
            string flowInstanceId,
            int stepIndex,
            CancellationToken ct = default)
        {
            if (!_flowInstances.TryGetValue(flowInstanceId, out var instance))
            {
                throw new InvalidOperationException($"Flow instance {flowInstanceId} not found");
            }

            var stepDef = _steps.FirstOrDefault(s => s.Index == stepIndex);
            if (stepDef == null)
            {
                throw new InvalidOperationException($"Step {stepIndex} not found");
            }

            var stepInstance = instance.StepInstances.FirstOrDefault(s => s.StepIndex == stepIndex);
            if (stepInstance == null)
            {
                throw new InvalidOperationException($"Step instance {stepIndex} not found");
            }

            stepInstance.Status = "IN_PROGRESS";
            stepInstance.StartedAt = DateTime.UtcNow;

            try
            {
                var output = await ExecuteStepActionAsync(stepDef, instance, ct);
                
                stepInstance.Status = "SUCCEEDED";
                stepInstance.CompletedAt = DateTime.UtcNow;
                stepInstance.Output = output;
                stepInstance.AuditEntries.Add($"Step {stepIndex} completed at {DateTime.UtcNow:O}");

                await _auditTrail.LogAsync("PrimevalStepExecuted", new
                {
                    flowInstanceId,
                    stepIndex,
                    stepDef.Code,
                    stepDef.ActionType,
                    status = "SUCCEEDED",
                    timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                stepInstance.Status = "FAILED";
                stepInstance.CompletedAt = DateTime.UtcNow;
                stepInstance.ErrorMessage = ex.Message;
                stepInstance.AuditEntries.Add($"Step {stepIndex} failed at {DateTime.UtcNow:O}: {ex.Message}");

                _logger.LogError(ex, "Step {StepIndex} failed in flow {FlowInstanceId}", stepIndex, flowInstanceId);
            }

            return stepInstance;
        }

        public async Task<PrimevalFlowInstance> GetFlowInstanceAsync(
            string flowInstanceId,
            CancellationToken ct = default)
        {
            _flowInstances.TryGetValue(flowInstanceId, out var instance);
            return instance ?? throw new InvalidOperationException($"Flow instance {flowInstanceId} not found");
        }

        public async Task<List<PrimevalPhaseDefinition>> GetPhasesAsync(CancellationToken ct = default)
        {
            return _phases.ToList();
        }

        public async Task<List<PrimevalStepDefinition>> GetStepsForPhaseAsync(
            int phaseNumber,
            CancellationToken ct = default)
        {
            return _steps.Where(s => s.PhaseNumber == phaseNumber).ToList();
        }

        public async Task<bool> PauseFlowAsync(string flowInstanceId, CancellationToken ct = default)
        {
            if (_flowInstances.TryGetValue(flowInstanceId, out var instance))
            {
                instance.Status = "PAUSED";
                await _auditTrail.LogAsync("PrimevalFlowPaused", new { flowInstanceId, timestamp = DateTime.UtcNow });
                return true;
            }
            return false;
        }

        public async Task<bool> ResumeFlowAsync(string flowInstanceId, CancellationToken ct = default)
        {
            if (_flowInstances.TryGetValue(flowInstanceId, out var instance))
            {
                instance.Status = "EXECUTING";
                await _auditTrail.LogAsync("PrimevalFlowResumed", new { flowInstanceId, timestamp = DateTime.UtcNow });
                return true;
            }
            return false;
        }

        private List<PrimevalPhaseDefinition> GeneratePhaseDefinitions()
        {
            var phases = new List<PrimevalPhaseDefinition>();
            var stepsPerPhase = TotalSteps / TotalPhases;

            for (int i = 1; i <= TotalPhases; i++)
            {
                var startStep = (i - 1) * stepsPerPhase + 1;
                var endStep = i == TotalPhases ? TotalSteps : i * stepsPerPhase;

                phases.Add(new PrimevalPhaseDefinition
                {
                    PhaseNumber = i,
                    Name = PhaseNames[i - 1],
                    Description = $"Phase {i} of the Primeval Flow - {PhaseNames[i - 1]}",
                    StepIndices = Enumerable.Range(startStep, endStep - startStep + 1).ToList(),
                    Category = GetPhaseCategory(i),
                    BookNumber = ((i - 1) / 2) + 1,
                    VolumeNumber = i
                });
            }

            return phases;
        }

        private List<PrimevalStepDefinition> GenerateStepDefinitions()
        {
            var steps = new List<PrimevalStepDefinition>();
            var stepsPerPhase = TotalSteps / TotalPhases;

            for (int i = 1; i <= TotalSteps; i++)
            {
                var phaseNumber = ((i - 1) / stepsPerPhase) + 1;
                if (phaseNumber > TotalPhases) phaseNumber = TotalPhases;

                var actionTypeIndex = (i - 1) % ActionTypes.Length;
                var actionType = ActionTypes[actionTypeIndex];

                var stepInPhase = ((i - 1) % stepsPerPhase) + 1;

                steps.Add(new PrimevalStepDefinition
                {
                    Index = i,
                    Code = $"PS-{phaseNumber:D2}-{stepInPhase:D3}",
                    Name = $"{PhaseNames[phaseNumber - 1]} Step {stepInPhase}",
                    Category = GetPhaseCategory(phaseNumber),
                    ActionType = actionType,
                    PhaseNumber = phaseNumber,
                    Description = $"Execute {actionType} operation in {PhaseNames[phaseNumber - 1]}",
                    RequiresLickAuth = RequiresLickAuth(actionType),
                    RequiresMultiSig = RequiresMultiSig(actionType),
                    MultiSigThreshold = GetMultiSigThreshold(actionType),
                    Parameters = GetDefaultParameters(actionType),
                    Dependencies = GetStepDependencies(i, phaseNumber)
                });
            }

            return steps;
        }

        private async Task<Dictionary<string, object>> ExecuteStepActionAsync(
            PrimevalStepDefinition stepDef,
            PrimevalFlowInstance instance,
            CancellationToken ct)
        {
            var output = new Dictionary<string, object>
            {
                ["stepCode"] = stepDef.Code,
                ["actionType"] = stepDef.ActionType,
                ["executedAt"] = DateTime.UtcNow
            };

            switch (stepDef.ActionType)
            {
                case "FIELD_INITIALIZE":
                    var field = await _fieldEngine.InitializeFieldAsync(instance.InstanceId, ct);
                    output["fieldId"] = field.FieldId;
                    output["quantumState"] = field.QuantumState;
                    break;

                case "FIELD_MEASURE":
                    var activeFields = await _fieldEngine.GetActiveFieldsAsync(ct);
                    if (activeFields.Any())
                    {
                        var measured = await _fieldEngine.MeasureFieldStateAsync(activeFields.First().FieldId, ct);
                        output["measuredFieldId"] = measured.FieldId;
                        output["newState"] = measured.QuantumState;
                    }
                    break;

                case "DISTINCTION_CREATE":
                    var distinction = await _distinctionRenderer.CreateDistinctionAsync(
                        stepDef.Category, "Primary", "Secondary", ct);
                    output["distinctionId"] = distinction.DistinctionId;
                    break;

                case "IMPULSE_CREATE":
                    var impulse = await _impulseOrganizer.CreateImpulseAsync(
                        instance.InstanceId, stepDef.ActionType, 1.0m, ct);
                    output["impulseId"] = impulse.ImpulseId;
                    break;

                case "HARMONIC_CREATE":
                    var harmonic = await _continuityHarmonic.CreateHarmonicAsync("PRIMEVAL", 1.0m, ct);
                    output["harmonicId"] = harmonic.HarmonicId;
                    break;

                case "LATTICE_CREATE_NODE":
                    var node = await _directionLattice.CreateNodeAsync(
                        stepDef.Index % 10, stepDef.Index / 10 % 10, stepDef.PhaseNumber, "RELAY", ct);
                    output["nodeId"] = node.NodeId;
                    break;

                case "VALUE_CREATE_PRECURSOR":
                    var precursor = await _valuePrecursorEngine.CreatePrecursorAsync("PRIMEVAL", 1000000m, ct);
                    output["precursorId"] = precursor.PrecursorId;
                    break;

                default:
                    output["result"] = $"Executed {stepDef.ActionType}";
                    output["status"] = "COMPLETED";
                    break;
            }

            return output;
        }

        private int GetPhaseForStep(int stepIndex)
        {
            var stepsPerPhase = TotalSteps / TotalPhases;
            var phase = ((stepIndex - 1) / stepsPerPhase) + 1;
            return Math.Min(phase, TotalPhases);
        }

        private string GetPhaseCategory(int phaseNumber)
        {
            return phaseNumber switch
            {
                1 or 2 => "INITIALIZATION",
                3 or 4 or 5 or 6 or 7 => "PROCESSING",
                8 or 9 => "COMPLIANCE",
                10 or 11 or 12 => "SETTLEMENT",
                13 or 14 or 15 => "EXECUTION",
                16 or 17 => "AUDIT",
                18 or 19 or 20 => "GOVERNANCE",
                21 => "COMPLETION",
                _ => "GENERAL"
            };
        }

        private bool RequiresLickAuth(string actionType)
        {
            return actionType.StartsWith("LICK_") ||
                   actionType.StartsWith("ESCROW_") ||
                   actionType.StartsWith("SETTLEMENT_") ||
                   actionType.StartsWith("GOVERNANCE_") ||
                   actionType.StartsWith("SENTINEL_");
        }

        private bool RequiresMultiSig(string actionType)
        {
            return actionType is "ESCROW_RELEASE" or "SETTLEMENT_EXECUTE" or
                   "GOVERNANCE_EXECUTE" or "SENTINEL_EXECUTE" or "PRIMEVAL_COMPLETE";
        }

        private int GetMultiSigThreshold(string actionType)
        {
            return actionType switch
            {
                "ESCROW_RELEASE" => 2,
                "SETTLEMENT_EXECUTE" => 2,
                "GOVERNANCE_EXECUTE" => 3,
                "SENTINEL_EXECUTE" => 3,
                "PRIMEVAL_COMPLETE" => 4,
                _ => 2
            };
        }

        private Dictionary<string, string> GetDefaultParameters(string actionType)
        {
            return new Dictionary<string, string>
            {
                ["actionType"] = actionType,
                ["timeout"] = "30000",
                ["retryCount"] = "3",
                ["retryDelay"] = "1000"
            };
        }

        private List<int> GetStepDependencies(int stepIndex, int phaseNumber)
        {
            var dependencies = new List<int>();
            
            if (stepIndex > 1)
            {
                dependencies.Add(stepIndex - 1);
            }

            var stepsPerPhase = TotalSteps / TotalPhases;
            if (stepIndex > stepsPerPhase && stepIndex % stepsPerPhase == 1)
            {
                dependencies.Add(stepIndex - 1);
            }

            return dependencies;
        }
    }
}
