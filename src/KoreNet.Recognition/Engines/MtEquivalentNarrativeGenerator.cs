using System;
using System.Collections.Generic;
using System.Globalization;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using KoreNet.Recognition.Models;

namespace KoreNet.Recognition.Engines
{
    /// <summary>
    /// MT-Equivalent Narrative Generator Interface.
    /// Generates MT103-style and MT910-style interpretive narratives.
    /// Version: 7.7.7
    /// </summary>
    public interface IMtEquivalentNarrativeGenerator
    {
        Task<MtNarrativeResult> GenerateMt103StyleNarrativeAsync(
            MtNarrativeRequest request,
            CancellationToken ct = default);

        Task<MtNarrativeResult> GenerateMt910StyleNarrativeAsync(
            MtNarrativeRequest request,
            CancellationToken ct = default);

        Task<MtNarrativeResult> GenerateMt199StyleNarrativeAsync(
            MtNarrativeRequest request,
            CancellationToken ct = default);

        Task<MtNarrativeResult> GenerateMt202StyleNarrativeAsync(
            MtNarrativeRequest request,
            CancellationToken ct = default);

        Task<string> FormatNarrativeForDisplayAsync(
            MtEquivalentNarrative narrative,
            CancellationToken ct = default);

        string GetRiskClassification(string beneficiaryCountry);

        EpochIdentifier GetCurrentEpoch();
    }

    /// <summary>
    /// MT-Equivalent Narrative Generator Implementation.
    /// Creates interpretive narratives in MT103 and MT910 style formats.
    /// </summary>
    public class MtEquivalentNarrativeGenerator : IMtEquivalentNarrativeGenerator
    {
        private readonly ILogger<MtEquivalentNarrativeGenerator> _logger;
        private readonly EpochIdentifier _currentEpoch;

        public MtEquivalentNarrativeGenerator(ILogger<MtEquivalentNarrativeGenerator> logger)
        {
            _logger = logger;
            _currentEpoch = EpochIdentifier.Generate();

            _logger.LogInformation(
                "MtEquivalentNarrativeGenerator initialized with EpochId: {EpochId}, GenesisHash: {GenesisHash}",
                _currentEpoch.EpochId,
                _currentEpoch.GenesisHash[..16]);
        }

        public EpochIdentifier GetCurrentEpoch() => _currentEpoch;

        public async Task<MtNarrativeResult> GenerateMt103StyleNarrativeAsync(
            MtNarrativeRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "Generating MT103-style narrative for reference: {Reference}",
                    SanitizeForLog(request.TransactionReference));

                var narrativeId = GenerateNarrativeId("MT103", request.TransactionReference);
                var valueDate = request.ValueDate ?? DateTime.UtcNow.ToString("yyMMdd");
                var riskClassification = GetRiskClassification(request.BeneficiaryCountry);

                var narrative = new MtEquivalentNarrative
                {
                    NarrativeId = narrativeId,
                    EpochId = _currentEpoch.EpochId,
                    GenesisHash = _currentEpoch.GenesisHash,
                    MessageType = MtMessageType.MT103_STYLE,
                    TransactionReference = request.TransactionReference,
                    RelatedReference = request.RelatedReference ?? "NONREF",
                    SenderIdentifier = request.SenderIdentifier,
                    ReceiverIdentifier = request.ReceiverIdentifier,
                    ValueDate = valueDate,
                    CurrencyCode = request.CurrencyCode,
                    Amount = request.Amount,
                    OrderingParty = request.OrderingParty,
                    OrderingPartyAccount = request.OrderingPartyAccount,
                    BeneficiaryParty = request.BeneficiaryParty,
                    BeneficiaryAccount = request.BeneficiaryAccount,
                    IntermediaryIdentifier = request.IntermediaryIdentifier ?? "",
                    AccountWithInstitution = request.AccountWithInstitution ?? "",
                    ChargeIndicator = request.ChargeIndicator ?? "SHA",
                    SenderToReceiverInfo = request.SenderToReceiverInfo ?? "/ACK/REQUEST ACKNOWLEDGMENT",
                    RegulatoryReporting = request.RegulatoryReporting ?? "",
                    GeneratedAt = DateTime.UtcNow
                };

