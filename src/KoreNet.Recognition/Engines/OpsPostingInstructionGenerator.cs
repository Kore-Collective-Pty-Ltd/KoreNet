using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using KoreNet.Recognition.Models;

namespace KoreNet.Recognition.Engines
{
    /// <summary>
    /// Ops Posting Instruction Generator Interface.
    /// Generates posting instructions in ops language only - no financial terminology.
    /// Version: 77.7.7
    /// </summary>
    public interface IOpsPostingInstructionGenerator
    {
        Task<OpsPostingInstructionResult> GenerateInstructionAsync(
            OpsPostingInstructionRequest request,
            CancellationToken ct = default);

        Task<List<OpsPostingInstruction>> GenerateBatchInstructionsAsync(
            List<OpsPostingInstructionRequest> requests,
            CancellationToken ct = default);

        Task<string> FormatInstructionForDisplayAsync(
            OpsPostingInstruction instruction,
            CancellationToken ct = default);

        Task<string> ExportInstructionsToPdfContentAsync(
            List<OpsPostingInstruction> instructions,
            EpochIdentifier epoch,
            CancellationToken ct = default);

        string DetermineOperationType(string sourceType, string targetType, bool isReversal);

        string DetermineExecutionPath(string bankCode, string operationType, decimal amount);

        string DetermineExecutionFlag(decimal amount, bool requiresDualControl, string operationType);

        EpochIdentifier GetCurrentEpoch();
    }

    /// <summary>
    /// Ops Posting Instruction Generator Implementation.
    /// Creates posting instructions using ops language only.
    /// </summary>
    public class OpsPostingInstructionGenerator : IOpsPostingInstructionGenerator
    {
        private readonly ILogger<OpsPostingInstructionGenerator> _logger;
        private readonly EpochIdentifier _currentEpoch;

