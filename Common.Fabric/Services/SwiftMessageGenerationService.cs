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

    public class SwiftMessageGenerationService : ISwiftMessageGenerationService
    {
        private readonly ILogger<SwiftMessageGenerationService> _logger;
        private readonly IKoreIdService _koreIdService;
        private readonly IAuditTrail _auditTrail;

        public SwiftMessageGenerationService(
            ILogger<SwiftMessageGenerationService> logger,
            IKoreIdService koreIdService,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _koreIdService = koreIdService;
            _auditTrail = auditTrail;
        }

        public async Task<SwiftMT103Result> GenerateMT103Async(SwiftMT103Request request, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Generating MT103 message for transaction {TransactionRef}", request.TransactionReference);

                var koreIdReference = _koreIdService.FormatKoreIdForSwiftReference(request.KoreId);
                var uetr = request.UETR ?? Guid.NewGuid().ToString().ToUpper();
                var riskClassification = GetRiskAssessmentClassification(request.BeneficiaryCountry);

                var mt103 = new StringBuilder();
                mt103.AppendLine("{1:F01" + request.SenderBIC + "0000000000}{2:O1031200" + DateTime.UtcNow.ToString("yyMMdd") + request.ReceiverBIC + "00000000001200N}{3:{108:" + uetr + "}}");
                mt103.AppendLine("{4:");
                mt103.AppendLine(":20:" + request.TransactionReference);
                mt103.AppendLine(":23B:CRED");
                mt103.AppendLine(":32A:" + DateTime.UtcNow.ToString("yyMMdd") + request.Currency + request.Amount.ToString("F2").Replace(".", ","));
                mt103.AppendLine(":33B:" + request.Currency + request.Amount.ToString("F2").Replace(".", ","));
                mt103.AppendLine(":50K:/" + request.OrderingAccount);
                mt103.AppendLine(request.OrderingName);
                mt103.AppendLine(request.OrderingAddress);
                mt103.AppendLine(":52A:" + request.OrderingBankBIC);
                mt103.AppendLine(":53A:" + (request.IntermediaryBIC ?? request.SenderBIC));
                mt103.AppendLine(":57A:" + request.BeneficiaryBankBIC);
                mt103.AppendLine(":59:/" + request.BeneficiaryAccount);
                mt103.AppendLine(request.BeneficiaryName);
                mt103.AppendLine(request.BeneficiaryAddress);
                mt103.AppendLine(":70:" + request.RemittanceInfo);
                mt103.AppendLine(koreIdReference);
                mt103.AppendLine(":71A:OUR");
                mt103.AppendLine(":72:/KOREID/" + koreIdReference);
                mt103.AppendLine("/REC/RETN");
                mt103.AppendLine("/ACK/REQUEST ACKNOWLEDGMENT");
                mt103.AppendLine("-}");
                mt103.AppendLine("{5:{MAC:00000000}{CHK:000000000000}}");

                await _auditTrail.LogAsync("SwiftMT103Generated", new
                {
                    transactionRef = request.TransactionReference,
                    koreId = request.KoreId,
                    koreIdReference,
                    uetr,
                    amount = request.Amount,
                    currency = request.Currency,
                    riskClassification,
                    timestamp = DateTime.UtcNow
                });

                return new SwiftMT103Result
                {
                    Success = true,
                    MessageContent = mt103.ToString(),
                    TransactionReference = request.TransactionReference,
                    UETR = uetr,
                    KoreIdReference = koreIdReference,
                    RiskClassification = riskClassification,
                    GeneratedAt = DateTime.UtcNow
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
                _logger.LogInformation("Generating PACS.008 message for transaction {TransactionRef}", request.TransactionReference);

                var koreIdReference = _koreIdService.FormatKoreIdForSwiftReference(request.KoreId);
                var uetr = request.UETR ?? Guid.NewGuid().ToString().ToUpper();
                var msgId = $"PACS008{DateTime.UtcNow:yyyyMMddHHmmss}{Guid.NewGuid().ToString("N").Substring(0, 8).ToUpper()}";

                var pacs008 = new StringBuilder();
                pacs008.AppendLine("<?xml version=\"1.0\" encoding=\"UTF-8\"?>");
                pacs008.AppendLine("<Document xmlns=\"urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08\">");
                pacs008.AppendLine("  <FIToFICstmrCdtTrf>");
                pacs008.AppendLine("    <GrpHdr>");
                pacs008.AppendLine($"      <MsgId>{msgId}</MsgId>");
                pacs008.AppendLine($"      <CreDtTm>{DateTime.UtcNow:yyyy-MM-ddTHH:mm:ss.fffZ}</CreDtTm>");
                pacs008.AppendLine("      <NbOfTxs>1</NbOfTxs>");
                pacs008.AppendLine($"      <TtlIntrBkSttlmAmt Ccy=\"{request.Currency}\">{request.Amount:F2}</TtlIntrBkSttlmAmt>");
                pacs008.AppendLine($"      <IntrBkSttlmDt>{DateTime.UtcNow:yyyy-MM-dd}</IntrBkSttlmDt>");
                pacs008.AppendLine("      <SttlmInf>");
                pacs008.AppendLine("        <SttlmMtd>INDA</SttlmMtd>");
                pacs008.AppendLine("      </SttlmInf>");
                pacs008.AppendLine("    </GrpHdr>");
                pacs008.AppendLine("    <CdtTrfTxInf>");
                pacs008.AppendLine("      <PmtId>");
                pacs008.AppendLine($"        <InstrId>{request.TransactionReference}</InstrId>");
                pacs008.AppendLine($"        <EndToEndId>{koreIdReference}</EndToEndId>");
                pacs008.AppendLine($"        <UETR>{uetr}</UETR>");
                pacs008.AppendLine("      </PmtId>");
                pacs008.AppendLine("      <PmtTpInf>");
                pacs008.AppendLine("        <SvcLvl>");
                pacs008.AppendLine("          <Cd>URGP</Cd>");
                pacs008.AppendLine("        </SvcLvl>");
                pacs008.AppendLine("      </PmtTpInf>");
                pacs008.AppendLine($"      <IntrBkSttlmAmt Ccy=\"{request.Currency}\">{request.Amount:F2}</IntrBkSttlmAmt>");
                pacs008.AppendLine("      <ChrgBr>SHAR</ChrgBr>");
                pacs008.AppendLine("      <InstgAgt>");
                pacs008.AppendLine("        <FinInstnId>");
                pacs008.AppendLine($"          <BICFI>{request.SenderBIC}</BICFI>");
                pacs008.AppendLine("        </FinInstnId>");
                pacs008.AppendLine("      </InstgAgt>");
                pacs008.AppendLine("      <InstdAgt>");
                pacs008.AppendLine("        <FinInstnId>");
                pacs008.AppendLine($"          <BICFI>{request.ReceiverBIC}</BICFI>");
                pacs008.AppendLine("        </FinInstnId>");
                pacs008.AppendLine("      </InstdAgt>");
                pacs008.AppendLine("      <Dbtr>");
                pacs008.AppendLine($"        <Nm>{request.DebtorName}</Nm>");
                pacs008.AppendLine("        <PstlAdr>");
                pacs008.AppendLine($"          <Ctry>{request.DebtorCountry}</Ctry>");
                pacs008.AppendLine("        </PstlAdr>");
                pacs008.AppendLine("      </Dbtr>");
                pacs008.AppendLine("      <DbtrAcct>");
                pacs008.AppendLine("        <Id>");
                pacs008.AppendLine($"          <IBAN>{request.DebtorAccount}</IBAN>");
                pacs008.AppendLine("        </Id>");
                pacs008.AppendLine("      </DbtrAcct>");
                pacs008.AppendLine("      <DbtrAgt>");
                pacs008.AppendLine("        <FinInstnId>");
                pacs008.AppendLine($"          <BICFI>{request.DebtorBankBIC}</BICFI>");
                pacs008.AppendLine("        </FinInstnId>");
                pacs008.AppendLine("      </DbtrAgt>");
                pacs008.AppendLine("      <CdtrAgt>");
                pacs008.AppendLine("        <FinInstnId>");
                pacs008.AppendLine($"          <BICFI>{request.CreditorBankBIC}</BICFI>");
                pacs008.AppendLine("        </FinInstnId>");
                pacs008.AppendLine("      </CdtrAgt>");
                pacs008.AppendLine("      <Cdtr>");
                pacs008.AppendLine($"        <Nm>{request.CreditorName}</Nm>");
                pacs008.AppendLine("        <PstlAdr>");
                pacs008.AppendLine($"          <Ctry>{request.CreditorCountry}</Ctry>");
                pacs008.AppendLine("        </PstlAdr>");
                pacs008.AppendLine("      </Cdtr>");
                pacs008.AppendLine("      <CdtrAcct>");
                pacs008.AppendLine("        <Id>");
                pacs008.AppendLine($"          <IBAN>{request.CreditorAccount}</IBAN>");
                pacs008.AppendLine("        </Id>");
                pacs008.AppendLine("      </CdtrAcct>");
                pacs008.AppendLine("      <RmtInf>");
                pacs008.AppendLine($"        <Ustrd>{request.RemittanceInfo}</Ustrd>");
                pacs008.AppendLine($"        <Ustrd>KOREID:{koreIdReference}</Ustrd>");
                pacs008.AppendLine("      </RmtInf>");
                pacs008.AppendLine("    </CdtTrfTxInf>");
                pacs008.AppendLine("  </FIToFICstmrCdtTrf>");
                pacs008.AppendLine("</Document>");

                await _auditTrail.LogAsync("SwiftPACS008Generated", new
                {
                    transactionRef = request.TransactionReference,
                    koreId = request.KoreId,
                    koreIdReference,
                    msgId,
                    uetr,
                    amount = request.Amount,
                    currency = request.Currency,
                    timestamp = DateTime.UtcNow
                });

                return new SwiftPACS008Result
                {
                    Success = true,
                    MessageContent = pacs008.ToString(),
                    MessageId = msgId,
                    TransactionReference = request.TransactionReference,
                    UETR = uetr,
                    KoreIdReference = koreIdReference,
                    GeneratedAt = DateTime.UtcNow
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
                _logger.LogInformation("Generating MT910 credit advice for {TransactionRef}", request.TransactionReference);

                var koreIdReference = _koreIdService.FormatKoreIdForSwiftReference(request.KoreId);

                var mt910 = new StringBuilder();
                mt910.AppendLine("{1:F01" + request.SenderBIC + "0000000000}{2:O9101200" + DateTime.UtcNow.ToString("yyMMdd") + request.ReceiverBIC + "00000000001200N}");
                mt910.AppendLine("{4:");
                mt910.AppendLine(":20:" + request.TransactionReference);
                mt910.AppendLine(":21:" + request.RelatedReference);
                mt910.AppendLine(":25:" + request.AccountIdentification);
                mt910.AppendLine(":32A:" + DateTime.UtcNow.ToString("yyMMdd") + request.Currency + request.Amount.ToString("F2").Replace(".", ","));
                mt910.AppendLine(":50K:/" + request.OrderingAccount);
                mt910.AppendLine(request.OrderingName);
                mt910.AppendLine(":52A:" + request.OrderingBankBIC);
                mt910.AppendLine(":72:/KOREID/" + koreIdReference);
                mt910.AppendLine("-}");

                await _auditTrail.LogAsync("SwiftMT910Generated", new
                {
                    transactionRef = request.TransactionReference,
                    koreId = request.KoreId,
                    koreIdReference,
                    amount = request.Amount,
                    currency = request.Currency,
                    timestamp = DateTime.UtcNow
                });

                return new SwiftMT910Result
                {
                    Success = true,
                    MessageContent = mt910.ToString(),
                    TransactionReference = request.TransactionReference,
                    KoreIdReference = koreIdReference,
                    GeneratedAt = DateTime.UtcNow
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
                _logger.LogInformation("Generating MT199 free format message for {TransactionRef}", request.TransactionReference);

                var koreIdReference = _koreIdService.FormatKoreIdForSwiftReference(request.KoreId);

                var mt199 = new StringBuilder();
                mt199.AppendLine("{1:F01" + request.SenderBIC + "0000000000}{2:O1991200" + DateTime.UtcNow.ToString("yyMMdd") + request.ReceiverBIC + "00000000001200N}");
                mt199.AppendLine("{4:");
                mt199.AppendLine(":20:" + request.TransactionReference);
                mt199.AppendLine(":21:" + request.RelatedReference);
                mt199.AppendLine(":79:" + request.NarrativeText);
                mt199.AppendLine("/KOREID/" + koreIdReference);
                mt199.AppendLine("-}");

                await _auditTrail.LogAsync("SwiftMT199Generated", new
                {
                    transactionRef = request.TransactionReference,
                    koreId = request.KoreId,
                    koreIdReference,
                    timestamp = DateTime.UtcNow
                });

                return new SwiftMT199Result
                {
                    Success = true,
                    MessageContent = mt199.ToString(),
                    TransactionReference = request.TransactionReference,
                    KoreIdReference = koreIdReference,
                    GeneratedAt = DateTime.UtcNow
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

        public string GetRiskAssessmentClassification(string beneficiaryCountry)
        {
            if (string.IsNullOrWhiteSpace(beneficiaryCountry))
                return "international";

            return beneficiaryCountry.ToUpper() switch
            {
                "ZA" or "ZAF" or "SOUTH AFRICA" => "domestic",
                _ => "international"
            };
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