                narrative.Fields = BuildMt103Fields(request, valueDate, riskClassification);
                narrative.NarrativeLines = BuildMt103NarrativeLines(request, riskClassification);
                narrative.MessageContent = BuildMt103MessageContent(narrative, request, riskClassification);

                narrative.Metadata["RiskClassification"] = riskClassification;
                narrative.Metadata["EpochId"] = _currentEpoch.EpochId;
                narrative.Metadata["GenesisHash"] = _currentEpoch.GenesisHash;

                _logger.LogInformation(
                    "Generated MT103-style narrative {NarrativeId} with risk classification: {Risk}",
                    SanitizeForLog(narrativeId),
                    riskClassification);

                return new MtNarrativeResult
                {
                    Success = true,
                    NarrativeId = narrativeId,
                    EpochId = _currentEpoch.EpochId,
                    GenesisHash = _currentEpoch.GenesisHash,
                    Narrative = narrative,
                    RiskClassification = riskClassification
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate MT103-style narrative for {Reference}",
                    SanitizeForLog(request.TransactionReference));

                return new MtNarrativeResult
                {
                    Success = false,
                    ErrorCode = "MT103_GENERATION_FAILED",
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<MtNarrativeResult> GenerateMt910StyleNarrativeAsync(
            MtNarrativeRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "Generating MT910-style narrative for reference: {Reference}",
                    SanitizeForLog(request.TransactionReference));

                var narrativeId = GenerateNarrativeId("MT910", request.TransactionReference);
                var valueDate = request.ValueDate ?? DateTime.UtcNow.ToString("yyMMdd");

                var narrative = new MtEquivalentNarrative
                {
                    NarrativeId = narrativeId,
                    EpochId = _currentEpoch.EpochId,
                    GenesisHash = _currentEpoch.GenesisHash,
                    MessageType = MtMessageType.MT910_STYLE,
                    TransactionReference = request.TransactionReference,
                    RelatedReference = request.RelatedReference ?? "NONREF",
                    SenderIdentifier = request.SenderIdentifier,
                    ReceiverIdentifier = request.ReceiverIdentifier,
                    ValueDate = valueDate,
                    CurrencyCode = request.CurrencyCode,
                    Amount = request.Amount,
                    OrderingParty = request.OrderingParty,
                    OrderingPartyAccount = request.OrderingPartyAccount,
                    BeneficiaryParty = request.BeneficiaryParty,
                    BeneficiaryAccount = request.BeneficiaryAccount,
                    AccountWithInstitution = request.AccountWithInstitution ?? "",
                    SenderToReceiverInfo = request.SenderToReceiverInfo ?? "",
                    GeneratedAt = DateTime.UtcNow
                };

                narrative.Fields = BuildMt910Fields(request, valueDate);
                narrative.NarrativeLines = BuildMt910NarrativeLines(request);
                narrative.MessageContent = BuildMt910MessageContent(narrative, request);

                narrative.Metadata["EpochId"] = _currentEpoch.EpochId;
                narrative.Metadata["GenesisHash"] = _currentEpoch.GenesisHash;
                narrative.Metadata["CreditAdviceType"] = "CONFIRMATION_OF_CREDIT";

                _logger.LogInformation(
                    "Generated MT910-style narrative {NarrativeId}",
                    SanitizeForLog(narrativeId));

                return new MtNarrativeResult
                {
                    Success = true,
                    NarrativeId = narrativeId,
                    EpochId = _currentEpoch.EpochId,
                    GenesisHash = _currentEpoch.GenesisHash,
                    Narrative = narrative
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate MT910-style narrative for {Reference}",
                    SanitizeForLog(request.TransactionReference));

                return new MtNarrativeResult
                {
                    Success = false,
                    ErrorCode = "MT910_GENERATION_FAILED",
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<MtNarrativeResult> GenerateMt199StyleNarrativeAsync(
            MtNarrativeRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "Generating MT199-style narrative for reference: {Reference}",
                    SanitizeForLog(request.TransactionReference));

                var narrativeId = GenerateNarrativeId("MT199", request.TransactionReference);

                var narrative = new MtEquivalentNarrative
                {
                    NarrativeId = narrativeId,
                    EpochId = _currentEpoch.EpochId,
                    GenesisHash = _currentEpoch.GenesisHash,
                    MessageType = MtMessageType.MT199_STYLE,
                    TransactionReference = request.TransactionReference,
                    RelatedReference = request.RelatedReference ?? "NONREF",
                    SenderIdentifier = request.SenderIdentifier,
                    ReceiverIdentifier = request.ReceiverIdentifier,
                    SenderToReceiverInfo = request.SenderToReceiverInfo ?? "",
                    GeneratedAt = DateTime.UtcNow
                };

                narrative.Fields = BuildMt199Fields(request);
                narrative.NarrativeLines = BuildMt199NarrativeLines(request);
                narrative.MessageContent = BuildMt199MessageContent(narrative, request);

                narrative.Metadata["EpochId"] = _currentEpoch.EpochId;
                narrative.Metadata["GenesisHash"] = _currentEpoch.GenesisHash;
                narrative.Metadata["FreeFormatType"] = "INQUIRY_RESPONSE";

                _logger.LogInformation(
                    "Generated MT199-style narrative {NarrativeId}",
                    SanitizeForLog(narrativeId));

                return new MtNarrativeResult
                {
                    Success = true,
                    NarrativeId = narrativeId,
                    EpochId = _currentEpoch.EpochId,
                    GenesisHash = _currentEpoch.GenesisHash,
                    Narrative = narrative
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate MT199-style narrative for {Reference}",
                    SanitizeForLog(request.TransactionReference));

                return new MtNarrativeResult
                {
                    Success = false,
                    ErrorCode = "MT199_GENERATION_FAILED",
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<MtNarrativeResult> GenerateMt202StyleNarrativeAsync(
            MtNarrativeRequest request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "Generating MT202-style narrative for reference: {Reference}",
                    SanitizeForLog(request.TransactionReference));

                var narrativeId = GenerateNarrativeId("MT202", request.TransactionReference);
                var valueDate = request.ValueDate ?? DateTime.UtcNow.ToString("yyMMdd");

                var narrative = new MtEquivalentNarrative
                {
                    NarrativeId = narrativeId,
                    EpochId = _currentEpoch.EpochId,
                    GenesisHash = _currentEpoch.GenesisHash,
                    MessageType = MtMessageType.MT202_STYLE,
                    TransactionReference = request.TransactionReference,
                    RelatedReference = request.RelatedReference ?? "NONREF",
                    SenderIdentifier = request.SenderIdentifier,
                    ReceiverIdentifier = request.ReceiverIdentifier,
                    ValueDate = valueDate,
                    CurrencyCode = request.CurrencyCode,
                    Amount = request.Amount,
                    OrderingParty = request.OrderingParty,
                    BeneficiaryParty = request.BeneficiaryParty,
                    IntermediaryIdentifier = request.IntermediaryIdentifier ?? "",
                    AccountWithInstitution = request.AccountWithInstitution ?? "",
                    SenderToReceiverInfo = request.SenderToReceiverInfo ?? "",
                    GeneratedAt = DateTime.UtcNow
                };

                narrative.Fields = BuildMt202Fields(request, valueDate);
                narrative.NarrativeLines = BuildMt202NarrativeLines(request);
                narrative.MessageContent = BuildMt202MessageContent(narrative, request);

                narrative.Metadata["EpochId"] = _currentEpoch.EpochId;
                narrative.Metadata["GenesisHash"] = _currentEpoch.GenesisHash;
                narrative.Metadata["TransferType"] = "FINANCIAL_INSTITUTION_TRANSFER";

                _logger.LogInformation(
                    "Generated MT202-style narrative {NarrativeId}",
                    SanitizeForLog(narrativeId));

                return new MtNarrativeResult
                {
                    Success = true,
                    NarrativeId = narrativeId,
                    EpochId = _currentEpoch.EpochId,
                    GenesisHash = _currentEpoch.GenesisHash,
                    Narrative = narrative
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate MT202-style narrative for {Reference}",
                    SanitizeForLog(request.TransactionReference));

                return new MtNarrativeResult
                {
                    Success = false,
                    ErrorCode = "MT202_GENERATION_FAILED",
                    ErrorMessage = ex.Message
                };
            }
        }

        public Task<string> FormatNarrativeForDisplayAsync(
            MtEquivalentNarrative narrative,
            CancellationToken ct = default)
        {
            var sb = new StringBuilder();

            sb.AppendLine("================================================================================");
            sb.AppendLine($"                    {narrative.MessageType} NARRATIVE");
            sb.AppendLine("================================================================================");
            sb.AppendLine();
            sb.AppendLine($"Narrative ID:       {narrative.NarrativeId}");
            sb.AppendLine($"Epoch ID:           {narrative.EpochId}");
            sb.AppendLine($"Genesis Hash:       {narrative.GenesisHash[..32]}...");
            sb.AppendLine($"Generated At:       {narrative.GeneratedAt:O}");
            sb.AppendLine();
            sb.AppendLine("--------------------------------------------------------------------------------");
            sb.AppendLine("MESSAGE CONTENT");
            sb.AppendLine("--------------------------------------------------------------------------------");
            sb.AppendLine(narrative.MessageContent);
            sb.AppendLine();
            sb.AppendLine("--------------------------------------------------------------------------------");
            sb.AppendLine("NARRATIVE LINES");
            sb.AppendLine("--------------------------------------------------------------------------------");
            foreach (var line in narrative.NarrativeLines)
            {
                sb.AppendLine(line);
            }
            sb.AppendLine();
            sb.AppendLine("--------------------------------------------------------------------------------");
            sb.AppendLine("FIELDS");
            sb.AppendLine("--------------------------------------------------------------------------------");
            foreach (var field in narrative.Fields)
            {
                sb.AppendLine($"{field.Key}: {field.Value}");
            }
            sb.AppendLine();
            sb.AppendLine("================================================================================");

            return Task.FromResult(sb.ToString());
        }

        public string GetRiskClassification(string beneficiaryCountry)
        {
            if (string.IsNullOrEmpty(beneficiaryCountry))
            {
                return "INTERNATIONAL";
            }

            var countryUpper = beneficiaryCountry.ToUpper();

            if (countryUpper == "ZA" || countryUpper == "ZAF" || countryUpper == "SOUTH AFRICA")
            {
                return "DOMESTIC";
            }

            return "INTERNATIONAL";
        }

        private string GenerateNarrativeId(string messageType, string reference)
        {
            var timestamp = DateTime.UtcNow.ToString("yyyyMMddHHmmss");
            var hash = ComputeShortHash($"{messageType}|{reference}|{timestamp}|{_currentEpoch.EpochId}");
            return $"NAR-{messageType}-{timestamp}-{hash}";
        }

        private Dictionary<string, string> BuildMt103Fields(MtNarrativeRequest request, string valueDate, string riskClassification)
        {
            var fields = new Dictionary<string, string>
            {
                ["20"] = request.TransactionReference,
                ["21"] = request.RelatedReference ?? "NONREF",
                ["23B"] = "CRED",
                ["32A"] = $"{valueDate}{request.CurrencyCode}{FormatAmount(request.Amount)}",
                ["50K"] = $"{request.OrderingParty}\n{request.OrderingPartyAccount}",
                ["52A"] = request.SenderIdentifier,
                ["53A"] = request.IntermediaryIdentifier ?? "",
                ["57A"] = request.AccountWithInstitution ?? request.ReceiverIdentifier,
                ["59"] = $"/{request.BeneficiaryAccount}\n{request.BeneficiaryParty}",
                ["70"] = $"{request.RemittanceInfo ?? "PAYMENT"}\nEpochId: {_currentEpoch.EpochId}\n{riskClassification}",
                ["71A"] = request.ChargeIndicator ?? "SHA",
                ["72"] = request.SenderToReceiverInfo ?? "/ACK/REQUEST ACKNOWLEDGMENT"
            };

            return fields;
        }

        private Dictionary<string, string> BuildMt910Fields(MtNarrativeRequest request, string valueDate)
        {
            var fields = new Dictionary<string, string>
            {
                ["20"] = request.TransactionReference,
                ["21"] = request.RelatedReference ?? "NONREF",
                ["25"] = request.BeneficiaryAccount,
                ["32A"] = $"{valueDate}{request.CurrencyCode}{FormatAmount(request.Amount)}",
                ["50"] = $"{request.OrderingParty}\n{request.OrderingPartyAccount}",
                ["52A"] = request.SenderIdentifier,
                ["72"] = request.SenderToReceiverInfo ?? ""
            };

            return fields;
        }

        private Dictionary<string, string> BuildMt199Fields(MtNarrativeRequest request)
        {
            var fields = new Dictionary<string, string>
            {
                ["20"] = request.TransactionReference,
                ["21"] = request.RelatedReference ?? "NONREF",
                ["79"] = request.SenderToReceiverInfo ?? "FREE FORMAT MESSAGE"
            };

            return fields;
        }

        private Dictionary<string, string> BuildMt202Fields(MtNarrativeRequest request, string valueDate)
        {
            var fields = new Dictionary<string, string>
            {
                ["20"] = request.TransactionReference,
                ["21"] = request.RelatedReference ?? "NONREF",
                ["32A"] = $"{valueDate}{request.CurrencyCode}{FormatAmount(request.Amount)}",
                ["52A"] = request.SenderIdentifier,
                ["53A"] = request.IntermediaryIdentifier ?? "",
                ["57A"] = request.AccountWithInstitution ?? "",
                ["58A"] = request.ReceiverIdentifier,
                ["72"] = request.SenderToReceiverInfo ?? ""
            };

            return fields;
        }

        private List<string> BuildMt103NarrativeLines(MtNarrativeRequest request, string riskClassification)
        {
            return new List<string>
            {
                $"Transaction Reference: {request.TransactionReference}",
                $"Value Date: {request.ValueDate ?? DateTime.UtcNow.ToString("yyMMdd")}",
                $"Currency/Amount: {request.CurrencyCode} {request.Amount:N2}",
                $"Ordering Party: {request.OrderingParty}",
                $"Ordering Account: {request.OrderingPartyAccount}",
                $"Beneficiary: {request.BeneficiaryParty}",
                $"Beneficiary Account: {request.BeneficiaryAccount}",
                $"Risk Classification: {riskClassification}",
                $"Epoch ID: {_currentEpoch.EpochId}",
                $"Genesis Hash: {_currentEpoch.GenesisHash[..32]}..."
            };
        }

        private List<string> BuildMt910NarrativeLines(MtNarrativeRequest request)
        {
            return new List<string>
            {
                $"Credit Advice Reference: {request.TransactionReference}",
                $"Related Reference: {request.RelatedReference ?? "NONREF"}",
                $"Account: {request.BeneficiaryAccount}",
                $"Value Date: {request.ValueDate ?? DateTime.UtcNow.ToString("yyMMdd")}",
                $"Currency/Amount: {request.CurrencyCode} {request.Amount:N2}",
                $"Ordering Customer: {request.OrderingParty}",
                $"Ordering Institution: {request.SenderIdentifier}",
                $"Epoch ID: {_currentEpoch.EpochId}",
                $"Genesis Hash: {_currentEpoch.GenesisHash[..32]}..."
            };
        }

        private List<string> BuildMt199NarrativeLines(MtNarrativeRequest request)
        {
            return new List<string>
            {
                $"Free Format Reference: {request.TransactionReference}",
                $"Related Reference: {request.RelatedReference ?? "NONREF"}",
                $"Sender: {request.SenderIdentifier}",
                $"Receiver: {request.ReceiverIdentifier}",
                $"Message: {request.SenderToReceiverInfo ?? "FREE FORMAT MESSAGE"}",
                $"Epoch ID: {_currentEpoch.EpochId}",
                $"Genesis Hash: {_currentEpoch.GenesisHash[..32]}..."
            };
        }

        private List<string> BuildMt202NarrativeLines(MtNarrativeRequest request)
        {
            return new List<string>
            {
                $"Institution Transfer Reference: {request.TransactionReference}",
                $"Related Reference: {request.RelatedReference ?? "NONREF"}",
                $"Value Date: {request.ValueDate ?? DateTime.UtcNow.ToString("yyMMdd")}",
                $"Currency/Amount: {request.CurrencyCode} {request.Amount:N2}",
                $"Ordering Institution: {request.SenderIdentifier}",
                $"Beneficiary Institution: {request.ReceiverIdentifier}",
                $"Epoch ID: {_currentEpoch.EpochId}",
                $"Genesis Hash: {_currentEpoch.GenesisHash[..32]}..."
            };
        }

        private string BuildMt103MessageContent(MtEquivalentNarrative narrative, MtNarrativeRequest request, string riskClassification)
        {
            var sb = new StringBuilder();

            sb.AppendLine("{1:F01KORENETVXXXX0000000000}");
            sb.AppendLine($"{{2:O1030000{DateTime.UtcNow:yyMMdd}{request.ReceiverIdentifier}XXXX00000000000000{DateTime.UtcNow:yyMMddHHmm}N}}");
            sb.AppendLine("{3:{108:" + new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")[..32].ToUpper() + "}}");
            sb.AppendLine("{4:");
            sb.AppendLine($":20:{request.TransactionReference}");
            sb.AppendLine($":21:{request.RelatedReference ?? "NONREF"}");
            sb.AppendLine(":23B:CRED");
            sb.AppendLine($":32A:{request.ValueDate ?? DateTime.UtcNow.ToString("yyMMdd")}{request.CurrencyCode}{FormatAmount(request.Amount)}");
            sb.AppendLine($":50K:/{request.OrderingPartyAccount}");
            sb.AppendLine(request.OrderingParty);
            sb.AppendLine($":52A:{request.SenderIdentifier}");

            if (!string.IsNullOrEmpty(request.IntermediaryIdentifier))
            {
                sb.AppendLine($":53A:{request.IntermediaryIdentifier}");
            }

            sb.AppendLine($":57A:{request.AccountWithInstitution ?? request.ReceiverIdentifier}");
            sb.AppendLine($":59:/{request.BeneficiaryAccount}");
            sb.AppendLine(request.BeneficiaryParty);
            sb.AppendLine($":70:{request.RemittanceInfo ?? "PAYMENT"}");
            sb.AppendLine($"EpochId: {_currentEpoch.EpochId}");
            sb.AppendLine(riskClassification);
            sb.AppendLine($":71A:{request.ChargeIndicator ?? "SHA"}");
            sb.AppendLine($":72:{request.SenderToReceiverInfo ?? "/ACK/REQUEST ACKNOWLEDGMENT"}");
            sb.AppendLine("-}");

            return sb.ToString();
        }