        private static readonly Dictionary<string, BankOpsProfile> _bankOpsProfiles = new()
        {
            ["ABSA"] = new BankOpsProfile
            {
                BankCode = "ABSA",
                SupportsAutoPosting = true,
                RequiresDualControl = false,
                DefaultExecutionPath = OpsExecutionPath.TREASURY_DIRECT,
                HighValueThreshold = 1000000m,
                SupportedOperations = new List<string>
                {
                    OpsOperationType.CREDIT_ENTRY,
                    OpsOperationType.DEBIT_ENTRY,
                    OpsOperationType.TRANSFER_INTERNAL,
                    OpsOperationType.TRANSFER_EXTERNAL
                }
            },
            ["STANDARD"] = new BankOpsProfile
            {
                BankCode = "STANDARD",
                SupportsAutoPosting = true,
                RequiresDualControl = false,
                DefaultExecutionPath = OpsExecutionPath.TREASURY_DIRECT,
                HighValueThreshold = 1000000m,
                SupportedOperations = new List<string>
                {
                    OpsOperationType.CREDIT_ENTRY,
                    OpsOperationType.DEBIT_ENTRY,
                    OpsOperationType.TRANSFER_INTERNAL,
                    OpsOperationType.TRANSFER_EXTERNAL
                }
            },
            ["FNB"] = new BankOpsProfile
            {
                BankCode = "FNB",
                SupportsAutoPosting = true,
                RequiresDualControl = false,
                DefaultExecutionPath = OpsExecutionPath.TREASURY_DIRECT,
                HighValueThreshold = 1000000m,
                SupportedOperations = new List<string>
                {
                    OpsOperationType.CREDIT_ENTRY,
                    OpsOperationType.DEBIT_ENTRY,
                    OpsOperationType.TRANSFER_INTERNAL,
                    OpsOperationType.TRANSFER_EXTERNAL
                }
            },
            ["NEDBANK"] = new BankOpsProfile
            {
                BankCode = "NEDBANK",
                SupportsAutoPosting = true,
                RequiresDualControl = false,
                DefaultExecutionPath = OpsExecutionPath.TREASURY_DIRECT,
                HighValueThreshold = 1000000m,
                SupportedOperations = new List<string>
                {
                    OpsOperationType.CREDIT_ENTRY,
                    OpsOperationType.DEBIT_ENTRY,
                    OpsOperationType.TRANSFER_INTERNAL,
                    OpsOperationType.TRANSFER_EXTERNAL
                }
            },
            ["INVESTEC"] = new BankOpsProfile
            {
                BankCode = "INVESTEC",
                SupportsAutoPosting = true,
                RequiresDualControl = true,
                DefaultExecutionPath = OpsExecutionPath.TREASURY_DIRECT,
                HighValueThreshold = 500000m,
                SupportedOperations = new List<string>
                {
                    OpsOperationType.CREDIT_ENTRY,
                    OpsOperationType.DEBIT_ENTRY,
                    OpsOperationType.TRANSFER_INTERNAL,
                    OpsOperationType.TRANSFER_EXTERNAL,
                    OpsOperationType.NOSTRO_RELEASE
                }
            },
            ["CHASE"] = new BankOpsProfile
            {
                BankCode = "CHASE",
                SupportsAutoPosting = false,
                RequiresDualControl = true,
                DefaultExecutionPath = OpsExecutionPath.NOSTRO_VOSTRO,
                HighValueThreshold = 100000m,
                SupportedOperations = new List<string>
                {
                    OpsOperationType.CREDIT_ENTRY,
                    OpsOperationType.DEBIT_ENTRY,
                    OpsOperationType.NOSTRO_RELEASE,
                    OpsOperationType.VOSTRO_RELEASE
                }
            },
            ["CITI"] = new BankOpsProfile
            {
                BankCode = "CITI",
                SupportsAutoPosting = false,
                RequiresDualControl = true,
                DefaultExecutionPath = OpsExecutionPath.NOSTRO_VOSTRO,
                HighValueThreshold = 100000m,
                SupportedOperations = new List<string>
                {
                    OpsOperationType.CREDIT_ENTRY,
                    OpsOperationType.DEBIT_ENTRY,
                    OpsOperationType.NOSTRO_RELEASE,
                    OpsOperationType.VOSTRO_RELEASE
                }
            },
            ["HSBC"] = new BankOpsProfile
            {
                BankCode = "HSBC",
                SupportsAutoPosting = false,
                RequiresDualControl = true,
                DefaultExecutionPath = OpsExecutionPath.NOSTRO_VOSTRO,
                HighValueThreshold = 100000m,
                SupportedOperations = new List<string>
                {
                    OpsOperationType.CREDIT_ENTRY,
                    OpsOperationType.DEBIT_ENTRY,
                    OpsOperationType.NOSTRO_RELEASE,
                    OpsOperationType.VOSTRO_RELEASE
                }
            },
            ["ABN_AMRO"] = new BankOpsProfile
            {
                BankCode = "ABN_AMRO",
                SupportsAutoPosting = true,
                RequiresDualControl = true,
                DefaultExecutionPath = OpsExecutionPath.NOSTRO_VOSTRO,
                HighValueThreshold = 500000m,
                SupportedOperations = new List<string>
                {
                    OpsOperationType.CREDIT_ENTRY,
                    OpsOperationType.DEBIT_ENTRY,
                    OpsOperationType.TRANSFER_INTERNAL,
                    OpsOperationType.TRANSFER_EXTERNAL,
                    OpsOperationType.NOSTRO_RELEASE,
                    OpsOperationType.VOSTRO_RELEASE
                }
            },
            ["ING"] = new BankOpsProfile
            {
                BankCode = "ING",
                SupportsAutoPosting = true,
                RequiresDualControl = true,
                DefaultExecutionPath = OpsExecutionPath.NOSTRO_VOSTRO,
                HighValueThreshold = 500000m,
                SupportedOperations = new List<string>
                {
                    OpsOperationType.CREDIT_ENTRY,
                    OpsOperationType.DEBIT_ENTRY,
                    OpsOperationType.TRANSFER_INTERNAL,
                    OpsOperationType.TRANSFER_EXTERNAL,
                    OpsOperationType.NOSTRO_RELEASE,
                    OpsOperationType.VOSTRO_RELEASE
                }
            },
            ["WELLS_FARGO"] = new BankOpsProfile
            {
                BankCode = "WELLS_FARGO",
                SupportsAutoPosting = true,
                RequiresDualControl = true,
                DefaultExecutionPath = OpsExecutionPath.NOSTRO_VOSTRO,
                HighValueThreshold = 500000m,
                SupportedOperations = new List<string>
                {
                    OpsOperationType.CREDIT_ENTRY,
                    OpsOperationType.DEBIT_ENTRY,
                    OpsOperationType.TRANSFER_INTERNAL,
                    OpsOperationType.TRANSFER_EXTERNAL,
                    OpsOperationType.NOSTRO_RELEASE,
                    OpsOperationType.VOSTRO_RELEASE
                }
            },
            ["WISE"] = new BankOpsProfile
            {
                BankCode = "WISE",
                SupportsAutoPosting = true,
                RequiresDualControl = false,
                DefaultExecutionPath = OpsExecutionPath.TREASURY_DIRECT,
                HighValueThreshold = 250000m,
                SupportedOperations = new List<string>
                {
                    OpsOperationType.CREDIT_ENTRY,
                    OpsOperationType.DEBIT_ENTRY,
                    OpsOperationType.TRANSFER_INTERNAL,
                    OpsOperationType.TRANSFER_EXTERNAL
                }
            },
            ["CAPITEC_BIZ_OPS"] = new BankOpsProfile
            {
                BankCode = "CAPITEC_BIZ_OPS",
                SupportsAutoPosting = true,
                RequiresDualControl = false,
                DefaultExecutionPath = OpsExecutionPath.TREASURY_DIRECT,
                HighValueThreshold = 500000m,
                SupportedOperations = new List<string>
                {
                    OpsOperationType.CREDIT_ENTRY,
                    OpsOperationType.DEBIT_ENTRY,
                    OpsOperationType.TRANSFER_INTERNAL,
                    OpsOperationType.TRANSFER_EXTERNAL,
                    OpsOperationType.NOSTRO_RELEASE
                }
            },
            ["STANDARD_BANK"] = new BankOpsProfile
            {
                BankCode = "STANDARD_BANK",
                SupportsAutoPosting = true,
                RequiresDualControl = false,
                DefaultExecutionPath = OpsExecutionPath.TREASURY_DIRECT,
                HighValueThreshold = 1000000m,
                SupportedOperations = new List<string>
                {
                    OpsOperationType.CREDIT_ENTRY,
                    OpsOperationType.DEBIT_ENTRY,
                    OpsOperationType.TRANSFER_INTERNAL,
                    OpsOperationType.TRANSFER_EXTERNAL,
                    OpsOperationType.NOSTRO_RELEASE
                }
            },
            ["DEFAULT"] = new BankOpsProfile
            {
                BankCode = "DEFAULT",
                SupportsAutoPosting = false,
                RequiresDualControl = true,
                DefaultExecutionPath = OpsExecutionPath.MANUAL_POSTING,
                HighValueThreshold = 50000m,
                SupportedOperations = new List<string>
                {
                    OpsOperationType.CREDIT_ENTRY,
                    OpsOperationType.DEBIT_ENTRY,
                    OpsOperationType.JOURNAL_ENTRY
                }
            }
        };

