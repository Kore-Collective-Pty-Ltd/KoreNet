using System;
using System.Collections.Generic;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;

namespace Common.Fabric.GAPA
{
    /// <summary>
    /// Posting Instruction Generator Interface
    /// Generates structured PostingInstruction objects from certificates.
    /// Version: 777777.7.7
    /// </summary>
    public interface IPostingInstructionGenerator
    {
        Task<PostingInstructionEntity> GeneratePostingInstructionAsync(
            SystemClearanceCertificateEntity certificate,
            int slaMinutes = 30,
            CancellationToken ct = default);

        Task<PostingInstructionEntity> GeneratePostingInstructionFromRequestAsync(
            PostCertificateExecutionRequest request,
            SystemClearanceCertificateEntity certificate,
            CancellationToken ct = default);

        BankActionMatrixEntry GetBankActionMatrix(string bankBic, string country);

        PostingInstructionType DetermineInstructionType(
            SystemClearanceCertificateEntity certificate,
            BankActionMatrixEntry bankMatrix);

        BankExecutionPath DetermineExecutionPath(
            SystemClearanceCertificateEntity certificate,
            BankActionMatrixEntry bankMatrix);

        ExecutionFlag DetermineExecutionFlag(
            SystemClearanceCertificateEntity certificate,
            BankActionMatrixEntry bankMatrix);
    }

    /// <summary>
    /// Posting Instruction Generator Implementation
    /// Creates structured posting instructions from Global Final Release Certificates.
    /// </summary>
    public class PostingInstructionGenerator : IPostingInstructionGenerator
    {
        private readonly ILogger<PostingInstructionGenerator> _logger;
        private readonly IAuditTrail _auditTrail;