        private string BuildMt910MessageContent(MtEquivalentNarrative narrative, MtNarrativeRequest request)
        {
            var sb = new StringBuilder();

            sb.AppendLine("{1:F01KORENETVXXXX0000000000}");
            sb.AppendLine($"{{2:O9100000{DateTime.UtcNow:yyMMdd}{request.ReceiverIdentifier}XXXX00000000000000{DateTime.UtcNow:yyMMddHHmm}N}}");
            sb.AppendLine("{4:");
            sb.AppendLine($":20:{request.TransactionReference}");
            sb.AppendLine($":21:{request.RelatedReference ?? "NONREF"}");
            sb.AppendLine($":25:{request.BeneficiaryAccount}");
            sb.AppendLine($":32A:{request.ValueDate ?? DateTime.UtcNow.ToString("yyMMdd")}{request.CurrencyCode}{FormatAmount(request.Amount)}");
            sb.AppendLine($":50:/{request.OrderingPartyAccount}");
            sb.AppendLine(request.OrderingParty);
            sb.AppendLine($":52A:{request.SenderIdentifier}");

            if (!string.IsNullOrEmpty(request.SenderToReceiverInfo))
            {
                sb.AppendLine($":72:{request.SenderToReceiverInfo}");
            }

            sb.AppendLine("-}");

            return sb.ToString();
        }