        public OpsPostingInstructionGenerator(ILogger<OpsPostingInstructionGenerator> logger)
        {
            _logger = logger;
            _currentEpoch = EpochIdentifier.Generate();

            _logger.LogInformation(
                "OpsPostingInstructionGenerator initialized with EpochId: {EpochId}, GenesisHash: {GenesisHash}",
                _currentEpoch.EpochId,
                _currentEpoch.GenesisHash[..16]);
        }

        public EpochIdentifier GetCurrentEpoch() => _currentEpoch;

        public async Task<OpsPostingInstructionResult> GenerateInstructionAsync(
            OpsPostingInstructionRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "Generating ops posting instruction for operation: {OperationRef}",
                    SanitizeForLog(request.OperationReference));

                var operationType = DetermineOperationType(
                    request.SourceType,
                    request.TargetType,
                    request.IsReversal);

                var executionPath = DetermineExecutionPath(
                    request.BankCode,
                    operationType,
                    request.Amount);

                var executionFlag = DetermineExecutionFlag(
                    request.Amount,
                    request.RequiresDualControl,
                    operationType);

                var instructionId = GenerateInstructionId(request.OperationReference);

                var instruction = new OpsPostingInstruction
                {
                    InstructionId = instructionId,
                    EpochId = _currentEpoch.EpochId,
                    GenesisHash = _currentEpoch.GenesisHash,
                    OperationType = operationType,
                    SourceLedger = request.SourceLedger,
                    TargetLedger = request.TargetLedger,
                    SourceAccount = request.SourceAccount,
                    TargetAccount = request.TargetAccount,
                    Amount = request.Amount,
                    CurrencyCode = request.CurrencyCode,
                    ValueDate = request.ValueDate ?? DateTime.UtcNow.ToString("yyyyMMdd"),
                    ExecutionPath = executionPath,
                    ExecutionFlag = executionFlag,
                    Priority = DeterminePriority(request.Amount, request.IsUrgent),
                    Status = "PENDING",
                    ReferenceLine = $"OPS/{request.OperationReference}/{instructionId}",
                    NarrativeLine1 = GenerateNarrativeLine1(operationType, request),
                    NarrativeLine2 = GenerateNarrativeLine2(request),
                    NarrativeLine3 = GenerateNarrativeLine3(request),
                    NarrativeLine4 = $"EpochId: {_currentEpoch.EpochId}",
                    TechnicianNotes = GenerateTechnicianNotes(operationType, executionPath, executionFlag),
                    RequiredApprovals = DetermineRequiredApprovals(executionFlag, request.Amount),
                    CompletedApprovals = new List<string>(),
                    CreatedAt = DateTime.UtcNow,
                    Metadata = request.Metadata ?? new Dictionary<string, string>()
                };

