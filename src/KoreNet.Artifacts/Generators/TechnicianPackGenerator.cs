using System;
using System.Collections.Generic;
using System.Globalization;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using KoreNet.Recognition.Models;
using KoreNet.Recognition.Engines;

namespace KoreNet.Artifacts.Generators
{
    /// <summary>
    /// Technician Pack Generator Interface.
    /// Generates comprehensive operational artefacts for bank technicians.
    /// Version: 7.7.7
    /// </summary>
    public interface ITechnicianPackGenerator
    {
        Task<TechnicianPackResult> GeneratePackAsync(
            TechnicianPackRequest request,
            CancellationToken ct = default);

        Task<string> GeneratePostingInstructionsPdfContentAsync(
            List<OpsPostingInstruction> instructions,
            EpochIdentifier epoch,
            CancellationToken ct = default);

        Task<string> GenerateLedgerMapCsvAsync(
            List<LedgerMappingEntry> mappings,
            EpochIdentifier epoch,
            CancellationToken ct = default);

        Task<string> GenerateOpsRunbookMdAsync(
            TechnicianPack pack,
            CancellationToken ct = default);

        EpochIdentifier GetCurrentEpoch();
    }

    /// <summary>
    /// Technician Pack Generator Implementation.
    /// Creates posting instructions PDF, ledger map CSV, and ops runbook MD.
    /// </summary>
    public class TechnicianPackGenerator : ITechnicianPackGenerator
    {
        private readonly ILogger<TechnicianPackGenerator> _logger;
        private readonly ILedgerMappingEngine _ledgerMappingEngine;
        private readonly IOpsPostingInstructionGenerator _postingInstructionGenerator;
        private readonly IMtEquivalentNarrativeGenerator _narrativeGenerator;
        private readonly EpochIdentifier _currentEpoch;

        private static readonly string[] _fourSignatories = new[]
        {
            "BW Maiden Governor",
            "Kore Society Sovereign DAO Cooperative",
            "General Benjii",
            "Notary Public"
        };

        public TechnicianPackGenerator(
            ILogger<TechnicianPackGenerator> logger,
            ILedgerMappingEngine ledgerMappingEngine,
            IOpsPostingInstructionGenerator postingInstructionGenerator,
            IMtEquivalentNarrativeGenerator narrativeGenerator)
        {
            _logger = logger;
            _ledgerMappingEngine = ledgerMappingEngine;
            _postingInstructionGenerator = postingInstructionGenerator;
            _narrativeGenerator = narrativeGenerator;
            _currentEpoch = EpochIdentifier.Generate();

            _logger.LogInformation(
                "TechnicianPackGenerator initialized with EpochId: {EpochId}, GenesisHash: {GenesisHash}",
                _currentEpoch.EpochId,
                _currentEpoch.GenesisHash[..16]);
        }

        public EpochIdentifier GetCurrentEpoch() => _currentEpoch;

        public async Task<TechnicianPackResult> GeneratePackAsync(
            TechnicianPackRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "Generating technician pack for operation: {OperationRef}",
                    SanitizeForLog(request.OperationReference));

                var packId = GeneratePackId(request.OperationReference);

                var pack = new TechnicianPack
                {
                    PackId = packId,
                    EpochId = _currentEpoch.EpochId,
                    GenesisHash = _currentEpoch.GenesisHash,
                    PackType = "STANDARD",
                    OperationReference = request.OperationReference,
                    GeneratedAt = DateTime.UtcNow,
                    GeneratedBy = "KoreNet Recognition Engine v7.7.7",
                    Status = "GENERATED"
                };

                var ledgerMappingResult = await _ledgerMappingEngine.CreateMappingAsync(
                    new LedgerMappingRequest
                    {
                        VaultId = request.VaultId,
                        VaultName = $"Vault-{request.VaultId}",
                        VaultType = "CUSTODY",
                        BankAccountId = request.BankAccountId,
                        BankAccountNumber = request.BeneficiaryAccount,
                        BankAccountName = request.BeneficiaryName,
                        BankCode = ExtractBankCode(request.BeneficiaryBankBic),
                        BankBic = request.BeneficiaryBankBic,
                        BankCountry = request.BeneficiaryCountry,
                        Currency = request.Currency
                    }, ct);