        private string BuildMt199MessageContent(MtEquivalentNarrative narrative, MtNarrativeRequest request)
        {
            var sb = new StringBuilder();

            sb.AppendLine("{1:F01KORENETVXXXX0000000000}");
            sb.AppendLine($"{{2:O1990000{DateTime.UtcNow:yyMMdd}{request.ReceiverIdentifier}XXXX00000000000000{DateTime.UtcNow:yyMMddHHmm}N}}");
            sb.AppendLine("{4:");
            sb.AppendLine($":20:{request.TransactionReference}");
            sb.AppendLine($":21:{request.RelatedReference ?? "NONREF"}");
            sb.AppendLine($":79:{request.SenderToReceiverInfo ?? "FREE FORMAT MESSAGE"}");
            sb.AppendLine($"EpochId: {_currentEpoch.EpochId}");
            sb.AppendLine($"GenesisHash: {_currentEpoch.GenesisHash[..32]}");
            sb.AppendLine("-}");

            return sb.ToString();
        }

        private string BuildMt202MessageContent(MtEquivalentNarrative narrative, MtNarrativeRequest request)
        {
            var sb = new StringBuilder();

            sb.AppendLine("{1:F01KORENETVXXXX0000000000}");
            sb.AppendLine($"{{2:O2020000{DateTime.UtcNow:yyMMdd}{request.ReceiverIdentifier}XXXX00000000000000{DateTime.UtcNow:yyMMddHHmm}N}}");
            sb.AppendLine("{4:");
            sb.AppendLine($":20:{request.TransactionReference}");
            sb.AppendLine($":21:{request.RelatedReference ?? "NONREF"}");
            sb.AppendLine($":32A:{request.ValueDate ?? DateTime.UtcNow.ToString("yyMMdd")}{request.CurrencyCode}{FormatAmount(request.Amount)}");
            sb.AppendLine($":52A:{request.SenderIdentifier}");

            if (!string.IsNullOrEmpty(request.IntermediaryIdentifier))
            {
                sb.AppendLine($":53A:{request.IntermediaryIdentifier}");
            }

            if (!string.IsNullOrEmpty(request.AccountWithInstitution))
            {
                sb.AppendLine($":57A:{request.AccountWithInstitution}");
            }

            sb.AppendLine($":58A:{request.ReceiverIdentifier}");

            if (!string.IsNullOrEmpty(request.SenderToReceiverInfo))
            {
                sb.AppendLine($":72:{request.SenderToReceiverInfo}");
            }

            sb.AppendLine("-}");

            return sb.ToString();
        }

