using System;
using System.Collections.Generic;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;

namespace Common.Fabric.Services.TreasuryTransfer
{
    /// <summary>
    /// Generic Manual Operations Connector.
    /// Outputs an Ops Note template when API-based execution is unavailable.
    /// Used as fallback for banks without direct API integration.
    /// </summary>
    public class GenericManualOpsConnector : IBankTreasuryConnector
    {
        private readonly ILogger<GenericManualOpsConnector> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly ISwiftMessageGenerationService _swiftService;
        private readonly IKoreIdService _koreIdService;

        public string BankIdentifier => "GENERIC_MANUAL";
        public string BankBic => "XXXXXXXX";
        public bool SupportsApiExecution => false;

        public GenericManualOpsConnector(
            ILogger<GenericManualOpsConnector> logger,
            IAuditTrail auditTrail,
            ISwiftMessageGenerationService swiftService,
            IKoreIdService koreIdService)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _swiftService = swiftService;
            _koreIdService = koreIdService;
        }

        public async Task<BankConnectorValidationResult> ValidateInstructionAsync(
            TreasuryTransferInstruction instruction,
            CancellationToken ct = default)
        {
            _logger.LogInformation(
                "GenericManualOpsConnector: Validating instruction {TransferId} for manual processing",
                instruction.TransferId);

            var result = new BankConnectorValidationResult
            {
                IsValid = true,
                ValidationReference = $"VAL-{DateTime.UtcNow:yyyyMMddHHmmss}-{Guid.NewGuid():N}".Substring(0, 32),
                ValidatedAt = DateTime.UtcNow,
                AccountExists = true,
                SufficientFunds = true
            };

            if (string.IsNullOrWhiteSpace(instruction.Beneficiary.AccountNumberOrIban))
            {
                result.IsValid = false;
                result.Errors.Add("Beneficiary account number or IBAN is required");
            }

            if (string.IsNullOrWhiteSpace(instruction.Beneficiary.Name))
            {
                result.IsValid = false;
                result.Errors.Add("Beneficiary name is required");
            }

            if (instruction.Amount <= 0)
            {
                result.IsValid = false;
                result.Errors.Add("Amount must be greater than zero");
            }

            if (instruction.DeterminedRail == RailPreference.SWIFT &&
                string.IsNullOrWhiteSpace(instruction.Beneficiary.BankBicSwift))
            {
                result.Warnings.Add("SWIFT BIC not provided - manual lookup required");
            }

            await _auditTrail.LogAsync("GenericManualOpsConnector.ValidationCompleted", new
            {
                instruction.TransferId,
                result.IsValid,
                result.ValidationReference,
                ErrorCount = result.Errors.Count,
                WarningCount = result.Warnings.Count
            });

            return result;
        }

        public async Task<BeneficiaryConfirmationResult> ConfirmBeneficiaryAsync(
            TreasuryTransferInstruction instruction,
            CancellationToken ct = default)
        {
            _logger.LogInformation(
                "GenericManualOpsConnector: Beneficiary confirmation for {TransferId} requires manual verification",
                instruction.TransferId);

            var result = new BeneficiaryConfirmationResult
            {
                Success = true,
                AccountConfirmed = false,
                NameMatched = false,
                ConfirmationReference = $"MANUAL-CONF-{DateTime.UtcNow:yyyyMMddHHmmss}",
                ConfirmedAt = DateTime.UtcNow,
                ErrorMessage = "Manual verification required - API confirmation not available for this bank"
            };

            await _auditTrail.LogAsync("GenericManualOpsConnector.BeneficiaryConfirmationPending", new
            {
                instruction.TransferId,
                instruction.Beneficiary.Name,
                instruction.Beneficiary.BankName,
                result.ConfirmationReference,
                RequiresManualVerification = true
            });

            return result;
        }