        private static readonly Dictionary<string, BankActionMatrixEntry> _bankActionMatrix = new()
        {
            // South African Banks
            ["ABSAZAJJ"] = new BankActionMatrixEntry
            {
                BankCode = "ABSA",
                BankName = "ABSA Bank",
                Country = "ZA",
                SwiftBic = "ABSAZAJJ",
                DefaultExecutionPath = BankExecutionPath.TREASURY_TRANSFER,
                DefaultExecutionFlag = ExecutionFlag.AUTO_EXECUTABLE,
                SupportsAutoPosting = true,
                RequiresDualControl = false,
                SupportedRails = new List<string> { "RTGS", "EFT", "SWIFT" }
            },
            ["SBZAZAJJ"] = new BankActionMatrixEntry
            {
                BankCode = "STANDARD",
                BankName = "Standard Bank",
                Country = "ZA",
                SwiftBic = "SBZAZAJJ",
                DefaultExecutionPath = BankExecutionPath.TREASURY_TRANSFER,
                DefaultExecutionFlag = ExecutionFlag.AUTO_EXECUTABLE,
                SupportsAutoPosting = true,
                RequiresDualControl = false,
                SupportedRails = new List<string> { "RTGS", "EFT", "SWIFT" }
            },
            ["FIRNZAJJ"] = new BankActionMatrixEntry
            {
                BankCode = "FNB",
                BankName = "First National Bank",
                Country = "ZA",
                SwiftBic = "FIRNZAJJ",
                DefaultExecutionPath = BankExecutionPath.TREASURY_TRANSFER,
                DefaultExecutionFlag = ExecutionFlag.AUTO_EXECUTABLE,
                SupportsAutoPosting = true,
                RequiresDualControl = false,
                SupportedRails = new List<string> { "RTGS", "EFT", "SWIFT" }
            },
            ["NEDSZAJJ"] = new BankActionMatrixEntry
            {
                BankCode = "NEDBANK",
                BankName = "Nedbank",
                Country = "ZA",
                SwiftBic = "NEDSZAJJ",
                DefaultExecutionPath = BankExecutionPath.TREASURY_TRANSFER,
                DefaultExecutionFlag = ExecutionFlag.AUTO_EXECUTABLE,
                SupportsAutoPosting = true,
                RequiresDualControl = false,
                SupportedRails = new List<string> { "RTGS", "EFT", "SWIFT" }
            },
            ["CABLZAJJ"] = new BankActionMatrixEntry
            {
                BankCode = "CAPITEC",
                BankName = "Capitec Bank",
                Country = "ZA",
                SwiftBic = "CABLZAJJ",
                DefaultExecutionPath = BankExecutionPath.INTERNAL_JOURNAL,
                DefaultExecutionFlag = ExecutionFlag.AUTO_EXECUTABLE,
                SupportsAutoPosting = true,
                RequiresDualControl = false,
                SupportedRails = new List<string> { "EFT" }
            },
            ["IVESZAJJ"] = new BankActionMatrixEntry
            {
                BankCode = "INVESTEC",
                BankName = "Investec Bank",
                Country = "ZA",
                SwiftBic = "IVESZAJJXXX",
                DefaultExecutionPath = BankExecutionPath.TREASURY_TRANSFER,
                DefaultExecutionFlag = ExecutionFlag.AUTO_EXECUTABLE,
                SupportsAutoPosting = true,
                RequiresDualControl = true,
                SupportedRails = new List<string> { "RTGS", "EFT", "SWIFT" }
            },
            // European Banks
            ["DEUTDEFF"] = new BankActionMatrixEntry
            {
                BankCode = "DEUTSCHE",
                BankName = "Deutsche Bank",
                Country = "DE",
                SwiftBic = "DEUTDEFF",
                DefaultExecutionPath = BankExecutionPath.NOSTRO_VOSTRO_RELEASE,
                DefaultExecutionFlag = ExecutionFlag.OPS_APPROVAL_REQUIRED,
                SupportsAutoPosting = false,
                RequiresDualControl = true,
                SupportedRails = new List<string> { "SEPA", "TARGET2", "SWIFT" }
            },
            ["BNPAFRPP"] = new BankActionMatrixEntry
            {
                BankCode = "BNP",
                BankName = "BNP Paribas",
                Country = "FR",
                SwiftBic = "BNPAFRPP",
                DefaultExecutionPath = BankExecutionPath.NOSTRO_VOSTRO_RELEASE,
                DefaultExecutionFlag = ExecutionFlag.OPS_APPROVAL_REQUIRED,
                SupportsAutoPosting = false,
                RequiresDualControl = true,
                SupportedRails = new List<string> { "SEPA", "TARGET2", "SWIFT" }
            },
            ["BPMOIT22"] = new BankActionMatrixEntry
            {
                BankCode = "BPER",
                BankName = "BPER Banca",
                Country = "IT",
                SwiftBic = "BPMOIT22",
                DefaultExecutionPath = BankExecutionPath.NOSTRO_VOSTRO_RELEASE,
                DefaultExecutionFlag = ExecutionFlag.OPS_APPROVAL_REQUIRED,
                SupportsAutoPosting = false,
                RequiresDualControl = true,
                SupportedRails = new List<string> { "SEPA", "TARGET2", "SWIFT" }
            },
            // UAE Banks
            ["EMIRAEADXXX"] = new BankActionMatrixEntry
            {
                BankCode = "ENBD",
                BankName = "Emirates NBD",
                Country = "AE",
                SwiftBic = "EMIRAEADXXX",
                DefaultExecutionPath = BankExecutionPath.TREASURY_TRANSFER,
                DefaultExecutionFlag = ExecutionFlag.OPS_APPROVAL_REQUIRED,
                SupportsAutoPosting = true,
                RequiresDualControl = true,
                SupportedRails = new List<string> { "UAEFTS", "SWIFT" }
            },
            // US Banks
            ["CHASUS33"] = new BankActionMatrixEntry
            {
                BankCode = "CHASE",
                BankName = "JPMorgan Chase",
                Country = "US",
                SwiftBic = "CHASUS33",
                DefaultExecutionPath = BankExecutionPath.NOSTRO_VOSTRO_RELEASE,
                DefaultExecutionFlag = ExecutionFlag.OPS_APPROVAL_REQUIRED,
                SupportsAutoPosting = false,
                RequiresDualControl = true,
                SupportedRails = new List<string> { "FEDWIRE", "ACH", "SWIFT" }
            },
            ["CITIUS33"] = new BankActionMatrixEntry
            {
                BankCode = "CITI",
                BankName = "Citibank",
                Country = "US",
                SwiftBic = "CITIUS33",
                DefaultExecutionPath = BankExecutionPath.NOSTRO_VOSTRO_RELEASE,
                DefaultExecutionFlag = ExecutionFlag.OPS_APPROVAL_REQUIRED,
                SupportsAutoPosting = false,
                RequiresDualControl = true,
                SupportedRails = new List<string> { "FEDWIRE", "ACH", "SWIFT" }
            },
            // UK Banks
            ["BARCGB22"] = new BankActionMatrixEntry
            {
                BankCode = "BARCLAYS",
                BankName = "Barclays Bank",
                Country = "GB",
                SwiftBic = "BARCGB22",
                DefaultExecutionPath = BankExecutionPath.TREASURY_TRANSFER,
                DefaultExecutionFlag = ExecutionFlag.OPS_APPROVAL_REQUIRED,
                SupportsAutoPosting = true,
                RequiresDualControl = true,
                SupportedRails = new List<string> { "CHAPS", "FPS", "BACS", "SWIFT" }
            },
            // Default fallback
            ["DEFAULT"] = new BankActionMatrixEntry
            {
                BankCode = "DEFAULT",
                BankName = "Unknown Bank",
                Country = "XX",
                SwiftBic = "XXXXXXXXX",
                DefaultExecutionPath = BankExecutionPath.MANUAL_CREDIT,
                DefaultExecutionFlag = ExecutionFlag.OPS_APPROVAL_REQUIRED,
                SupportsAutoPosting = false,
                RequiresDualControl = true,
                SupportedRails = new List<string> { "SWIFT" }
            }
        };