        private string FormatAmount(decimal amount)
        {
            return amount.ToString("F2", CultureInfo.InvariantCulture).Replace(".", ",");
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
    /// Request to generate an MT-equivalent narrative.
    /// </summary>
    public class MtNarrativeRequest
    {
        public string TransactionReference { get; set; } = string.Empty;
        public string? RelatedReference { get; set; }
        public string SenderIdentifier { get; set; } = string.Empty;
        public string ReceiverIdentifier { get; set; } = string.Empty;
        public string? ValueDate { get; set; }
        public string CurrencyCode { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string OrderingParty { get; set; } = string.Empty;
        public string OrderingPartyAccount { get; set; } = string.Empty;
        public string BeneficiaryParty { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string BeneficiaryCountry { get; set; } = string.Empty;
        public string? IntermediaryIdentifier { get; set; }
        public string? AccountWithInstitution { get; set; }
        public string? ChargeIndicator { get; set; }
        public string? SenderToReceiverInfo { get; set; }
        public string? RegulatoryReporting { get; set; }
        public string? RemittanceInfo { get; set; }
        public Dictionary<string, string>? Metadata { get; set; }
    }

    /// <summary>
    /// Result of MT-equivalent narrative generation.
    /// </summary>
    public class MtNarrativeResult
    {
        public bool Success { get; set; }
        public string NarrativeId { get; set; } = string.Empty;
        public string EpochId { get; set; } = string.Empty;
        public string GenesisHash { get; set; } = string.Empty;
        public MtEquivalentNarrative? Narrative { get; set; }
        public string RiskClassification { get; set; } = string.Empty;
        public string? ErrorCode { get; set; }
        public string? ErrorMessage { get; set; }
    }
}