        public async Task<BankConnectorResult> ExecuteIntrabankAsync(
            TreasuryTransferInstruction instruction,
            CancellationToken ct = default)
        {
            _logger.LogInformation(
                "GenericManualOpsConnector: Intrabank transfer {TransferId} requires manual execution",
                instruction.TransferId);

            var opsNote = await GenerateOpsNoteAsync(instruction, ct);
            opsNote.Instructions = GenerateIntrabankInstructions(instruction);

            await _auditTrail.LogAsync("GenericManualOpsConnector.IntrabankManualRequired", new
            {
                instruction.TransferId,
                opsNote.NoteId,
                instruction.Amount,
                instruction.Currency
            });

            return new BankConnectorResult
            {
                Success = false,
                RequiresManualIntervention = true,
                OpsNote = opsNote,
                ErrorMessage = "Intrabank transfer requires manual execution - Ops Note generated",
                ExecutedAt = DateTime.UtcNow
            };
        }

        public async Task<BankConnectorResult> ExecuteDomesticAsync(
            TreasuryTransferInstruction instruction,
            CancellationToken ct = default)
        {
            _logger.LogInformation(
                "GenericManualOpsConnector: Domestic transfer {TransferId} requires manual execution",
                instruction.TransferId);

            var opsNote = await GenerateOpsNoteAsync(instruction, ct);
            opsNote.Instructions = GenerateDomesticInstructions(instruction);

            await _auditTrail.LogAsync("GenericManualOpsConnector.DomesticManualRequired", new
            {
                instruction.TransferId,
                opsNote.NoteId,
                instruction.Amount,
                instruction.Currency
            });

            return new BankConnectorResult
            {
                Success = false,
                RequiresManualIntervention = true,
                OpsNote = opsNote,
                ErrorMessage = "Domestic transfer requires manual execution - Ops Note generated",
                ExecutedAt = DateTime.UtcNow
            };
        }

        public async Task<BankConnectorResult> ExecuteSwiftMt103Async(
            TreasuryTransferInstruction instruction,
            CancellationToken ct = default)
        {
            var uetr = $"UETR-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            _logger.LogInformation(
                "GenericManualOpsConnector: SWIFT MT103 transfer {TransferId} requires manual execution",
                instruction.TransferId);

            var opsNote = await GenerateOpsNoteAsync(instruction, ct);
            opsNote.Instructions = GenerateSwiftInstructions(instruction);

            var koreId = instruction.KoreId ?? _koreIdService.GenerateTransactionKoreId();

            var mt103Request = new SwiftMT103Request
            {
                KoreId = koreId,
                TransactionReference = $"PAY-{DateTime.UtcNow:yyyyMMdd}-{instruction.TransferId.Substring(0, Math.Min(4, instruction.TransferId.Length)).ToUpper()}",
                UETR = uetr,
                SenderBIC = instruction.IssuingBankBic,
                ReceiverBIC = instruction.Beneficiary.BankBicSwift ?? "XXXXXXXX",
                Currency = instruction.Currency,
                Amount = instruction.Amount,
                OrderingAccount = instruction.IssuingBankTreasuryAccountRef,
                OrderingName = "KoreNet INF-01-SOV Vault Custody",
                OrderingAddress = "KoreNet Primary Settlement Node",
                OrderingBankBIC = instruction.IssuingBankBic,
                BeneficiaryBankBIC = instruction.Beneficiary.BankBicSwift ?? "XXXXXXXX",
                BeneficiaryAccount = instruction.Beneficiary.AccountNumberOrIban,
                BeneficiaryName = instruction.Beneficiary.Name,
                BeneficiaryAddress = instruction.Beneficiary.BeneficiaryAddress ?? "",
                BeneficiaryCountry = instruction.Beneficiary.BeneficiaryCountry ?? "",
                RemittanceInfo = $"{instruction.ReferenceLine}\n{koreId}"
            };

            var mt103Result = await _swiftService.GenerateMT103Async(mt103Request, ct);
            if (mt103Result.Success)
            {
                opsNote.MT103Template = mt103Result.MessageContent;
            }