        public PostingInstructionGenerator(
            ILogger<PostingInstructionGenerator> logger,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _auditTrail = auditTrail;
        }

        public async Task<PostingInstructionEntity> GeneratePostingInstructionAsync(
            SystemClearanceCertificateEntity certificate,
            int slaMinutes = 30,
            CancellationToken ct = default)
        {
            _logger.LogInformation(
                "PCEL: Generating posting instruction for certificate {CertificateId}",
                SanitizeForLog(certificate.CertificateId));

            var bankMatrix = GetBankActionMatrix(certificate.Correspondent ?? "", certificate.Region ?? "");
            var instructionType = DetermineInstructionType(certificate, bankMatrix);
            var executionPath = DetermineExecutionPath(certificate, bankMatrix);
            var executionFlag = DetermineExecutionFlag(certificate, bankMatrix);

            var instruction = new PostingInstructionEntity
            {
                Id = Guid.Empty,
                InstructionId = GenerateInstructionId(certificate),
                CertificateId = certificate.CertificateId,
                GlobalConfirmationHash = certificate.FinalConfirmationHash ?? "",
                GlobalOperationId = certificate.GlobalOperationId,
                Uetr = certificate.Uetr,
                KoreId = certificate.KoreId,
                BeneficiaryBank = ExtractBeneficiaryBank(certificate),
                BeneficiaryBankBic = certificate.Correspondent,
                BeneficiaryAccount = ExtractBeneficiaryAccount(certificate),
                BeneficiaryName = ExtractBeneficiaryName(certificate),
                Amount = ExtractAmount(certificate),
                Currency = certificate.Currency ?? "USD",
                ValueDate = DateTime.UtcNow.Date, // T+0 default
                InstructionType = instructionType.ToString(),
                ExecutionPath = executionPath.ToString(),
                ExecutionFlag = executionFlag.ToString(),
                IssuingBank = "Kore Collective Pty Ltd",
                IssuingBankBic = "KOREZA2X",
                IdempotencyKey = ComputeIdempotencyKey(certificate),
                ReferenceLine = $"GAPA/{certificate.GlobalOperationId}/{certificate.Uetr}",
                CreatedAt = DateTime.UtcNow,
                Metadata = JsonSerializer.Serialize(new
                {
                    certificate.LedgerId,
                    certificate.AccountId,
                    certificate.VaultId,
                    certificate.GovernanceStatus,
                    certificate.AttributionStatus,
                    certificate.PostingStatus,
                    certificate.AcknowledgementStatus,
                    SlaMinutes = slaMinutes
                })
            };

            // Determine suspense/nostro/vostro accounts based on execution path
            if (executionPath == BankExecutionPath.NOSTRO_VOSTRO_RELEASE)
            {
                instruction.NostroAccount = DetermineNostroAccount(certificate, bankMatrix);
                instruction.VostroAccount = DetermineVostroAccount(certificate, bankMatrix);
            }

            if (instructionType == PostingInstructionType.RELEASE_SUSPENSE)
            {
                instruction.SuspenseAccount = DetermineSuspenseAccount(certificate);
            }

            await _auditTrail.LogAsync("PCEL.InstructionGenerated", new
            {
                instruction.InstructionId,
                instruction.CertificateId,
                instruction.GlobalOperationId,
                instruction.InstructionType,
                instruction.ExecutionPath,
                instruction.ExecutionFlag,
                instruction.Amount,
                instruction.Currency,
                instruction.BeneficiaryBank,
                instruction.BeneficiaryAccount
            });

            _logger.LogInformation(
                "PCEL: Generated posting instruction {InstructionId} for certificate {CertificateId}, Type: {Type}, Path: {Path}",
                SanitizeForLog(instruction.InstructionId),
                SanitizeForLog(certificate.CertificateId),
                instructionType,
                executionPath);

            return instruction;
        }