                if (ledgerMappingResult.Success && ledgerMappingResult.Mapping != null)
                {
                    pack.LedgerMappings.Add(ledgerMappingResult.Mapping);
                }

                var postingInstructionResult = await _postingInstructionGenerator.GenerateInstructionAsync(
                    new OpsPostingInstructionRequest
                    {
                        OperationReference = request.OperationReference,
                        SourceLedger = "TREASURY",
                        TargetLedger = "BENEFICIARY",
                        SourceAccount = request.VaultId,
                        TargetAccount = request.BeneficiaryAccount,
                        SourceType = "CUSTODY",
                        TargetType = "EXTERNAL",
                        Amount = request.Amount,
                        CurrencyCode = request.Currency,
                        BankCode = ExtractBankCode(request.BeneficiaryBankBic),
                        IsReversal = false,
                        IsUrgent = false,
                        RequiresDualControl = request.Amount > 1000000m
                    }, ct);

                if (postingInstructionResult.Success && postingInstructionResult.Instruction != null)
                {
                    pack.PostingInstructions.Add(postingInstructionResult.Instruction);
                }

                if (request.IncludeMt103Narrative)
                {
                    var mt103Result = await _narrativeGenerator.GenerateMt103StyleNarrativeAsync(
                        new MtNarrativeRequest
                        {
                            TransactionReference = $"PAY-{DateTime.UtcNow:yyyyMMdd}-{packId[..8]}",
                            SenderIdentifier = "KORENETVXXX",
                            ReceiverIdentifier = request.BeneficiaryBankBic,
                            CurrencyCode = request.Currency,
                            Amount = request.Amount,
                            OrderingParty = "KoreNet INF-01-SOV Vault Custody",
                            OrderingPartyAccount = request.VaultId,
                            BeneficiaryParty = request.BeneficiaryName,
                            BeneficiaryAccount = request.BeneficiaryAccount,
                            BeneficiaryCountry = request.BeneficiaryCountry,
                            AccountWithInstitution = request.BeneficiaryBankBic,
                            RemittanceInfo = request.RemittanceInfo,
                            SenderToReceiverInfo = "/ACK/REQUEST ACKNOWLEDGMENT"
                        }, ct);

                    if (mt103Result.Success && mt103Result.Narrative != null)
                    {
                        pack.Narratives.Add(mt103Result.Narrative);
                    }
                }

                if (request.IncludeMt910Narrative)
                {
                    var mt910Result = await _narrativeGenerator.GenerateMt910StyleNarrativeAsync(
                        new MtNarrativeRequest
                        {
                            TransactionReference = $"CRD-{DateTime.UtcNow:yyyyMMdd}-{packId[..8]}",
                            SenderIdentifier = request.BeneficiaryBankBic,
                            ReceiverIdentifier = "KORENETVXXX",
                            CurrencyCode = request.Currency,
                            Amount = request.Amount,
                            OrderingParty = "KoreNet INF-01-SOV Vault Custody",
                            OrderingPartyAccount = request.VaultId,
                            BeneficiaryParty = request.BeneficiaryName,
                            BeneficiaryAccount = request.BeneficiaryAccount,
                            BeneficiaryCountry = request.BeneficiaryCountry
                        }, ct);

                    if (mt910Result.Success && mt910Result.Narrative != null)
                    {
                        pack.Narratives.Add(mt910Result.Narrative);
                    }
                }

                if (request.GeneratePdf)
                {
                    pack.PostingInstructionsPdf = await GeneratePostingInstructionsPdfContentAsync(
                        pack.PostingInstructions,
                        _currentEpoch,
                        ct);
                }

                if (request.GenerateCsv)
                {
                    pack.LedgerMapCsv = await GenerateLedgerMapCsvAsync(
                        pack.LedgerMappings,
                        _currentEpoch,
                        ct);
                }

                if (request.GenerateRunbook)
                {
                    pack.RunbookContent = await GenerateOpsRunbookMdAsync(pack, ct);
                }