            var pacs008Request = new SwiftPACS008Request
            {
                KoreId = koreId,
                TransactionReference = mt103Request.TransactionReference,
                UETR = uetr,
                SenderBIC = instruction.IssuingBankBic,
                ReceiverBIC = instruction.Beneficiary.BankBicSwift ?? "XXXXXXXX",
                Currency = instruction.Currency,
                Amount = instruction.Amount,
                DebtorName = "KoreNet INF-01-SOV Vault Custody",
                DebtorAccount = instruction.IssuingBankTreasuryAccountRef,
                DebtorCountry = instruction.IssuingBankCountry,
                DebtorBankBIC = instruction.IssuingBankBic,
                CreditorName = instruction.Beneficiary.Name,
                CreditorAccount = instruction.Beneficiary.AccountNumberOrIban,
                CreditorCountry = instruction.Beneficiary.BeneficiaryCountry ?? "",
                CreditorBankBIC = instruction.Beneficiary.BankBicSwift ?? "XXXXXXXX",
                RemittanceInfo = $"{instruction.ReferenceLine} | {koreId}"
            };

            var pacs008Result = await _swiftService.GeneratePACS008Async(pacs008Request, ct);
            if (pacs008Result.Success)
            {
                opsNote.PACS008Template = pacs008Result.MessageContent;
            }

            await _auditTrail.LogAsync("GenericManualOpsConnector.SwiftMT103ManualRequired", new
            {
                instruction.TransferId,
                opsNote.NoteId,
                instruction.Amount,
                instruction.Currency,
                UETR = uetr,
                KoreId = koreId,
                MT103Generated = mt103Result.Success,
                PACS008Generated = pacs008Result.Success
            });