        public async Task<PostingInstructionEntity> GeneratePostingInstructionFromRequestAsync(
            PostCertificateExecutionRequest request,
            SystemClearanceCertificateEntity certificate,
            CancellationToken ct = default)
        {
            var instruction = await GeneratePostingInstructionAsync(certificate, request.SlaMinutes, ct);

            if (request.Metadata.Count > 0)
            {
                var existingMetadata = JsonSerializer.Deserialize<Dictionary<string, object>>(
                    instruction.Metadata ?? "{}") ?? new Dictionary<string, object>();

                foreach (var kvp in request.Metadata)
                {
                    existingMetadata[kvp.Key] = kvp.Value;
                }

                instruction.Metadata = JsonSerializer.Serialize(existingMetadata);
            }

            return instruction;
        }

        public BankActionMatrixEntry GetBankActionMatrix(string bankBic, string country)
        {
            if (!string.IsNullOrEmpty(bankBic) && _bankActionMatrix.TryGetValue(bankBic, out var entry))
            {
                return entry;
            }

            // Try to find by country
            foreach (var kvp in _bankActionMatrix)
            {
                if (kvp.Value.Country == country)
                {
                    return kvp.Value;
                }
            }

            return _bankActionMatrix["DEFAULT"];
        }

        public PostingInstructionType DetermineInstructionType(
            SystemClearanceCertificateEntity certificate,
            BankActionMatrixEntry bankMatrix)
        {
            // If there's a suspense hold, release it first
            if (certificate.PostingStatus == "DEFERRED" || certificate.PostingStatus == "PENDING")
            {
                return PostingInstructionType.RELEASE_SUSPENSE;
            }

            // If funds are already posted but need mirror entry closure
            if (certificate.PostingStatus == "POSTED_REALTIME" && !string.IsNullOrEmpty(certificate.LedgerId))
            {
                return PostingInstructionType.CLOSE_MIRROR_ENTRY;
            }

            // If manual credit is required (non-auto banks)
            if (!bankMatrix.SupportsAutoPosting)
            {
                return PostingInstructionType.MANUAL_CREDIT_IF_REQUIRED;
            }

            // Default: post to customer account
            return PostingInstructionType.POST_TO_CUSTOMER_ACCOUNT;
        }

        public BankExecutionPath DetermineExecutionPath(
            SystemClearanceCertificateEntity certificate,
            BankActionMatrixEntry bankMatrix)
        {
            // Use bank's default execution path
            return bankMatrix.DefaultExecutionPath;
        }