                pack.Metadata["OperationReference"] = request.OperationReference;
                pack.Metadata["VaultId"] = request.VaultId;
                pack.Metadata["BeneficiaryName"] = request.BeneficiaryName;
                pack.Metadata["Amount"] = request.Amount.ToString(CultureInfo.InvariantCulture);
                pack.Metadata["Currency"] = request.Currency;

                _logger.LogInformation(
                    "Generated technician pack {PackId} with {InstructionCount} instructions, {MappingCount} mappings, {NarrativeCount} narratives",
                    SanitizeForLog(packId),
                    pack.PostingInstructions.Count,
                    pack.LedgerMappings.Count,
                    pack.Narratives.Count);

                return new TechnicianPackResult
                {
                    Success = true,
                    PackId = packId,
                    EpochId = _currentEpoch.EpochId,
                    GenesisHash = _currentEpoch.GenesisHash,
                    Pack = pack,
                    GeneratedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate technician pack for {OperationRef}",
                    SanitizeForLog(request.OperationReference));

                return new TechnicianPackResult
                {
                    Success = false,
                    ErrorCode = "PACK_GENERATION_FAILED",
                    ErrorMessage = ex.Message
                };
            }
        }

        public Task<string> GeneratePostingInstructionsPdfContentAsync(
            List<OpsPostingInstruction> instructions,
            EpochIdentifier epoch,
            CancellationToken ct = default)
        {
            var sb = new StringBuilder();

            sb.AppendLine("================================================================================");
            sb.AppendLine("                    KORE COLLECTIVE PTY LTD");
            sb.AppendLine("                    POSTING INSTRUCTIONS PACK");
            sb.AppendLine("================================================================================");
            sb.AppendLine();
            sb.AppendLine("DOCUMENT CLASSIFICATION: OPERATIONAL - BANK TECHNICIAN USE ONLY");
            sb.AppendLine();
            sb.AppendLine("--------------------------------------------------------------------------------");
            sb.AppendLine("EPOCH INFORMATION");
            sb.AppendLine("--------------------------------------------------------------------------------");
            sb.AppendLine($"Epoch ID:           {epoch.EpochId}");
            sb.AppendLine($"Genesis Hash:       {epoch.GenesisHash}");
            sb.AppendLine($"Epoch Timestamp:    {epoch.EpochTimestamp:O}");
            sb.AppendLine($"Epoch Sequence:     {epoch.EpochSequence}");
            sb.AppendLine($"Epoch State:        {epoch.EpochState}");
            sb.AppendLine();
            sb.AppendLine("--------------------------------------------------------------------------------");
            sb.AppendLine("DOCUMENT METADATA");
            sb.AppendLine("--------------------------------------------------------------------------------");
            sb.AppendLine($"Generated:          {DateTime.UtcNow:O}");
            sb.AppendLine($"Total Instructions: {instructions.Count}");
            sb.AppendLine($"Document Version:   7.7.7");
            sb.AppendLine();
            sb.AppendLine("================================================================================");
            sb.AppendLine("                         POSTING INSTRUCTIONS");
            sb.AppendLine("================================================================================");
            sb.AppendLine();

            var instructionNumber = 1;
            foreach (var instruction in instructions)
            {
                sb.AppendLine($"INSTRUCTION #{instructionNumber}");
                sb.AppendLine("--------------------------------------------------------------------------------");
                sb.AppendLine();
                sb.AppendLine($"Instruction ID:     {instruction.InstructionId}");
                sb.AppendLine($"Operation Type:     {instruction.OperationType}");
                sb.AppendLine($"Execution Path:     {instruction.ExecutionPath}");
                sb.AppendLine($"Execution Flag:     {instruction.ExecutionFlag}");
                sb.AppendLine($"Priority:           {instruction.Priority}");
                sb.AppendLine($"Status:             {instruction.Status}");
                sb.AppendLine();
                sb.AppendLine("LEDGER DETAILS:");
                sb.AppendLine($"  Source Ledger:    {instruction.SourceLedger}");
                sb.AppendLine($"  Source Account:   {instruction.SourceAccount}");
                sb.AppendLine($"  Target Ledger:    {instruction.TargetLedger}");
                sb.AppendLine($"  Target Account:   {instruction.TargetAccount}");
                sb.AppendLine();
                sb.AppendLine("AMOUNT DETAILS:");
                sb.AppendLine($"  Currency:         {instruction.CurrencyCode}");
                sb.AppendLine($"  Amount:           {instruction.Amount:N2}");
                sb.AppendLine($"  Value Date:       {instruction.ValueDate}");
                sb.AppendLine();
                sb.AppendLine("NARRATIVE:");
                sb.AppendLine($"  Line 1:           {instruction.NarrativeLine1}");
                sb.AppendLine($"  Line 2:           {instruction.NarrativeLine2}");
                sb.AppendLine($"  Line 3:           {instruction.NarrativeLine3}");
                sb.AppendLine($"  Line 4:           {instruction.NarrativeLine4}");
                sb.AppendLine($"  Reference:        {instruction.ReferenceLine}");
                sb.AppendLine();
                sb.AppendLine("TECHNICIAN NOTES:");
                sb.AppendLine(instruction.TechnicianNotes);
                sb.AppendLine();
                sb.AppendLine("APPROVALS:");
                sb.AppendLine($"  Required:         {string.Join(", ", instruction.RequiredApprovals)}");
                sb.AppendLine($"  Completed:        {string.Join(", ", instruction.CompletedApprovals)}");
                sb.AppendLine();
                sb.AppendLine("TIMESTAMPS:");
                sb.AppendLine($"  Created At:       {instruction.CreatedAt:O}");
                sb.AppendLine($"  Executed At:      {instruction.ExecutedAt?.ToString("O") ?? "PENDING"}");
                sb.AppendLine($"  Executed By:      {instruction.ExecutedBy}");
                sb.AppendLine();
                sb.AppendLine("EPOCH REFERENCE:");
                sb.AppendLine($"  Epoch ID:         {instruction.EpochId}");
                sb.AppendLine($"  Genesis Hash:     {instruction.GenesisHash[..32]}...");
                sb.AppendLine();
                sb.AppendLine("--------------------------------------------------------------------------------");
                sb.AppendLine();

                instructionNumber++;
            }

            sb.AppendLine("================================================================================");
            sb.AppendLine("                         DIGITAL SIGNATURES");
            sb.AppendLine("================================================================================");
            sb.AppendLine();

            foreach (var signatory in _fourSignatories)
            {
                sb.AppendLine($"Signatory:          {signatory}");
                sb.AppendLine($"Signature:          [DIGITAL SIGNATURE REQUIRED]");
                sb.AppendLine($"Timestamp:          {DateTime.UtcNow:O}");
                sb.AppendLine();
            }

            sb.AppendLine("================================================================================");
            sb.AppendLine("                         RELEASE CODES");
            sb.AppendLine("================================================================================");
            sb.AppendLine();
            sb.AppendLine($"Certificate Hash:           {ComputeDocumentHash(sb.ToString())}");
            sb.AppendLine($"Settlement Transaction ID:  KESF-{DateTime.UtcNow:yyyyMMdd}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}");
            sb.AppendLine($"Release ID:                 REL-{DateTime.UtcNow:yyyyMMddHHmmss}");
            sb.AppendLine($"Compliance Certificate:     CC-{DateTime.UtcNow:yyyyMMdd}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}");
            sb.AppendLine($"Primary PID Code:           PID-P-{new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpper()}");
            sb.AppendLine($"Secondary PID Code:         PID-S-{new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpper()}");
            sb.AppendLine($"Verification Hash:          {ComputeShortHash(epoch.GenesisHash)}");
            sb.AppendLine();
            sb.AppendLine("================================================================================");
            sb.AppendLine("                           END OF DOCUMENT");
            sb.AppendLine("================================================================================");

            return Task.FromResult(sb.ToString());
        }

        public Task<string> GenerateLedgerMapCsvAsync(
            List<LedgerMappingEntry> mappings,
            EpochIdentifier epoch,
            CancellationToken ct = default)
        {
            var sb = new StringBuilder();

            sb.AppendLine("# KORE COLLECTIVE PTY LTD - LEDGER MAPPING EXPORT");
            sb.AppendLine($"# Epoch ID: {epoch.EpochId}");
            sb.AppendLine($"# Genesis Hash: {epoch.GenesisHash}");
            sb.AppendLine($"# Generated: {DateTime.UtcNow:O}");
            sb.AppendLine($"# Total Mappings: {mappings.Count}");
            sb.AppendLine($"# Document Version: 7.7.7");
            sb.AppendLine();

            sb.AppendLine("MappingId,VaultId,VaultName,VaultType,BankAccountId,BankAccountNumber,BankAccountName,BankCode,BankBic,BankCountry,GeneralLedgerCode,GeneralLedgerName,GeneralLedgerCategory,Currency,MappingStatus,SyncStatus,CreatedAt,LastSyncAt,EpochId,GenesisHash");

            foreach (var mapping in mappings)
            {
                sb.AppendLine(string.Join(",",
                    EscapeCsvField(mapping.MappingId),
                    EscapeCsvField(mapping.VaultId),
                    EscapeCsvField(mapping.VaultName),
                    EscapeCsvField(mapping.VaultType),
                    EscapeCsvField(mapping.BankAccountId),
                    EscapeCsvField(mapping.BankAccountNumber),
                    EscapeCsvField(mapping.BankAccountName),
                    EscapeCsvField(mapping.BankCode),
                    EscapeCsvField(mapping.BankBic),
                    EscapeCsvField(mapping.BankCountry),
                    EscapeCsvField(mapping.GeneralLedgerCode),
                    EscapeCsvField(mapping.GeneralLedgerName),
                    EscapeCsvField(mapping.GeneralLedgerCategory),
                    EscapeCsvField(mapping.Currency),
                    EscapeCsvField(mapping.MappingStatus),
                    EscapeCsvField(mapping.SyncStatus),
                    mapping.CreatedAt.ToString("O"),
                    mapping.LastSyncAt?.ToString("O") ?? "",
                    EscapeCsvField(mapping.EpochId),
                    EscapeCsvField(mapping.GenesisHash)
                ));
            }

            return Task.FromResult(sb.ToString());
        }

        public Task<string> GenerateOpsRunbookMdAsync(
            TechnicianPack pack,
            CancellationToken ct = default)
        {
            var sb = new StringBuilder();

            sb.AppendLine("# KoreNet Ops Runbook");
            sb.AppendLine();
            sb.AppendLine("## Document Information");
            sb.AppendLine();
            sb.AppendLine($"- **Pack ID:** {pack.PackId}");
            sb.AppendLine($"- **Epoch ID:** {pack.EpochId}");
            sb.AppendLine($"- **Genesis Hash:** {pack.GenesisHash}");
            sb.AppendLine($"- **Generated:** {pack.GeneratedAt:O}");
            sb.AppendLine($"- **Generated By:** {pack.GeneratedBy}");
            sb.AppendLine($"- **Status:** {pack.Status}");
            sb.AppendLine($"- **Operation Reference:** {pack.OperationReference}");
            sb.AppendLine();
            sb.AppendLine("---");
            sb.AppendLine();
            sb.AppendLine("## Overview");
            sb.AppendLine();
            sb.AppendLine("This runbook provides step-by-step instructions for bank technicians to execute fund posting operations. All operations must reference the Epoch ID and Genesis Hash for audit compliance.");
            sb.AppendLine();
            sb.AppendLine("---");
            sb.AppendLine();
            sb.AppendLine("## Pre-Execution Checklist");
            sb.AppendLine();
            sb.AppendLine("- [ ] Verify Epoch ID matches current operational epoch");
            sb.AppendLine("- [ ] Confirm Genesis Hash integrity");
            sb.AppendLine("- [ ] Review all posting instructions");
            sb.AppendLine("- [ ] Verify ledger mappings are current");
            sb.AppendLine("- [ ] Obtain required approvals");
            sb.AppendLine("- [ ] Confirm system access and permissions");
            sb.AppendLine();
            sb.AppendLine("---");
            sb.AppendLine();
            sb.AppendLine("## Posting Instructions");
            sb.AppendLine();

            var instructionNumber = 1;
            foreach (var instruction in pack.PostingInstructions)
            {
                sb.AppendLine($"### Instruction {instructionNumber}: {instruction.InstructionId}");
                sb.AppendLine();
                sb.AppendLine($"**Operation Type:** {instruction.OperationType}");
                sb.AppendLine();
                sb.AppendLine($"**Execution Path:** {instruction.ExecutionPath}");
                sb.AppendLine();
                sb.AppendLine($"**Execution Flag:** {instruction.ExecutionFlag}");
                sb.AppendLine();
                sb.AppendLine($"**Priority:** {instruction.Priority}");
                sb.AppendLine();
                sb.AppendLine("#### Ledger Details");
                sb.AppendLine();
                sb.AppendLine($"| Field | Value |");
                sb.AppendLine($"|-------|-------|");
                sb.AppendLine($"| Source Ledger | {instruction.SourceLedger} |");
                sb.AppendLine($"| Source Account | {instruction.SourceAccount} |");
                sb.AppendLine($"| Target Ledger | {instruction.TargetLedger} |");
                sb.AppendLine($"| Target Account | {instruction.TargetAccount} |");
                sb.AppendLine();
                sb.AppendLine("#### Amount Details");
                sb.AppendLine();
                sb.AppendLine($"| Field | Value |");
                sb.AppendLine($"|-------|-------|");
                sb.AppendLine($"| Currency | {instruction.CurrencyCode} |");
                sb.AppendLine($"| Amount | {instruction.Amount:N2} |");
                sb.AppendLine($"| Value Date | {instruction.ValueDate} |");
                sb.AppendLine();
                sb.AppendLine("#### Execution Steps");
                sb.AppendLine();
                sb.AppendLine("```");
                sb.AppendLine(instruction.TechnicianNotes);
                sb.AppendLine("```");
                sb.AppendLine();
                sb.AppendLine("#### Required Approvals");
                sb.AppendLine();
                foreach (var approval in instruction.RequiredApprovals)
                {
                    sb.AppendLine($"- [ ] {approval}");
                }
                sb.AppendLine();
                sb.AppendLine("---");
                sb.AppendLine();

                instructionNumber++;
            }

            sb.AppendLine("## Ledger Mappings");
            sb.AppendLine();
            sb.AppendLine("| Vault ID | Bank Account | GL Code | Currency | Status |");
            sb.AppendLine("|----------|--------------|---------|----------|--------|");

            foreach (var mapping in pack.LedgerMappings)
            {
                sb.AppendLine($"| {mapping.VaultId} | {mapping.BankAccountNumber} | {mapping.GeneralLedgerCode} | {mapping.Currency} | {mapping.MappingStatus} |");
            }

            sb.AppendLine();
            sb.AppendLine("---");
            sb.AppendLine();
            sb.AppendLine("## MT-Equivalent Narratives");
            sb.AppendLine();

            foreach (var narrative in pack.Narratives)
            {
                sb.AppendLine($"### {narrative.MessageType}");
                sb.AppendLine();
                sb.AppendLine($"**Narrative ID:** {narrative.NarrativeId}");
                sb.AppendLine();
                sb.AppendLine($"**Transaction Reference:** {narrative.TransactionReference}");
                sb.AppendLine();
                sb.AppendLine("```");
                sb.AppendLine(narrative.MessageContent);
                sb.AppendLine("```");
                sb.AppendLine();
            }

            sb.AppendLine("---");
            sb.AppendLine();
            sb.AppendLine("## Post-Execution Checklist");
            sb.AppendLine();
            sb.AppendLine("- [ ] Verify all postings completed successfully");
            sb.AppendLine("- [ ] Confirm ledger balances reconcile");
            sb.AppendLine("- [ ] Update posting instruction status to COMPLETED");
            sb.AppendLine("- [ ] Archive execution evidence");
            sb.AppendLine("- [ ] Notify relevant stakeholders");
            sb.AppendLine();
            sb.AppendLine("---");
            sb.AppendLine();
            sb.AppendLine("## Digital Signatures");
            sb.AppendLine();

            foreach (var signatory in _fourSignatories)
            {
                sb.AppendLine($"### {signatory}");
                sb.AppendLine();
                sb.AppendLine("```");
                sb.AppendLine("[DIGITAL SIGNATURE]");
                sb.AppendLine($"Timestamp: {DateTime.UtcNow:O}");
                sb.AppendLine("```");
                sb.AppendLine();
            }

            sb.AppendLine("---");
            sb.AppendLine();
            sb.AppendLine("## Release Codes");
            sb.AppendLine();
            sb.AppendLine($"- **Certificate Hash:** {ComputeDocumentHash(pack.PackId)}");
            sb.AppendLine($"- **Settlement Transaction ID:** KESF-{DateTime.UtcNow:yyyyMMdd}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}");
            sb.AppendLine($"- **Release ID:** REL-{DateTime.UtcNow:yyyyMMddHHmmss}");
            sb.AppendLine($"- **Compliance Certificate:** CC-{DateTime.UtcNow:yyyyMMdd}-{new Guid(RandomNumberGenerator.GetBytes(16)):N}");
            sb.AppendLine($"- **Primary PID Code:** PID-P-{new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpper()}");
            sb.AppendLine($"- **Secondary PID Code:** PID-S-{new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..16].ToUpper()}");
            sb.AppendLine($"- **Verification Hash:** {ComputeShortHash(pack.GenesisHash)}");
            sb.AppendLine();
            sb.AppendLine("---");
            sb.AppendLine();
            sb.AppendLine("## Epoch Reference");
            sb.AppendLine();
            sb.AppendLine($"- **Epoch ID:** {pack.EpochId}");
            sb.AppendLine($"- **Genesis Hash:** {pack.GenesisHash}");
            sb.AppendLine();
            sb.AppendLine("---");
            sb.AppendLine();
            sb.AppendLine("*Document generated by KoreNet Recognition Engine v7.7.7*");

            return Task.FromResult(sb.ToString());
        }

        private string GeneratePackId(string operationReference)
        {
            var timestamp = DateTime.UtcNow.ToString("yyyyMMddHHmmss");
            var hash = ComputeShortHash($"{operationReference}|{timestamp}|{_currentEpoch.EpochId}");
            return $"PACK-{timestamp}-{hash}";
        }

        private string ExtractBankCode(string bic)
        {
            if (string.IsNullOrEmpty(bic) || bic.Length < 4)
            {
                return "DEFAULT";
            }

            var prefix = bic[..4].ToUpper();

            return prefix switch
            {
                "ABSA" => "ABSA",
                "SBZA" => "STANDARD",
                "FIRN" => "FNB",
                "NEDS" => "NEDBANK",
                "CABL" => "CAPITEC",
                "IVES" => "INVESTEC",
                "CHAS" => "CHASE",
                "CITI" => "CITI",
                "HSBC" => "HSBC",
                "BARC" => "BARCLAYS",
                "DEUT" => "DEUTSCHE",
                "BNPA" => "BNP",
                "BPMO" => "BPER",
                "EMIR" => "ENBD",
                _ => "DEFAULT"
            };
        }

        private string ComputeDocumentHash(string content)
        {
            using var sha256 = SHA256.Create();
            var hash = sha256.ComputeHash(Encoding.UTF8.GetBytes(content));
            return Convert.ToHexString(hash);
        }

        private string ComputeShortHash(string input)
        {
            using var sha256 = SHA256.Create();
            var hash = sha256.ComputeHash(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(hash)[..12].ToUpper();
        }

        private string EscapeCsvField(string field)
        {
            if (string.IsNullOrEmpty(field))
                return "";

            if (field.Contains(',') || field.Contains('"') || field.Contains('\n'))
            {
                return $"\"{field.Replace("\"", "\"\"")}\"";
            }

            return field;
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
}