                instruction.Metadata["GenesisHash"] = _currentEpoch.GenesisHash;
                instruction.Metadata["BankCode"] = request.BankCode;
                instruction.Metadata["OperationReference"] = request.OperationReference;

                _logger.LogInformation(
                    "Generated ops posting instruction {InstructionId}, Type: {Type}, Path: {Path}, Flag: {Flag}",
                    SanitizeForLog(instructionId),
                    operationType,
                    executionPath,
                    executionFlag);

                return new OpsPostingInstructionResult
                {
                    Success = true,
                    InstructionId = instructionId,
                    EpochId = _currentEpoch.EpochId,
                    GenesisHash = _currentEpoch.GenesisHash,
                    Instruction = instruction
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate ops posting instruction for {OperationRef}",
                    SanitizeForLog(request.OperationReference));

                return new OpsPostingInstructionResult
                {
                    Success = false,
                    ErrorCode = "GENERATION_FAILED",
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<List<OpsPostingInstruction>> GenerateBatchInstructionsAsync(
            List<OpsPostingInstructionRequest> requests,
            CancellationToken ct = default)
        {
            var instructions = new List<OpsPostingInstruction>();

            foreach (var request in requests)
            {
                var result = await GenerateInstructionAsync(request, ct);
                if (result.Success && result.Instruction != null)
                {
                    instructions.Add(result.Instruction);
                }
            }

            return instructions;
        }

        public Task<string> FormatInstructionForDisplayAsync(
            OpsPostingInstruction instruction,
            CancellationToken ct = default)
        {
            var sb = new StringBuilder();

            sb.AppendLine("================================================================================");
            sb.AppendLine("                        OPS POSTING INSTRUCTION");
            sb.AppendLine("================================================================================");
            sb.AppendLine();
            sb.AppendLine($"Instruction ID:     {instruction.InstructionId}");
            sb.AppendLine($"Epoch ID:           {instruction.EpochId}");
            sb.AppendLine($"Genesis Hash:       {instruction.GenesisHash[..32]}...");
            sb.AppendLine();
            sb.AppendLine("--------------------------------------------------------------------------------");
            sb.AppendLine("OPERATION DETAILS");
            sb.AppendLine("--------------------------------------------------------------------------------");
            sb.AppendLine($"Operation Type:     {instruction.OperationType}");
            sb.AppendLine($"Execution Path:     {instruction.ExecutionPath}");
            sb.AppendLine($"Execution Flag:     {instruction.ExecutionFlag}");
            sb.AppendLine($"Priority:           {instruction.Priority}");
            sb.AppendLine($"Status:             {instruction.Status}");
            sb.AppendLine();
            sb.AppendLine("--------------------------------------------------------------------------------");
            sb.AppendLine("LEDGER DETAILS");
            sb.AppendLine("--------------------------------------------------------------------------------");
            sb.AppendLine($"Source Ledger:      {instruction.SourceLedger}");
            sb.AppendLine($"Source Account:     {instruction.SourceAccount}");
            sb.AppendLine($"Target Ledger:      {instruction.TargetLedger}");
            sb.AppendLine($"Target Account:     {instruction.TargetAccount}");
            sb.AppendLine();
            sb.AppendLine("--------------------------------------------------------------------------------");
            sb.AppendLine("AMOUNT DETAILS");
            sb.AppendLine("--------------------------------------------------------------------------------");
            sb.AppendLine($"Amount:             {instruction.Amount:N2}");
            sb.AppendLine($"Currency:           {instruction.CurrencyCode}");
            sb.AppendLine($"Value Date:         {instruction.ValueDate}");
            sb.AppendLine();
            sb.AppendLine("--------------------------------------------------------------------------------");
            sb.AppendLine("NARRATIVE");
            sb.AppendLine("--------------------------------------------------------------------------------");
            sb.AppendLine($"Line 1:             {instruction.NarrativeLine1}");
            sb.AppendLine($"Line 2:             {instruction.NarrativeLine2}");
            sb.AppendLine($"Line 3:             {instruction.NarrativeLine3}");
            sb.AppendLine($"Line 4:             {instruction.NarrativeLine4}");
            sb.AppendLine($"Reference:          {instruction.ReferenceLine}");
            sb.AppendLine();
            sb.AppendLine("--------------------------------------------------------------------------------");
            sb.AppendLine("TECHNICIAN NOTES");
            sb.AppendLine("--------------------------------------------------------------------------------");
            sb.AppendLine(instruction.TechnicianNotes);
            sb.AppendLine();
            sb.AppendLine("--------------------------------------------------------------------------------");
            sb.AppendLine("APPROVALS");
            sb.AppendLine("--------------------------------------------------------------------------------");
            sb.AppendLine($"Required:           {string.Join(", ", instruction.RequiredApprovals)}");
            sb.AppendLine($"Completed:          {string.Join(", ", instruction.CompletedApprovals)}");
            sb.AppendLine();
            sb.AppendLine("--------------------------------------------------------------------------------");
            sb.AppendLine("TIMESTAMPS");
            sb.AppendLine("--------------------------------------------------------------------------------");
            sb.AppendLine($"Created At:         {instruction.CreatedAt:O}");
            sb.AppendLine($"Executed At:        {instruction.ExecutedAt?.ToString("O") ?? "N/A"}");
            sb.AppendLine($"Executed By:        {instruction.ExecutedBy}");
            sb.AppendLine();
            sb.AppendLine("================================================================================");

            return Task.FromResult(sb.ToString());
        }

        public Task<string> ExportInstructionsToPdfContentAsync(
            List<OpsPostingInstruction> instructions,
            EpochIdentifier epoch,
            CancellationToken ct = default)
        {
            var sb = new StringBuilder();

            sb.AppendLine("================================================================================");
            sb.AppendLine("                    OPS POSTING INSTRUCTIONS PACK");
            sb.AppendLine("================================================================================");
            sb.AppendLine();
            sb.AppendLine($"Epoch ID:           {epoch.EpochId}");
            sb.AppendLine($"Genesis Hash:       {epoch.GenesisHash}");
            sb.AppendLine($"Generated:          {DateTime.UtcNow:O}");
            sb.AppendLine($"Total Instructions: {instructions.Count}");
            sb.AppendLine();
            sb.AppendLine("================================================================================");
            sb.AppendLine();

            var instructionNumber = 1;
            foreach (var instruction in instructions)
            {
                sb.AppendLine($"INSTRUCTION #{instructionNumber}");
                sb.AppendLine("--------------------------------------------------------------------------------");
                sb.AppendLine($"ID:                 {instruction.InstructionId}");
                sb.AppendLine($"Type:               {instruction.OperationType}");
                sb.AppendLine($"Path:               {instruction.ExecutionPath}");
                sb.AppendLine($"Flag:               {instruction.ExecutionFlag}");
                sb.AppendLine($"Priority:           {instruction.Priority}");
                sb.AppendLine($"Status:             {instruction.Status}");
                sb.AppendLine();
                sb.AppendLine($"Source:             {instruction.SourceLedger} / {instruction.SourceAccount}");
                sb.AppendLine($"Target:             {instruction.TargetLedger} / {instruction.TargetAccount}");
                sb.AppendLine($"Amount:             {instruction.CurrencyCode} {instruction.Amount:N2}");
                sb.AppendLine($"Value Date:         {instruction.ValueDate}");
                sb.AppendLine();
                sb.AppendLine("Narrative:");
                sb.AppendLine($"  {instruction.NarrativeLine1}");
                sb.AppendLine($"  {instruction.NarrativeLine2}");
                sb.AppendLine($"  {instruction.NarrativeLine3}");
                sb.AppendLine($"  {instruction.NarrativeLine4}");
                sb.AppendLine();
                sb.AppendLine($"Reference:          {instruction.ReferenceLine}");
                sb.AppendLine($"Approvals Required: {string.Join(", ", instruction.RequiredApprovals)}");
                sb.AppendLine();
                sb.AppendLine("Technician Notes:");
                sb.AppendLine(instruction.TechnicianNotes);
                sb.AppendLine();
                sb.AppendLine("--------------------------------------------------------------------------------");
                sb.AppendLine();

                instructionNumber++;
            }

            sb.AppendLine("================================================================================");
            sb.AppendLine("                           END OF DOCUMENT");
            sb.AppendLine("================================================================================");

            return Task.FromResult(sb.ToString());
        }

        public string DetermineOperationType(string sourceType, string targetType, bool isReversal)
        {
            if (isReversal)
            {
                return OpsOperationType.REVERSAL_ENTRY;
            }

            var sourceUpper = sourceType.ToUpper();
            var targetUpper = targetType.ToUpper();

            if (sourceUpper == "SUSPENSE")
            {
                return OpsOperationType.SUSPENSE_RELEASE;
            }

            if (sourceUpper == "NOSTRO")
            {
                return OpsOperationType.NOSTRO_RELEASE;
            }

            if (sourceUpper == "VOSTRO")
            {
                return OpsOperationType.VOSTRO_RELEASE;
            }

            if (sourceUpper == "MIRROR")
            {
                return OpsOperationType.MIRROR_CLOSE;
            }

            if (sourceUpper == targetUpper || (sourceUpper.Contains("INTERNAL") && targetUpper.Contains("INTERNAL")))
            {
                return OpsOperationType.TRANSFER_INTERNAL;
            }

            if (sourceUpper.Contains("EXTERNAL") || targetUpper.Contains("EXTERNAL"))
            {
                return OpsOperationType.TRANSFER_EXTERNAL;
            }

            if (sourceUpper == "JOURNAL" || targetUpper == "JOURNAL")
            {
                return OpsOperationType.JOURNAL_ENTRY;
            }

            return OpsOperationType.CREDIT_ENTRY;
        }

        public string DetermineExecutionPath(string bankCode, string operationType, decimal amount)
        {
            var profile = _bankOpsProfiles.TryGetValue(bankCode.ToUpper(), out var p)
                ? p
                : _bankOpsProfiles["DEFAULT"];

            if (operationType == OpsOperationType.NOSTRO_RELEASE ||
                operationType == OpsOperationType.VOSTRO_RELEASE)
            {
                return OpsExecutionPath.NOSTRO_VOSTRO;
            }

            if (operationType == OpsOperationType.JOURNAL_ENTRY)
            {
                return OpsExecutionPath.INTERNAL_JOURNAL;
            }

            if (!profile.SupportsAutoPosting)
            {
                return OpsExecutionPath.MANUAL_POSTING;
            }

            if (amount > profile.HighValueThreshold)
            {
                return profile.RequiresDualControl
                    ? OpsExecutionPath.MANUAL_POSTING
                    : profile.DefaultExecutionPath;
            }

            return profile.DefaultExecutionPath;
        }

        public string DetermineExecutionFlag(decimal amount, bool requiresDualControl, string operationType)
        {
            if (requiresDualControl)
            {
                return OpsExecutionFlag.DUAL_CONTROL;
            }

            if (operationType == OpsOperationType.REVERSAL_ENTRY)
            {
                return OpsExecutionFlag.APPROVAL_REQUIRED;
            }

            if (amount > 1000000m)
            {
                return OpsExecutionFlag.APPROVAL_REQUIRED;
            }

            if (amount > 100000m)
            {
                return OpsExecutionFlag.DUAL_CONTROL;
            }

            return OpsExecutionFlag.AUTO_EXECUTE;
        }

        private string GenerateInstructionId(string operationReference)
        {
            var timestamp = DateTime.UtcNow.ToString("yyyyMMddHHmmss");
            var hash = ComputeShortHash($"{operationReference}|{timestamp}|{_currentEpoch.EpochId}");
            return $"OPI-{timestamp}-{hash}";
        }

        private string DeterminePriority(decimal amount, bool isUrgent)
        {
            if (isUrgent)
            {
                return "URGENT";
            }

            if (amount > 10000000m)
            {
                return "HIGH";
            }

            if (amount > 1000000m)
            {
                return "ELEVATED";
            }

            return "NORMAL";
        }

        private string GenerateNarrativeLine1(string operationType, OpsPostingInstructionRequest request)
        {
            return operationType switch
            {
                OpsOperationType.CREDIT_ENTRY => $"Credit entry to {request.TargetAccount}",
                OpsOperationType.DEBIT_ENTRY => $"Debit entry from {request.SourceAccount}",
                OpsOperationType.TRANSFER_INTERNAL => $"Internal transfer {request.SourceAccount} to {request.TargetAccount}",
                OpsOperationType.TRANSFER_EXTERNAL => $"External transfer to {request.TargetAccount}",
                OpsOperationType.SUSPENSE_RELEASE => $"Release from suspense to {request.TargetAccount}",
                OpsOperationType.MIRROR_CLOSE => $"Close mirror entry for {request.SourceAccount}",
                OpsOperationType.NOSTRO_RELEASE => $"Nostro release to {request.TargetAccount}",
                OpsOperationType.VOSTRO_RELEASE => $"Vostro release from {request.SourceAccount}",
                OpsOperationType.JOURNAL_ENTRY => $"Journal entry {request.SourceAccount} to {request.TargetAccount}",
                OpsOperationType.REVERSAL_ENTRY => $"Reversal of {request.OperationReference}",
                _ => $"Operation {operationType}"
            };
        }

        private string GenerateNarrativeLine2(OpsPostingInstructionRequest request)
        {
            return $"Amount: {request.CurrencyCode} {request.Amount:N2}";
        }

        private string GenerateNarrativeLine3(OpsPostingInstructionRequest request)
        {
            return $"Ref: {request.OperationReference}";
        }

        private string GenerateTechnicianNotes(string operationType, string executionPath, string executionFlag)
        {
            var sb = new StringBuilder();

            sb.AppendLine($"Operation Type: {operationType}");
            sb.AppendLine($"Execution Path: {executionPath}");
            sb.AppendLine($"Execution Flag: {executionFlag}");
            sb.AppendLine();

            switch (executionPath)
            {
                case OpsExecutionPath.TREASURY_DIRECT:
                    sb.AppendLine("STEPS:");
                    sb.AppendLine("1. Verify source account balance");
                    sb.AppendLine("2. Execute posting via treasury system");
                    sb.AppendLine("3. Confirm posting completion");
                    sb.AppendLine("4. Update ledger status");
                    break;

                case OpsExecutionPath.NOSTRO_VOSTRO:
                    sb.AppendLine("STEPS:");
                    sb.AppendLine("1. Verify nostro/vostro account status");
                    sb.AppendLine("2. Confirm correspondent bank acknowledgment");
                    sb.AppendLine("3. Execute release posting");
                    sb.AppendLine("4. Update mirror entries");
                    sb.AppendLine("5. Confirm final status");
                    break;

                case OpsExecutionPath.MANUAL_POSTING:
                    sb.AppendLine("STEPS:");
                    sb.AppendLine("1. Obtain required approvals");
                    sb.AppendLine("2. Verify all documentation");
                    sb.AppendLine("3. Execute manual posting");
                    sb.AppendLine("4. Dual-verify posting completion");
                    sb.AppendLine("5. Update audit trail");
                    break;

                case OpsExecutionPath.INTERNAL_JOURNAL:
                    sb.AppendLine("STEPS:");
                    sb.AppendLine("1. Verify journal entry details");
                    sb.AppendLine("2. Execute journal posting");
                    sb.AppendLine("3. Confirm debit/credit balance");
                    sb.AppendLine("4. Update ledger");
                    break;

                default:
                    sb.AppendLine("STEPS:");
                    sb.AppendLine("1. Review instruction details");
                    sb.AppendLine("2. Execute posting");
                    sb.AppendLine("3. Confirm completion");
                    break;
            }

            if (executionFlag == OpsExecutionFlag.DUAL_CONTROL)
            {
                sb.AppendLine();
                sb.AppendLine("NOTE: Dual control required - two authorized personnel must approve.");
            }

            if (executionFlag == OpsExecutionFlag.APPROVAL_REQUIRED)
            {
                sb.AppendLine();
                sb.AppendLine("NOTE: Supervisor approval required before execution.");
            }

            return sb.ToString();
        }

        private List<string> DetermineRequiredApprovals(string executionFlag, decimal amount)
        {
            var approvals = new List<string>();

            switch (executionFlag)
            {
                case OpsExecutionFlag.DUAL_CONTROL:
                    approvals.Add("PRIMARY_OPERATOR");
                    approvals.Add("SECONDARY_OPERATOR");
                    break;

                case OpsExecutionFlag.APPROVAL_REQUIRED:
                    approvals.Add("SUPERVISOR");
                    break;

                case OpsExecutionFlag.MANUAL_ONLY:
                    approvals.Add("SUPERVISOR");
                    approvals.Add("COMPLIANCE_OFFICER");
                    break;
            }

            if (amount > 10000000m)
            {
                if (!approvals.Contains("SENIOR_MANAGER"))
                    approvals.Add("SENIOR_MANAGER");
            }

            return approvals;
        }

        private string ComputeShortHash(string input)
        {
            using var sha256 = SHA256.Create();
            var hash = sha256.ComputeHash(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(hash)[..12].ToUpper();
        }

        private string SanitizeForLog(string? input)
        {
            if (string.IsNullOrEmpty(input))
                return string.Empty; // Production: empty string return

            return input
                .Replace("\r", "")
                .Replace("\n", " ")
                .Replace("\t", " ");
        }
    }

    /// <summary>
    /// Bank ops profile for determining execution paths.
    /// </summary>
    public class BankOpsProfile
    {
        public string BankCode { get; set; } = string.Empty;
        public bool SupportsAutoPosting { get; set; }
        public bool RequiresDualControl { get; set; }
        public string DefaultExecutionPath { get; set; } = string.Empty;
        public decimal HighValueThreshold { get; set; }
        public List<string> SupportedOperations { get; set; } = new();
    }

    /// <summary>
    /// Request to generate an ops posting instruction.
    /// </summary>
    public class OpsPostingInstructionRequest
    {
        public string OperationReference { get; set; } = string.Empty;
        public string SourceLedger { get; set; } = string.Empty;
        public string TargetLedger { get; set; } = string.Empty;
        public string SourceAccount { get; set; } = string.Empty;
        public string TargetAccount { get; set; } = string.Empty;
        public string SourceType { get; set; } = string.Empty;
        public string TargetType { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string CurrencyCode { get; set; } = string.Empty;
        public string? ValueDate { get; set; }
        public string BankCode { get; set; } = string.Empty;
        public bool IsReversal { get; set; }
        public bool IsUrgent { get; set; }
        public bool RequiresDualControl { get; set; }
        public Dictionary<string, string>? Metadata { get; set; }
    }

    /// <summary>
    /// Result of ops posting instruction generation.
    /// </summary>
    public class OpsPostingInstructionResult
    {
        public bool Success { get; set; }
        public string InstructionId { get; set; } = string.Empty;
        public string EpochId { get; set; } = string.Empty;
        public string GenesisHash { get; set; } = string.Empty;
        public OpsPostingInstruction? Instruction { get; set; }
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }
}
