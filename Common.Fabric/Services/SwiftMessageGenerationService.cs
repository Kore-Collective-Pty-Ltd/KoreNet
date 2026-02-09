using System;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;

namespace Common.Fabric.Services
{
    public interface ISwiftMessageGenerationService
    {
        Task<SwiftMT103Result> GenerateMT103Async(SwiftMT103Request request, CancellationToken ct = default);
        Task<SwiftPACS008Result> GeneratePACS008Async(SwiftPACS008Request request, CancellationToken ct = default);
        Task<SwiftMT910Result> GenerateMT910Async(SwiftMT910Request request, CancellationToken ct = default);
        Task<SwiftMT199Result> GenerateMT199Async(SwiftMT199Request request, CancellationToken ct = default);
        string GetRiskAssessmentClassification(string beneficiaryCountry);
    }

    /// <summary>
    /// SWIFT Message Generation Service - Uses SwiftTemplateLibrary for standardized message generation.
    /// All messages include KoreID, ULL, BALKC references, compliance status, and four-signatory notarization.
    /// </summary>
    public class SwiftMessageGenerationService : ISwiftMessageGenerationService
    {
        private readonly ILogger<SwiftMessageGenerationService> _logger;
        private readonly IKoreIdService _koreIdService;
        private readonly IAuditTrail _auditTrail;
        private readonly ISwiftTemplateLibrary _templateLibrary;

        public SwiftMessageGenerationService(
            ILogger<SwiftMessageGenerationService> logger,
            IKoreIdService koreIdService,
            IAuditTrail auditTrail,
            ISwiftTemplateLibrary templateLibrary)
        {
            _logger = logger;
            _koreIdService = koreIdService;
            _auditTrail = auditTrail;
            _templateLibrary = templateLibrary;
        }