        public ExecutionFlag DetermineExecutionFlag(
            SystemClearanceCertificateEntity certificate,
            BankActionMatrixEntry bankMatrix)
        {
            // High-value transactions require ops approval
            var amount = ExtractAmount(certificate);
            if (amount > 1000000) // Over 1M
            {
                return ExecutionFlag.OPS_APPROVAL_REQUIRED;
            }

            // If bank requires dual control
            if (bankMatrix.RequiresDualControl)
            {
                return ExecutionFlag.OPS_APPROVAL_REQUIRED;
            }

            // If compliance hold was recently cleared (not "NONE" means there was a hold)
            if (!string.IsNullOrEmpty(certificate.ComplianceHold) && 
                certificate.ComplianceHold != "NONE")
            {
                return ExecutionFlag.OPS_APPROVAL_REQUIRED;
            }

            return bankMatrix.DefaultExecutionFlag;
        }

        #region Private Helper Methods

        private string GenerateInstructionId(SystemClearanceCertificateEntity certificate)
        {
            var timestamp = DateTime.UtcNow.ToString("yyyyMMddHHmmss");
            var hash = ComputeShortHash($"{certificate.CertificateId}|{timestamp}");
            return $"PI-{timestamp}-{hash}";
        }

        private string ComputeIdempotencyKey(SystemClearanceCertificateEntity certificate)
        {
            var data = $"{certificate.CertificateId}|{certificate.GlobalOperationId}|{certificate.Uetr}";
            return ComputeShortHash(data);
        }

        private string ComputeShortHash(string input)
        {
            using var sha256 = SHA256.Create();
            var hash = sha256.ComputeHash(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(hash)[..12].ToUpper();
        }

        private string ExtractBeneficiaryBank(SystemClearanceCertificateEntity certificate)
        {
            // Extract from correspondent or metadata
            if (!string.IsNullOrEmpty(certificate.Correspondent))
            {
                var bankMatrix = GetBankActionMatrix(certificate.Correspondent, certificate.Region ?? "");
                return bankMatrix.BankName;
            }

            return "Unknown Bank";
        }

        private string ExtractBeneficiaryAccount(SystemClearanceCertificateEntity certificate)
        {
            // Extract from account ID or metadata
            return certificate.AccountId ?? "UNKNOWN";
        }

        private string ExtractBeneficiaryName(SystemClearanceCertificateEntity certificate)
        {
            // Extract from KoreId or metadata
            return certificate.KoreId ?? "Unknown Beneficiary";
        }

        private decimal ExtractAmount(SystemClearanceCertificateEntity certificate)
        {
            // Extract from utilisation cap or metadata
            // UtilisationCap is a string like "NONE" or a numeric value
            if (string.IsNullOrEmpty(certificate.UtilisationCap) || 
                certificate.UtilisationCap == "NONE")
            {
                return 0m;
            }

            if (decimal.TryParse(certificate.UtilisationCap, 
                System.Globalization.NumberStyles.Any, 
                System.Globalization.CultureInfo.InvariantCulture, 
                out var amount))
            {
                return amount;
            }

            return 0m;
        }

        private string DetermineNostroAccount(
            SystemClearanceCertificateEntity certificate,
            BankActionMatrixEntry bankMatrix)
        {
            // Determine nostro account based on currency and correspondent
            var currency = certificate.Currency ?? "USD";

            return currency switch
            {
                "ZAR" => "50023258486", // Investec Nostro
                "USD" => "NOSTRO-USD-001",
                "EUR" => "NOSTRO-EUR-001",
                "GBP" => "NOSTRO-GBP-001",
                _ => $"NOSTRO-{currency}-001"
            };
        }

        private string DetermineVostroAccount(
            SystemClearanceCertificateEntity certificate,
            BankActionMatrixEntry bankMatrix)
        {
            return $"VOSTRO-{bankMatrix.BankCode}-001";
        }

        private string DetermineSuspenseAccount(SystemClearanceCertificateEntity certificate)
        {
            var currency = certificate.Currency ?? "USD";
            return $"SUSPENSE-{currency}-GAPA";
        }

        private string SanitizeForLog(string? input)
        {
            if (string.IsNullOrEmpty(input))
                return string.Empty; // Production: empty string return

            return input
                .Replace("\r", "")
                .Replace("\n", "")
                .Replace("\t", " ")
                .Replace("\"", "'");
        }

        #endregion
    }
}