            return new BankConnectorResult
            {
                Success = false,
                RequiresManualIntervention = true,
                UETR = uetr,
                OpsNote = opsNote,
                MT103Message = mt103Result.Success ? mt103Result.MessageContent : null,
                PACS008Message = pacs008Result.Success ? pacs008Result.MessageContent : null,
                ErrorMessage = "SWIFT MT103 transfer requires manual execution - Ops Note and message templates generated",
                ExecutedAt = DateTime.UtcNow
            };
        }

        public async Task<BankConnectorStatusResult> QueryStatusAsync(
            string bankReference,
            string? uetr = null,
            CancellationToken ct = default)
        {
            _logger.LogInformation(
                "GenericManualOpsConnector: Status query for {BankReference} requires manual check",
                bankReference);

            await _auditTrail.LogAsync("GenericManualOpsConnector.StatusQueryManualRequired", new
            {
                bankReference,
                uetr
            });

            return new BankConnectorStatusResult
            {
                Success = true,
                BankReference = bankReference,
                UETR = uetr,
                Status = "MANUAL_CHECK_REQUIRED",
                StatusDescription = "Status cannot be queried automatically - manual verification required",
                IsPending = true,
                IsCompleted = false,
                IsFailed = false
            };
        }

        public async Task<BankOpsNote> GenerateOpsNoteAsync(
            TreasuryTransferInstruction instruction,
            CancellationToken ct = default)
        {
            var noteId = $"NOTE-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            _logger.LogInformation(
                "GenericManualOpsConnector: Generating Ops Note for {TransferId}",
                instruction.TransferId);


            var opsNote = new BankOpsNote
            {
                NoteId = noteId,
                TransferId = instruction.TransferId,
                GeneratedAt = DateTime.UtcNow,
                IssuingBank = instruction.IssuingBankName,
                TreasuryAccountRef = instruction.IssuingBankTreasuryAccountRef,
                BeneficiaryName = instruction.Beneficiary.Name,
                BeneficiaryBank = instruction.Beneficiary.BankName,
                BeneficiaryAccount = instruction.Beneficiary.AccountNumberOrIban,
                BeneficiaryBic = instruction.Beneficiary.BankBicSwift,
                Amount = instruction.Amount,
                Currency = instruction.Currency,
                ValueDate = instruction.ValueDate,
                ReferenceLine = instruction.ReferenceLine,
                PurposeOfPayment = instruction.ComplianceTags.PurposeOfPayment,
                RecommendedRail = instruction.DeterminedRail,
                GeneratedBy = "KoreCollective.TreasuryTransfer.Orchestrator"
            };

            opsNote.RequiredApprovals = GenerateRequiredApprovals(instruction);
            opsNote.ComplianceChecks = GenerateComplianceChecks(instruction);

            await _auditTrail.LogAsync("GenericManualOpsConnector.OpsNoteGenerated", new
            {
                opsNote.NoteId,
                instruction.TransferId,
                instruction.Amount,
                instruction.Currency,
                opsNote.RecommendedRail
            });

            return opsNote;
        }

        private string GenerateIntrabankInstructions(TreasuryTransferInstruction instruction)
        {
            var sb = new StringBuilder();
            sb.AppendLine("=== INTRABANK TRANSFER INSTRUCTIONS ===");
            sb.AppendLine();
            sb.AppendLine("1. Log into the bank's treasury management system");
            sb.AppendLine($"2. Navigate to Internal Transfers / Book Transfers");
            sb.AppendLine($"3. Select source account: {instruction.IssuingBankTreasuryAccountRef}");
            sb.AppendLine($"4. Enter destination account: {instruction.Beneficiary.AccountNumberOrIban}");
            sb.AppendLine($"5. Enter amount: {instruction.Currency} {instruction.Amount:N2}");
            sb.AppendLine($"6. Enter reference: {instruction.ReferenceLine}");
            sb.AppendLine($"7. Set value date: {instruction.ValueDate:yyyy-MM-dd}");
            sb.AppendLine("8. Verify beneficiary name matches: " + instruction.Beneficiary.Name);
            sb.AppendLine("9. Submit for approval");
            sb.AppendLine("10. Obtain required dual-control approvals");
            sb.AppendLine("11. Record bank reference number in KoreNet");
            sb.AppendLine();
            sb.AppendLine("IMPORTANT: Ensure all compliance checks are completed before execution.");
            return sb.ToString();
        }

        private string GenerateDomesticInstructions(TreasuryTransferInstruction instruction)
        {
            var sb = new StringBuilder();
            sb.AppendLine("=== DOMESTIC TRANSFER INSTRUCTIONS ===");
            sb.AppendLine();
            sb.AppendLine("1. Log into the bank's treasury management system");
            sb.AppendLine("2. Navigate to Domestic Payments / RTGS / ACH");
            sb.AppendLine($"3. Select source account: {instruction.IssuingBankTreasuryAccountRef}");
            sb.AppendLine($"4. Enter beneficiary bank: {instruction.Beneficiary.BankName}");
            if (!string.IsNullOrEmpty(instruction.Beneficiary.BranchCodeOrSortCodeOrRouting))
            {
                sb.AppendLine($"5. Enter branch/sort code: {instruction.Beneficiary.BranchCodeOrSortCodeOrRouting}");
            }
            sb.AppendLine($"6. Enter beneficiary account: {instruction.Beneficiary.AccountNumberOrIban}");
            sb.AppendLine($"7. Enter beneficiary name: {instruction.Beneficiary.Name}");
            sb.AppendLine($"8. Enter amount: {instruction.Currency} {instruction.Amount:N2}");
            sb.AppendLine($"9. Enter reference: {instruction.ReferenceLine}");
            sb.AppendLine($"10. Set value date: {instruction.ValueDate:yyyy-MM-dd}");
            sb.AppendLine("11. Select payment priority: URGENT/RTGS for same-day settlement");
            sb.AppendLine("12. Submit for approval");
            sb.AppendLine("13. Obtain required dual-control approvals");
            sb.AppendLine("14. Record bank reference number in KoreNet");
            sb.AppendLine();
            sb.AppendLine("IMPORTANT: Ensure all compliance checks are completed before execution.");
            return sb.ToString();
        }

        private string GenerateSwiftInstructions(TreasuryTransferInstruction instruction)
        {
            var sb = new StringBuilder();
            sb.AppendLine("=== SWIFT MT103 TRANSFER INSTRUCTIONS ===");
            sb.AppendLine();
            sb.AppendLine("1. Log into the bank's SWIFT Alliance or treasury system");
            sb.AppendLine("2. Navigate to International Payments / SWIFT MT103");
            sb.AppendLine($"3. Select source account: {instruction.IssuingBankTreasuryAccountRef}");
            sb.AppendLine($"4. Enter beneficiary bank BIC: {instruction.Beneficiary.BankBicSwift ?? "[LOOKUP REQUIRED]"}");
            sb.AppendLine($"5. Enter beneficiary account/IBAN: {instruction.Beneficiary.AccountNumberOrIban}");
            sb.AppendLine($"6. Enter beneficiary name: {instruction.Beneficiary.Name}");
            if (!string.IsNullOrEmpty(instruction.Beneficiary.BeneficiaryAddress))
            {
                sb.AppendLine($"7. Enter beneficiary address: {instruction.Beneficiary.BeneficiaryAddress}");
            }
            sb.AppendLine($"8. Enter amount: {instruction.Currency} {instruction.Amount:N2}");
            sb.AppendLine($"9. Enter reference (Field 70): {instruction.ReferenceLine}");
            sb.AppendLine($"10. Include KoreID in Field 70: {instruction.KoreId ?? "[TO BE ASSIGNED]"}");
            sb.AppendLine($"11. Set value date: {instruction.ValueDate:yyyy-MM-dd}");
            sb.AppendLine("12. Set charges: OUR (all charges paid by sender)");
            sb.AppendLine("13. Verify UETR is generated in Block 3 Tag 108");
            sb.AppendLine("14. Submit for approval");
            sb.AppendLine("15. Obtain required dual-control approvals");
            sb.AppendLine("16. Record UETR and bank reference in KoreNet");
            sb.AppendLine();
            sb.AppendLine("MT103 TEMPLATE PROVIDED BELOW - VERIFY AND ADJUST AS NEEDED");
            sb.AppendLine();
            sb.AppendLine("IMPORTANT: Ensure all compliance checks are completed before execution.");
            sb.AppendLine("IMPORTANT: Include ACK request in Field 72 for acknowledgment tracking.");
            return sb.ToString();
        }

        private List<string> GenerateRequiredApprovals(TreasuryTransferInstruction instruction)
        {
            var approvals = new List<string>();

            if (instruction.ExecutionProfile == ExecutionProfile.OMEGA_ULTRA ||
                instruction.ExecutionProfile == ExecutionProfile.CELESTIAL_QUANTUM)
            {
                approvals.Add("Primary Authority (General Benjii)");
                approvals.Add("Secondary Authority (BW Maiden)");
                approvals.Add("Compliance Officer Approval");
                approvals.Add("Treasury Manager Approval");
            }
            else
            {
                approvals.Add("Treasury Operator Approval");
                approvals.Add("Treasury Manager Approval");
            }

            if (instruction.Amount >= 1000000)
            {
                approvals.Add("Senior Management Approval (Amount >= 1M)");
            }

            if (instruction.Amount >= 10000000)
            {
                approvals.Add("Executive Committee Approval (Amount >= 10M)");
            }

            return approvals;
        }

        private List<string> GenerateComplianceChecks(TreasuryTransferInstruction instruction)
        {
            var checks = new List<string>
            {
                "KYC verification completed",
                "AML screening passed",
                "Sanctions screening cleared",
                "Source of funds documented"
            };

            if (instruction.DeterminedRail == RailPreference.SWIFT)
            {
                checks.Add("FATF Travel Rule compliance verified");
                checks.Add("Cross-border regulatory requirements met");
            }

            if (!string.IsNullOrEmpty(instruction.ComplianceTags.InvoiceOrCaseId))
            {
                checks.Add($"Invoice/Case ID verified: {instruction.ComplianceTags.InvoiceOrCaseId}");
            }

            if (!string.IsNullOrEmpty(instruction.ComplianceTags.KycReference))
            {
                checks.Add($"KYC Reference verified: {instruction.ComplianceTags.KycReference}");
            }

            return checks;
        }
    }
}