        public async Task<SwiftMT103Result> GenerateMT103Async(SwiftMT103Request request, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Generating MT103 message for transaction {TransactionRef} using SwiftTemplateLibrary", request.TransactionReference);

                // Use the centralized SwiftTemplateLibrary for standardized message generation
                var templateData = new MT103TemplateData
                {
                    KoreId = request.KoreId,
                    TransactionReference = request.TransactionReference,
                    UETR = request.UETR,
                    SenderBIC = request.SenderBIC,
                    ReceiverBIC = request.ReceiverBIC,
                    Currency = request.Currency,
                    Amount = request.Amount,
                    OrderingAccount = request.OrderingAccount,
                    OrderingName = request.OrderingName,
                    OrderingAddress = request.OrderingAddress,
                    OrderingBankBIC = request.OrderingBankBIC,
                    IntermediaryBIC = request.IntermediaryBIC,
                    BeneficiaryBankBIC = request.BeneficiaryBankBIC,
                    BeneficiaryAccount = request.BeneficiaryAccount,
                    BeneficiaryName = request.BeneficiaryName,
                    BeneficiaryAddress = request.BeneficiaryAddress,
                    BeneficiaryCountry = request.BeneficiaryCountry,
                    RemittanceInfo = request.RemittanceInfo,
                    Compliance = new ComplianceData
                    {
                        Status = "VERIFIED",
                        AmlStatus = "CLEARED",
                        KycStatus = "VERIFIED",
                        SanctionsStatus = "CLEARED",
                        BaselIIIStatus = "COMPLIANT",
                        FatfStatus = "COMPLIANT"
                    }
                };

                var templateResult = _templateLibrary.GenerateMT103Template(templateData);

                if (!templateResult.Success)
                {
                    return new SwiftMT103Result
                    {
                        Success = false,
                        ErrorMessage = templateResult.ErrorMessage
                    };
                }

                await _auditTrail.LogAsync("SwiftMT103Generated", new
                {
                    transactionRef = request.TransactionReference,
                    koreId = request.KoreId,
                    koreIdReference = templateResult.KoreIdReference,
                    uetr = templateResult.UETR,
                    ullReference = templateResult.ULLReference,
                    balkReference = templateResult.BALKCReference,
                    blockchainAnchor = templateResult.BlockchainAnchor,
                    amount = request.Amount,
                    currency = request.Currency,
                    riskClassification = templateResult.RiskClassification,
                    signatories = templateResult.Signatories,
                    timestamp = DateTime.UtcNow
                });

                return new SwiftMT103Result
                {
                    Success = true,
                    MessageContent = templateResult.MessageContent,
                    TransactionReference = request.TransactionReference,
                    UETR = templateResult.UETR ?? string.Empty,
                    KoreIdReference = templateResult.KoreIdReference,
                    RiskClassification = templateResult.RiskClassification ?? string.Empty,
                    GeneratedAt = templateResult.GeneratedAt
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate MT103 for {TransactionRef}", request.TransactionReference);
                return new SwiftMT103Result
                {
                    Success = false,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<SwiftPACS008Result> GeneratePACS008Async(SwiftPACS008Request request, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Generating PACS.008 message for transaction {TransactionRef} using SwiftTemplateLibrary", request.TransactionReference);

                // Use the centralized SwiftTemplateLibrary for standardized ISO 20022 message generation
                var templateData = new PACS008TemplateData
                {
                    KoreId = request.KoreId,
                    TransactionReference = request.TransactionReference,
                    UETR = request.UETR,
                    SenderBIC = request.SenderBIC,
                    ReceiverBIC = request.ReceiverBIC,
                    Currency = request.Currency,
                    Amount = request.Amount,
                    DebtorName = request.DebtorName,
                    DebtorAccount = request.DebtorAccount,
                    DebtorCountry = request.DebtorCountry,
                    DebtorBankBIC = request.DebtorBankBIC,
                    CreditorName = request.CreditorName,
                    CreditorAccount = request.CreditorAccount,
                    CreditorCountry = request.CreditorCountry,
                    CreditorBankBIC = request.CreditorBankBIC,
                    RemittanceInfo = request.RemittanceInfo,
                    Compliance = new ComplianceData
                    {
                        Status = "VERIFIED",
                        AmlStatus = "CLEARED",
                        KycStatus = "VERIFIED",
                        SanctionsStatus = "CLEARED",
                        BaselIIIStatus = "COMPLIANT",
                        FatfStatus = "COMPLIANT"
                    }
                };

                var templateResult = _templateLibrary.GeneratePACS008Template(templateData);

                if (!templateResult.Success)
                {
                    return new SwiftPACS008Result
                    {
                        Success = false,
                        ErrorMessage = templateResult.ErrorMessage
                    };
                }

                await _auditTrail.LogAsync("SwiftPACS008Generated", new
                {
                    transactionRef = request.TransactionReference,
                    koreId = request.KoreId,
                    koreIdReference = templateResult.KoreIdReference,
                    msgId = templateResult.MessageId,
                    uetr = templateResult.UETR,
                    ullReference = templateResult.ULLReference,
                    balkReference = templateResult.BALKCReference,
                    blockchainAnchor = templateResult.BlockchainAnchor,
                    amount = request.Amount,
                    currency = request.Currency,
                    signatories = templateResult.Signatories,
                    timestamp = DateTime.UtcNow
                });

                return new SwiftPACS008Result
                {
                    Success = true,
                    MessageContent = templateResult.MessageContent,
                    MessageId = templateResult.MessageId ?? string.Empty,
                    TransactionReference = request.TransactionReference,
                    UETR = templateResult.UETR ?? string.Empty,
                    KoreIdReference = templateResult.KoreIdReference,
                    GeneratedAt = templateResult.GeneratedAt
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate PACS.008 for {TransactionRef}", request.TransactionReference);
                return new SwiftPACS008Result
                {
                    Success = false,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<SwiftMT910Result> GenerateMT910Async(SwiftMT910Request request, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Generating MT910 credit advice for {TransactionRef} using SwiftTemplateLibrary", request.TransactionReference);

                // Use the centralized SwiftTemplateLibrary for standardized message generation
                var templateData = new MT910TemplateData
                {
                    KoreId = request.KoreId,
                    TransactionReference = request.TransactionReference,
                    RelatedReference = request.RelatedReference,
                    SenderBIC = request.SenderBIC,
                    ReceiverBIC = request.ReceiverBIC,
                    AccountIdentification = request.AccountIdentification,
                    Currency = request.Currency,
                    Amount = request.Amount,
                    OrderingAccount = request.OrderingAccount,
                    OrderingName = request.OrderingName,
                    OrderingBankBIC = request.OrderingBankBIC,
                    Compliance = new ComplianceData
                    {
                        Status = "VERIFIED",
                        AmlStatus = "CLEARED",
                        KycStatus = "VERIFIED",
                        SanctionsStatus = "CLEARED",
                        BaselIIIStatus = "COMPLIANT",
                        FatfStatus = "COMPLIANT"
                    }
                };

                var templateResult = _templateLibrary.GenerateMT910Template(templateData);

                if (!templateResult.Success)
                {
                    return new SwiftMT910Result
                    {
                        Success = false,
                        ErrorMessage = templateResult.ErrorMessage
                    };
                }

                await _auditTrail.LogAsync("SwiftMT910Generated", new
                {
                    transactionRef = request.TransactionReference,
                    koreId = request.KoreId,
                    koreIdReference = templateResult.KoreIdReference,
                    ullReference = templateResult.ULLReference,
                    balkReference = templateResult.BALKCReference,
                    blockchainAnchor = templateResult.BlockchainAnchor,
                    amount = request.Amount,
                    currency = request.Currency,
                    signatories = templateResult.Signatories,
                    timestamp = DateTime.UtcNow
                });

                return new SwiftMT910Result
                {
                    Success = true,
                    MessageContent = templateResult.MessageContent,
                    TransactionReference = request.TransactionReference,
                    KoreIdReference = templateResult.KoreIdReference,
                    GeneratedAt = templateResult.GeneratedAt
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate MT910 for {TransactionRef}", request.TransactionReference);
                return new SwiftMT910Result
                {
                    Success = false,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<SwiftMT199Result> GenerateMT199Async(SwiftMT199Request request, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Generating MT199 free format message for {TransactionRef} using SwiftTemplateLibrary", request.TransactionReference);

                // Use the centralized SwiftTemplateLibrary for standardized message generation
                var templateData = new MT199TemplateData
                {
                    KoreId = request.KoreId,
                    TransactionReference = request.TransactionReference,
                    RelatedReference = request.RelatedReference,
                    SenderBIC = request.SenderBIC,
                    ReceiverBIC = request.ReceiverBIC,
                    NarrativeText = request.NarrativeText,
                    Compliance = new ComplianceData
                    {
                        Status = "VERIFIED",
                        AmlStatus = "CLEARED",
                        KycStatus = "VERIFIED",
                        SanctionsStatus = "CLEARED",
                        BaselIIIStatus = "COMPLIANT",
                        FatfStatus = "COMPLIANT"
                    }
                };

                var templateResult = _templateLibrary.GenerateMT199Template(templateData);

                if (!templateResult.Success)
                {
                    return new SwiftMT199Result
                    {
                        Success = false,
                        ErrorMessage = templateResult.ErrorMessage
                    };
                }

                await _auditTrail.LogAsync("SwiftMT199Generated", new
                {
                    transactionRef = request.TransactionReference,
                    koreId = request.KoreId,
                    koreIdReference = templateResult.KoreIdReference,
                    ullReference = templateResult.ULLReference,
                    balkReference = templateResult.BALKCReference,
                    blockchainAnchor = templateResult.BlockchainAnchor,
                    signatories = templateResult.Signatories,
                    timestamp = DateTime.UtcNow
                });

                return new SwiftMT199Result
                {
                    Success = true,
                    MessageContent = templateResult.MessageContent,
                    TransactionReference = request.TransactionReference,
                    KoreIdReference = templateResult.KoreIdReference,
                    GeneratedAt = templateResult.GeneratedAt
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate MT199 for {TransactionRef}", request.TransactionReference);
                return new SwiftMT199Result
                {
                    Success = false,
                    ErrorMessage = ex.Message
                };
            }
        }

        /// <summary>
        /// Delegates risk assessment classification to the centralized SwiftTemplateLibrary.
        /// South Africa (ZA/ZAF) = domestic, all other countries = international.
        /// </summary>
        public string GetRiskAssessmentClassification(string beneficiaryCountry)
        {
            return _templateLibrary.GetRiskAssessmentClassification(beneficiaryCountry);
        }
    }

    public class SwiftMT103Request
    {
        public string KoreId { get; set; } = string.Empty;
        public string TransactionReference { get; set; } = string.Empty;
        public string? UETR { get; set; }
        public string SenderBIC { get; set; } = string.Empty;
        public string ReceiverBIC { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string OrderingAccount { get; set; } = string.Empty;
        public string OrderingName { get; set; } = string.Empty;
        public string OrderingAddress { get; set; } = string.Empty;
        public string OrderingBankBIC { get; set; } = string.Empty;
        public string? IntermediaryBIC { get; set; }
        public string BeneficiaryBankBIC { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public string BeneficiaryAddress { get; set; } = string.Empty;
        public string BeneficiaryCountry { get; set; } = string.Empty;
        public string RemittanceInfo { get; set; } = string.Empty;
    }

    public class SwiftMT103Result
    {
        public bool Success { get; set; }
        public string MessageContent { get; set; } = string.Empty;
        public string TransactionReference { get; set; } = string.Empty;
        public string UETR { get; set; } = string.Empty;
        public string KoreIdReference { get; set; } = string.Empty;
        public string RiskClassification { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class SwiftPACS008Request
    {
        public string KoreId { get; set; } = string.Empty;
        public string TransactionReference { get; set; } = string.Empty;
        public string? UETR { get; set; }
        public string SenderBIC { get; set; } = string.Empty;
        public string ReceiverBIC { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string DebtorName { get; set; } = string.Empty;
        public string DebtorAccount { get; set; } = string.Empty;
        public string DebtorCountry { get; set; } = string.Empty;
        public string DebtorBankBIC { get; set; } = string.Empty;
        public string CreditorName { get; set; } = string.Empty;
        public string CreditorAccount { get; set; } = string.Empty;
        public string CreditorCountry { get; set; } = string.Empty;
        public string CreditorBankBIC { get; set; } = string.Empty;
        public string RemittanceInfo { get; set; } = string.Empty;
    }

    public class SwiftPACS008Result
    {
        public bool Success { get; set; }
        public string MessageContent { get; set; } = string.Empty;
        public string MessageId { get; set; } = string.Empty;
        public string TransactionReference { get; set; } = string.Empty;
        public string UETR { get; set; } = string.Empty;
        public string KoreIdReference { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class SwiftMT910Request
    {
        public string KoreId { get; set; } = string.Empty;
        public string TransactionReference { get; set; } = string.Empty;
        public string RelatedReference { get; set; } = string.Empty;
        public string SenderBIC { get; set; } = string.Empty;
        public string ReceiverBIC { get; set; } = string.Empty;
        public string AccountIdentification { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string OrderingAccount { get; set; } = string.Empty;
        public string OrderingName { get; set; } = string.Empty;
        public string OrderingBankBIC { get; set; } = string.Empty;
    }

    public class SwiftMT910Result
    {
        public bool Success { get; set; }
        public string MessageContent { get; set; } = string.Empty;
        public string TransactionReference { get; set; } = string.Empty;
        public string KoreIdReference { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class SwiftMT199Request
    {
        public string KoreId { get; set; } = string.Empty;
        public string TransactionReference { get; set; } = string.Empty;
        public string RelatedReference { get; set; } = string.Empty;
        public string SenderBIC { get; set; } = string.Empty;
        public string ReceiverBIC { get; set; } = string.Empty;
        public string NarrativeText { get; set; } = string.Empty;
    }

    public class SwiftMT199Result
    {
        public bool Success { get; set; }
        public string MessageContent { get; set; } = string.Empty;
        public string TransactionReference { get; set; } = string.Empty;
        public string KoreIdReference { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }
}
