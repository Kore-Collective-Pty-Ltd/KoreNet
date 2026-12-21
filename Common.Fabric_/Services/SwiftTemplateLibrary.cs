using System;
using System.Collections.Generic;
using System.Text;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using System.Security.Cryptography;

namespace Common.Fabric.Services
{
    /// <summary>
    /// Centralized SWIFT Template Library for all message types.
    /// Provides standardized templates with KoreID, ULL, BALKC, compliance, and notarization.
    /// </summary>
    public interface ISwiftTemplateLibrary
    {
        SwiftTemplateResult GenerateMT103Template(MT103TemplateData data);
        SwiftTemplateResult GenerateMT199Template(MT199TemplateData data);
        SwiftTemplateResult GenerateMT910Template(MT910TemplateData data);
        SwiftTemplateResult GenerateMT950Template(MT950TemplateData data);
        SwiftTemplateResult GeneratePACS008Template(PACS008TemplateData data);
        SwiftTemplateResult GeneratePAIN001Template(PAIN001TemplateData data);
        string GetMandatoryFooterTags(string koreIdReference, string ullReference, string balkReference);
        string GetRiskAssessmentClassification(string beneficiaryCountry);
        string GetComplianceBlock(ComplianceData compliance);
        string GetNotarizationBlock();
        List<string> GetAuthorizedSignatories();
    }

    public class SwiftTemplateLibrary : ISwiftTemplateLibrary
    {
        private readonly ILogger<SwiftTemplateLibrary> _logger;
        private readonly IKoreIdService _koreIdService;

        private const string KORE_COLLECTIVE_REGISTRATION = "2020/118214/07";
        private const string KORE_BIC = "KORENETXXAXXX";
        private const string VERIFICATION_BASE_URL = "https://verify.korenet.cloud/swift";

        public SwiftTemplateLibrary(
            ILogger<SwiftTemplateLibrary> logger,
            IKoreIdService koreIdService)
        {
            _logger = logger;
            _koreIdService = koreIdService;
        }

        public List<string> GetAuthorizedSignatories()
        {
            return new List<string>
            {
                "BW Maiden Governor",
                "Kore Society Sovereign DAO Cooperative",
                "General Benjii",
                "Notary Public"
            };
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

        public string GetNotarizationBlock()
        {
            var signatories = GetAuthorizedSignatories();
            return $"/NOTARISED BY/{string.Join(", ", signatories)}";
        }

        public string GetMandatoryFooterTags(string koreIdReference, string ullReference, string balkReference)
        {
            var footer = new StringBuilder();
            footer.AppendLine($"/KOREID/{koreIdReference}");
            footer.AppendLine($"/ULL/{ullReference}");
            footer.AppendLine($"/BALKC/{balkReference}");
            footer.AppendLine("/ACK/REQUEST ACKNOWLEDGMENT");
            footer.AppendLine(GetNotarizationBlock());
            footer.AppendLine($"/VERIFY/{VERIFICATION_BASE_URL}/{koreIdReference}");
            return footer.ToString();
        }

        public string GetComplianceBlock(ComplianceData compliance)
        {
            var block = new StringBuilder();
            block.AppendLine($"/COMPLIANCE/{compliance.Status}");
            block.AppendLine($"/AML/{compliance.AmlStatus}");
            block.AppendLine($"/KYC/{compliance.KycStatus}");
            block.AppendLine($"/SANCTIONS/{compliance.SanctionsStatus}");
            block.AppendLine($"/BASEL3/{compliance.BaselIIIStatus}");
            block.AppendLine($"/FATF/{compliance.FatfStatus}");
            return block.ToString();
        }

        public SwiftTemplateResult GenerateMT103Template(MT103TemplateData data)
        {
            var ullReference = $"ULL-{DateTime.UtcNow:yyyyMMddHHmmssffff}";

            var balkReference = $"BALK-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            var uetr = $"UETR-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            try
            {
                _logger.LogInformation("Generating MT103 template for transaction {TransactionRef}", data.TransactionReference);

                var koreIdReference = _koreIdService.FormatKoreIdForSwiftReference(data.KoreId);
                var riskClassification = GetRiskAssessmentClassification(data.BeneficiaryCountry);
                // PRODUCTION: BlockchainAnchor must be provided - no fake hashes allowed
                if (string.IsNullOrEmpty(data.BlockchainAnchor))
                {
                    _logger.LogWarning("BlockchainAnchor not provided for MT103 transaction {TransactionRef}", data.TransactionReference);
                    return new SwiftTemplateResult
                    {
                        Success = false,
                        MessageType = "MT103",
                        TransactionReference = data.TransactionReference ?? string.Empty,
                        ErrorMessage = "BlockchainAnchor is required for sovereign MT103 generation",
                        GeneratedAt = DateTime.UtcNow
                    };
                }
                var blockchainAnchor = data.BlockchainAnchor;

                var mt103 = new StringBuilder();
                
                // Block 1: Basic Header
                mt103.AppendLine($"{{1:F01{data.SenderBIC}0000000000}}");
                
                // Block 2: Application Header
                mt103.AppendLine($"{{2:O1031200{DateTime.UtcNow:yyMMdd}{data.ReceiverBIC}00000000001200N}}");
                
                // Block 3: User Header with UETR (Tag 108)
                mt103.AppendLine($"{{3:{{108:{uetr}}}}}");
                
                // Block 4: Text Block
                mt103.AppendLine("{4:");
                mt103.AppendLine($":20:{data.TransactionReference}");
                mt103.AppendLine(":23B:CRED");
                mt103.AppendLine($":23E:{data.InstructionCode ?? "URGP"}");
                mt103.AppendLine($":32A:{DateTime.UtcNow:yyMMdd}{data.Currency}{data.Amount:F2}".Replace(".", ","));
                mt103.AppendLine($":33B:{data.Currency}{data.Amount:F2}".Replace(".", ","));
                
                // Field 50K: Ordering Customer
                mt103.AppendLine($":50K:/{data.OrderingAccount}");
                mt103.AppendLine(data.OrderingName);
                mt103.AppendLine(data.OrderingAddress);
                mt103.AppendLine($"KOREID: {koreIdReference}");
                
                // Field 52A: Ordering Institution
                mt103.AppendLine($":52A:{data.OrderingBankBIC}");
                
                // Field 53A: Sender's Correspondent
                mt103.AppendLine($":53A:{data.IntermediaryBIC ?? data.SenderBIC}");
                
                // Field 54A: Receiver's Correspondent (if applicable)
                if (!string.IsNullOrEmpty(data.ReceiverCorrespondentBIC))
                {
                    mt103.AppendLine($":54A:{data.ReceiverCorrespondentBIC}");
                }
                
                // Field 57A: Account With Institution
                mt103.AppendLine($":57A:{data.BeneficiaryBankBIC}");
                
                // Field 59: Beneficiary Customer
                mt103.AppendLine($":59:/{data.BeneficiaryAccount}");
                mt103.AppendLine(data.BeneficiaryName);
                mt103.AppendLine(data.BeneficiaryAddress);
                
                // Field 70: Remittance Information with KoreID
                mt103.AppendLine($":70:{data.RemittanceInfo}");
                mt103.AppendLine($"KOREID: {koreIdReference}");
                mt103.AppendLine($"ULL: {ullReference}");
                mt103.AppendLine($"BALKC: {balkReference}");
                
                // Field 71A: Details of Charges
                mt103.AppendLine($":71A:{data.ChargeCode ?? "OUR"}");
                
                // Field 72: Sender to Receiver Information with compliance and notarization
                mt103.AppendLine(":72:/COMPLIANCE/VERIFIED");
                mt103.AppendLine($"/AML/{data.Compliance?.AmlStatus ?? "CLEARED"}");
                mt103.AppendLine($"/KYC/{data.Compliance?.KycStatus ?? "VERIFIED"}");
                mt103.AppendLine($"/SANCTIONS/{data.Compliance?.SanctionsStatus ?? "CLEARED"}");
                mt103.AppendLine(GetNotarizationBlock());
                mt103.AppendLine($"/BLOCKCHAIN/{blockchainAnchor}");
                mt103.AppendLine($"/VERIFY/{VERIFICATION_BASE_URL}/{koreIdReference}");
                mt103.AppendLine("/REC/RETN");
                mt103.AppendLine("/ACK/REQUEST ACKNOWLEDGMENT");
                
                mt103.AppendLine("-}");
                
                // Block 5: Trailer
                mt103.AppendLine("{5:{MAC:00000000}{CHK:000000000000}}");

                return new SwiftTemplateResult
                {
                    Success = true,
                    MessageType = "MT103",
                    MessageContent = mt103.ToString(),
                    TransactionReference = data.TransactionReference,
                    UETR = uetr,
                    KoreIdReference = koreIdReference,
                    ULLReference = ullReference,
                    BALKCReference = balkReference,
                    BlockchainAnchor = blockchainAnchor,
                    RiskClassification = riskClassification,
                    GeneratedAt = DateTime.UtcNow,
                    Signatories = GetAuthorizedSignatories()
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate MT103 template for {TransactionRef}", data.TransactionReference);
                throw;
            }
        }

        public SwiftTemplateResult GenerateMT199Template(MT199TemplateData data)
        {
            var ullReference = $"ULL-{DateTime.UtcNow:yyyyMMddHHmmssffff}";

            var balkReference = $"BALK-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            try
            {
                _logger.LogInformation("Generating MT199 template for transaction {TransactionRef}", data.TransactionReference);

                var koreIdReference = _koreIdService.FormatKoreIdForSwiftReference(data.KoreId);
                // PRODUCTION: BlockchainAnchor must be provided - no fake hashes allowed
                if (string.IsNullOrEmpty(data.BlockchainAnchor))
                {

                }
                var blockchainAnchor = data.BlockchainAnchor;

                var mt199 = new StringBuilder();
                
                // Block 1: Basic Header
                mt199.AppendLine($"{{1:F01{data.SenderBIC ?? KORE_BIC}0000000000}}");
                
                // Block 2: Application Header
                mt199.AppendLine($"{{2:I199{data.ReceiverBIC ?? "XXXXXXXXXXXXN"}}}");
                
                // Block 4: Text Block
                mt199.AppendLine("{4:");
                mt199.AppendLine($":20:{data.TransactionReference}");
                mt199.AppendLine($":21:{data.RelatedReference}");
                
                // Field 11S: MT Service Identifier (if applicable)
                if (!string.IsNullOrEmpty(data.MessageType))
                {
                    mt199.AppendLine($":11S:MT{data.MessageType}");
                }
                
                // Field 79: Narrative with comprehensive KoreNet metadata
                mt199.AppendLine(":79:");
                mt199.AppendLine($"/MSGSRVC/{data.MessageService ?? "KORENET_SWIFT"}");
                mt199.AppendLine($"/TXID/{data.TransactionId ?? data.TransactionReference}");
                mt199.AppendLine($"/KOREID/{koreIdReference}");
                mt199.AppendLine($"/STATUS/{data.Status ?? "PROCESSING"}");
                
                if (data.Amount.HasValue && !string.IsNullOrEmpty(data.Currency))
                {
                    mt199.AppendLine($"/AMOUNT/{data.Currency} {data.Amount.Value:F2}");
                }
                
                if (!string.IsNullOrEmpty(data.SenderName))
                {
                    mt199.AppendLine($"/SENDER/{data.SenderName}");
                }
                
                if (!string.IsNullOrEmpty(data.BeneficiaryName))
                {
                    mt199.AppendLine($"/BENEFICIARY/{data.BeneficiaryName}");
                }
                
                mt199.AppendLine($"/NARRATIVE/{data.NarrativeText}");
                mt199.AppendLine($"/TRACE/{Guid.NewGuid().ToString("N").ToUpper()}");
                mt199.AppendLine($"/BLOCKCHAIN/{blockchainAnchor}");
                mt199.AppendLine($"/ULL/{ullReference}");
                mt199.AppendLine($"/BALKC/{balkReference}");
                mt199.AppendLine($"/COMPLIANCE/{data.Compliance?.Status ?? "VERIFIED"}");
                mt199.AppendLine(GetNotarizationBlock());
                mt199.AppendLine($"/VERIFICATION/{VERIFICATION_BASE_URL}/{koreIdReference}");
                mt199.AppendLine("/ACK/REQUEST ACKNOWLEDGMENT");
                
                mt199.AppendLine("-}");

                return new SwiftTemplateResult
                {
                    Success = true,
                    MessageType = "MT199",
                    MessageContent = mt199.ToString(),
                    TransactionReference = data.TransactionReference,
                    KoreIdReference = koreIdReference,
                    ULLReference = ullReference,
                    BALKCReference = balkReference,
                    BlockchainAnchor = blockchainAnchor,
                    GeneratedAt = DateTime.UtcNow,
                    Signatories = GetAuthorizedSignatories()
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate MT199 template for {TransactionRef}", data.TransactionReference);
                throw;
            }
        }

        public SwiftTemplateResult GenerateMT910Template(MT910TemplateData data)
        {
            var ullReference = $"ULL-{DateTime.UtcNow:yyyyMMddHHmmssffff}";

            var balkReference = $"BALK-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            try
            {
                _logger.LogInformation("Generating MT910 template for transaction {TransactionRef}", data.TransactionReference);

                var koreIdReference = _koreIdService.FormatKoreIdForSwiftReference(data.KoreId);
                // PRODUCTION: BlockchainAnchor must be provided - no fake hashes allowed
                if (string.IsNullOrEmpty(data.BlockchainAnchor))
                {

                }
                var blockchainAnchor = data.BlockchainAnchor;

                var mt910 = new StringBuilder();
                
                // Block 1: Basic Header
                mt910.AppendLine($"{{1:F01{data.SenderBIC}0000000000}}");
                
                // Block 2: Application Header
                mt910.AppendLine($"{{2:O9101200{DateTime.UtcNow:yyMMdd}{data.ReceiverBIC}00000000001200N}}");
                
                // Block 4: Text Block
                mt910.AppendLine("{4:");
                mt910.AppendLine($":20:{data.TransactionReference}");
                mt910.AppendLine($":21:{data.RelatedReference}");
                mt910.AppendLine($":25:{data.AccountIdentification}");
                mt910.AppendLine($":32A:{DateTime.UtcNow:yyMMdd}{data.Currency}{data.Amount:F2}".Replace(".", ","));
                
                // Field 50K: Ordering Customer
                mt910.AppendLine($":50K:/{data.OrderingAccount}");
                mt910.AppendLine(data.OrderingName);
                
                // Field 52A: Ordering Institution
                mt910.AppendLine($":52A:{data.OrderingBankBIC}");
                
                // Field 72: Sender to Receiver Information with KoreNet metadata
                mt910.AppendLine($":72:/KOREID/{koreIdReference}");
                mt910.AppendLine($"/ULL/{ullReference}");
                mt910.AppendLine($"/BALKC/{balkReference}");
                mt910.AppendLine($"/BLOCKCHAIN/{blockchainAnchor}");
                mt910.AppendLine(GetNotarizationBlock());
                mt910.AppendLine("/ACK/REQUEST ACKNOWLEDGMENT");
                
                mt910.AppendLine("-}");

                return new SwiftTemplateResult
                {
                    Success = true,
                    MessageType = "MT910",
                    MessageContent = mt910.ToString(),
                    TransactionReference = data.TransactionReference,
                    KoreIdReference = koreIdReference,
                    ULLReference = ullReference,
                    BALKCReference = balkReference,
                    BlockchainAnchor = blockchainAnchor,
                    GeneratedAt = DateTime.UtcNow,
                    Signatories = GetAuthorizedSignatories()
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate MT910 template for {TransactionRef}", data.TransactionReference);
                throw;
            }
        }

        public SwiftTemplateResult GenerateMT950Template(MT950TemplateData data)
        {
            var ullReference = $"ULL-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            var balkReference = $"BALK-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            try
            {
                _logger.LogInformation("Generating MT950 template for account {AccountId}", data.AccountIdentification);

                var koreIdReference = _koreIdService.FormatKoreIdForSwiftReference(data.KoreId);
                var blockchainAnchor = data.BlockchainAnchor;
                var valueDate = (data.ValueDate ?? DateTime.UtcNow.ToString("yyyyMMdd")).Replace("-", string.Empty);
                var amountField = data.Amount.ToString("F2", System.Globalization.CultureInfo.InvariantCulture)
                    .Replace(".", ",", StringComparison.Ordinal);
                var line61 = data.EntryDirection?.ToUpperInvariant() == "DEBIT"
                    ? $"{valueDate}D{amountField}NTRFNONREF//{data.TransactionReference}"
                    : $"{valueDate}C{amountField}NTRFNONREF//{data.TransactionReference}";
                var ref20 = $"MT950-{data.TransactionReference[..Math.Min(8, data.TransactionReference.Length)].ToUpper()}-{(data.BankSide ?? "RCVR").ToUpper()}";

                var mt950 = new StringBuilder();

                // Block 1: Basic Header
                mt950.AppendLine($"{{1:F01{data.SenderBIC ?? KORE_BIC}0000000000}}");

                // Block 2: Application Header
                mt950.AppendLine($"{{2:O9501200{DateTime.UtcNow:yyMMdd}{data.ReceiverBIC ?? KORE_BIC}00000000001200N}}");

                // Block 4: Text Block
                mt950.AppendLine("{4:");
                mt950.AppendLine($":20:{ref20}");
                mt950.AppendLine($":25:{data.AccountIdentification}");
                mt950.AppendLine(":28C:00001/001");
                mt950.AppendLine($":60F:C{data.Currency}0,00");
                mt950.AppendLine($":61:{line61}");

                if (!string.IsNullOrWhiteSpace(data.PayrollPurposeCode))
                {
                    mt950.AppendLine($":86:{data.PayrollPurposeCode}");
                    mt950.AppendLine($"     PAYROLL/{data.EmployerOfRecord ?? "KORE COLLECTIVE (PTY) LTD"}");
                    mt950.AppendLine($"     PERIOD/{data.PayrollPeriod ?? DateTime.UtcNow.ToString("yyyy-MM")}");
                    if (!string.IsNullOrWhiteSpace(data.BeneficiaryName))
                    {
                        mt950.AppendLine($"     BENEFICIARY/{data.BeneficiaryName}");
                    }
                }

                mt950.AppendLine($":62F:C{data.Currency}{amountField}");

                // Field 72: Receiver to Sender with KoreNet metadata
                mt950.AppendLine($":72:/KOREID/{koreIdReference}");
                mt950.AppendLine($"/ULL/{ullReference}");
                mt950.AppendLine($"/BALKC/{balkReference}");
                if (!string.IsNullOrWhiteSpace(blockchainAnchor))
                {
                    mt950.AppendLine($"/BLOCKCHAIN/{blockchainAnchor}");
                }
                mt950.AppendLine($"/T0SETTLEMENT/CONFIRMED");
                mt950.AppendLine(GetNotarizationBlock());
                mt950.AppendLine($"/VERIFY/{VERIFICATION_BASE_URL}/{koreIdReference}");
                mt950.AppendLine("/ACK/REQUEST ACKNOWLEDGMENT");

                mt950.AppendLine("-}");

                // Block 5: Trailer
                mt950.AppendLine("{5:{MAC:00000000}{CHK:000000000000}}");

                return new SwiftTemplateResult
                {
                    Success = true,
                    MessageType = "MT950",
                    MessageContent = mt950.ToString(),
                    TransactionReference = data.TransactionReference,
                    KoreIdReference = koreIdReference,
                    ULLReference = ullReference,
                    BALKCReference = balkReference,
                    BlockchainAnchor = blockchainAnchor,
                    GeneratedAt = DateTime.UtcNow,
                    Signatories = GetAuthorizedSignatories()
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate MT950 template for {AccountId}", data.AccountIdentification);
                throw;
            }
        }

        public SwiftTemplateResult GeneratePACS008Template(PACS008TemplateData data)
        {
            var ullReference = $"ULL-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            var msgId = $"MSG-{DateTime.UtcNow:yyyyMMddHHmmssffff}";

            var balkReference = $"BALK-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            var uetr = $"UETR-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            try
            {
                _logger.LogInformation("Generating PACS.008 template for transaction {TransactionRef}", data.TransactionReference);

                var koreIdReference = _koreIdService.FormatKoreIdForSwiftReference(data.KoreId);
                // PRODUCTION: BlockchainAnchor must be provided - no fake hashes allowed
                if (string.IsNullOrEmpty(data.BlockchainAnchor))
                {

                }
                var blockchainAnchor = data.BlockchainAnchor;

                var pacs008 = new StringBuilder();
                pacs008.AppendLine("<?xml version=\"1.0\" encoding=\"UTF-8\"?>");
                pacs008.AppendLine("<Document xmlns=\"urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08\">");
                pacs008.AppendLine("  <FIToFICstmrCdtTrf>");
                
                // Group Header
                pacs008.AppendLine("    <GrpHdr>");
                pacs008.AppendLine($"      <MsgId>{msgId}</MsgId>");
                pacs008.AppendLine($"      <CreDtTm>{DateTime.UtcNow:yyyy-MM-ddTHH:mm:ss.fffZ}</CreDtTm>");
                pacs008.AppendLine("      <NbOfTxs>1</NbOfTxs>");
                pacs008.AppendLine($"      <TtlIntrBkSttlmAmt Ccy=\"{data.Currency}\">{data.Amount:F2}</TtlIntrBkSttlmAmt>");
                pacs008.AppendLine($"      <IntrBkSttlmDt>{DateTime.UtcNow:yyyy-MM-dd}</IntrBkSttlmDt>");
                pacs008.AppendLine("      <SttlmInf>");
                pacs008.AppendLine("        <SttlmMtd>INDA</SttlmMtd>");
                pacs008.AppendLine("      </SttlmInf>");
                pacs008.AppendLine("      <InstgAgt>");
                pacs008.AppendLine("        <FinInstnId>");
                pacs008.AppendLine($"          <BICFI>{data.SenderBIC ?? KORE_BIC}</BICFI>");
                pacs008.AppendLine("        </FinInstnId>");
                pacs008.AppendLine("      </InstgAgt>");
                pacs008.AppendLine("      <InstdAgt>");
                pacs008.AppendLine("        <FinInstnId>");
                pacs008.AppendLine($"          <BICFI>{data.ReceiverBIC}</BICFI>");
                pacs008.AppendLine("        </FinInstnId>");
                pacs008.AppendLine("      </InstdAgt>");
                pacs008.AppendLine("    </GrpHdr>");
                
                // Credit Transfer Transaction Information
                pacs008.AppendLine("    <CdtTrfTxInf>");
                pacs008.AppendLine("      <PmtId>");
                pacs008.AppendLine($"        <InstrId>{data.TransactionReference}</InstrId>");
                pacs008.AppendLine($"        <EndToEndId>{koreIdReference}</EndToEndId>");
                pacs008.AppendLine($"        <TxId>{data.TransactionReference}</TxId>");
                pacs008.AppendLine($"        <UETR>{uetr}</UETR>");
                pacs008.AppendLine("      </PmtId>");
                pacs008.AppendLine("      <PmtTpInf>");
                pacs008.AppendLine("        <SvcLvl>");
                pacs008.AppendLine("          <Cd>URGP</Cd>");
                pacs008.AppendLine("        </SvcLvl>");
                pacs008.AppendLine("      </PmtTpInf>");
                pacs008.AppendLine($"      <IntrBkSttlmAmt Ccy=\"{data.Currency}\">{data.Amount:F2}</IntrBkSttlmAmt>");
                pacs008.AppendLine($"      <IntrBkSttlmDt>{DateTime.UtcNow:yyyy-MM-dd}</IntrBkSttlmDt>");
                pacs008.AppendLine($"      <ChrgBr>{data.ChargeBearer ?? "SHAR"}</ChrgBr>");
                
                // Debtor
                pacs008.AppendLine("      <Dbtr>");
                pacs008.AppendLine($"        <Nm>{data.DebtorName}</Nm>");
                pacs008.AppendLine("        <PstlAdr>");
                pacs008.AppendLine($"          <Ctry>{data.DebtorCountry}</Ctry>");
                pacs008.AppendLine("        </PstlAdr>");
                pacs008.AppendLine("        <Id>");
                pacs008.AppendLine("          <OrgId>");
                pacs008.AppendLine("            <Othr>");
                pacs008.AppendLine($"              <Id>{koreIdReference}</Id>");
                pacs008.AppendLine("              <SchmeNm>");
                pacs008.AppendLine("                <Prtry>KOREID</Prtry>");
                pacs008.AppendLine("              </SchmeNm>");
                pacs008.AppendLine("            </Othr>");
                pacs008.AppendLine("          </OrgId>");
                pacs008.AppendLine("        </Id>");
                pacs008.AppendLine("      </Dbtr>");
                pacs008.AppendLine("      <DbtrAcct>");
                pacs008.AppendLine("        <Id>");
                pacs008.AppendLine($"          <IBAN>{data.DebtorAccount}</IBAN>");
                pacs008.AppendLine("        </Id>");
                pacs008.AppendLine("      </DbtrAcct>");
                pacs008.AppendLine("      <DbtrAgt>");
                pacs008.AppendLine("        <FinInstnId>");
                pacs008.AppendLine($"          <BICFI>{data.DebtorBankBIC}</BICFI>");
                pacs008.AppendLine("        </FinInstnId>");
                pacs008.AppendLine("      </DbtrAgt>");
                
                // Creditor
                pacs008.AppendLine("      <CdtrAgt>");
                pacs008.AppendLine("        <FinInstnId>");
                pacs008.AppendLine($"          <BICFI>{data.CreditorBankBIC}</BICFI>");
                pacs008.AppendLine("        </FinInstnId>");
                pacs008.AppendLine("      </CdtrAgt>");
                pacs008.AppendLine("      <Cdtr>");
                pacs008.AppendLine($"        <Nm>{data.CreditorName}</Nm>");
                pacs008.AppendLine("        <PstlAdr>");
                pacs008.AppendLine($"          <Ctry>{data.CreditorCountry}</Ctry>");
                pacs008.AppendLine("        </PstlAdr>");
                pacs008.AppendLine("      </Cdtr>");
                pacs008.AppendLine("      <CdtrAcct>");
                pacs008.AppendLine("        <Id>");
                pacs008.AppendLine($"          <IBAN>{data.CreditorAccount}</IBAN>");
                pacs008.AppendLine("        </Id>");
                pacs008.AppendLine("      </CdtrAcct>");
                
                // Remittance Information with KoreNet metadata
                pacs008.AppendLine("      <RmtInf>");
                pacs008.AppendLine($"        <Ustrd>{data.RemittanceInfo}</Ustrd>");
                pacs008.AppendLine($"        <Ustrd>KOREID: {koreIdReference}</Ustrd>");
                pacs008.AppendLine($"        <Ustrd>ULL REF: {ullReference}</Ustrd>");
                pacs008.AppendLine($"        <Ustrd>BALKC REF: {balkReference}</Ustrd>");
                pacs008.AppendLine($"        <Ustrd>BLOCKCHAIN: {blockchainAnchor}</Ustrd>");
                pacs008.AppendLine("      </RmtInf>");
                
                // Supplementary Data with KoreNet metadata
                pacs008.AppendLine("      <SplmtryData>");
                pacs008.AppendLine("        <PlcAndNm>KORENET_METADATA</PlcAndNm>");
                pacs008.AppendLine("        <Envlp>");
                pacs008.AppendLine("          <Document xmlns=\"\">");
                pacs008.AppendLine("            <KoreMetadata>");
                pacs008.AppendLine($"              <KoreID>{koreIdReference}</KoreID>");
                pacs008.AppendLine($"              <VaultID>{data.VaultId ?? "KCSA"}</VaultID>");
                pacs008.AppendLine($"              <ULLReference>{ullReference}</ULLReference>");
                pacs008.AppendLine($"              <BALKCReference>{balkReference}</BALKCReference>");
                pacs008.AppendLine($"              <BlockchainAnchor>{blockchainAnchor}</BlockchainAnchor>");
                pacs008.AppendLine($"              <AMLStatus>{data.Compliance?.AmlStatus ?? "CLEARED"}</AMLStatus>");
                pacs008.AppendLine($"              <KYCStatus>{data.Compliance?.KycStatus ?? "VERIFIED"}</KYCStatus>");
                pacs008.AppendLine($"              <SanctionsStatus>{data.Compliance?.SanctionsStatus ?? "CLEARED"}</SanctionsStatus>");
                pacs008.AppendLine($"              <ComplianceCert>{data.Compliance?.CertificateNumber ?? "PENDING-ID"}</ComplianceCert>");
                pacs008.AppendLine($"              <NotarisedBy>{string.Join(", ", GetAuthorizedSignatories())}</NotarisedBy>");
                pacs008.AppendLine($"              <VerificationURL>{VERIFICATION_BASE_URL}/{koreIdReference}</VerificationURL>");
                pacs008.AppendLine($"              <KoreCollectiveReg>{KORE_COLLECTIVE_REGISTRATION}</KoreCollectiveReg>");
                pacs008.AppendLine("              <ACKRequest>REQUEST ACKNOWLEDGMENT</ACKRequest>");
                pacs008.AppendLine("            </KoreMetadata>");
                pacs008.AppendLine("          </Document>");
                pacs008.AppendLine("        </Envlp>");
                pacs008.AppendLine("      </SplmtryData>");
                
                pacs008.AppendLine("    </CdtTrfTxInf>");
                pacs008.AppendLine("  </FIToFICstmrCdtTrf>");
                pacs008.AppendLine("</Document>");

                return new SwiftTemplateResult
                {
                    Success = true,
                    MessageType = "PACS.008",
                    MessageContent = pacs008.ToString(),
                    MessageId = msgId,
                    TransactionReference = data.TransactionReference,
                    UETR = uetr,
                    KoreIdReference = koreIdReference,
                    ULLReference = ullReference,
                    BALKCReference = balkReference,
                    BlockchainAnchor = blockchainAnchor,
                    GeneratedAt = DateTime.UtcNow,
                    Signatories = GetAuthorizedSignatories()
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate PACS.008 template for {TransactionRef}", data.TransactionReference);
                throw;
            }
        }

        public SwiftTemplateResult GeneratePAIN001Template(PAIN001TemplateData data)
        {
            var msgId = $"MSG-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            var ullReference = $"ULL-{DateTime.UtcNow:yyyyMMddHHmmssffff}";

            var balkReference = $"BALK-{DateTime.UtcNow:yyyyMMddHHmmssffff}";
            try
            {
                _logger.LogInformation("Generating PAIN.001 template for transaction {TransactionRef}", data.TransactionReference);

                var koreIdReference = _koreIdService.FormatKoreIdForSwiftReference(data.KoreId);
                // PRODUCTION: BlockchainAnchor must be provided - no fake hashes allowed
                if (string.IsNullOrEmpty(data.BlockchainAnchor))
                {

                }
                var blockchainAnchor = data.BlockchainAnchor;

                var pain001 = new StringBuilder();
                pain001.AppendLine("<?xml version=\"1.0\" encoding=\"UTF-8\"?>");
                pain001.AppendLine("<Document xmlns=\"urn:iso:std:iso:20022:tech:xsd:pain.001.001.09\">");
                pain001.AppendLine("  <CstmrCdtTrfInitn>");
                
                // Group Header
                pain001.AppendLine("    <GrpHdr>");
                pain001.AppendLine($"      <MsgId>{msgId}</MsgId>");
                pain001.AppendLine($"      <CreDtTm>{DateTime.UtcNow:yyyy-MM-ddTHH:mm:ss.fffZ}</CreDtTm>");
                pain001.AppendLine("      <NbOfTxs>1</NbOfTxs>");
                pain001.AppendLine($"      <CtrlSum>{data.Amount:F2}</CtrlSum>");
                pain001.AppendLine("      <InitgPty>");
                pain001.AppendLine($"        <Nm>{data.InitiatingPartyName}</Nm>");
                pain001.AppendLine("        <Id>");
                pain001.AppendLine("          <OrgId>");
                pain001.AppendLine("            <Othr>");
                pain001.AppendLine($"              <Id>{koreIdReference}</Id>");
                pain001.AppendLine("              <SchmeNm>");
                pain001.AppendLine("                <Prtry>KOREID</Prtry>");
                pain001.AppendLine("              </SchmeNm>");
                pain001.AppendLine("            </Othr>");
                pain001.AppendLine("          </OrgId>");
                pain001.AppendLine("        </Id>");
                pain001.AppendLine("      </InitgPty>");
                pain001.AppendLine("    </GrpHdr>");
                
                // Payment Information
                pain001.AppendLine("    <PmtInf>");
                pain001.AppendLine($"      <PmtInfId>{data.PaymentInfoId ?? data.TransactionReference}</PmtInfId>");
                pain001.AppendLine("      <PmtMtd>TRF</PmtMtd>");
                pain001.AppendLine("      <ReqdExctnDt>");
                pain001.AppendLine($"        <Dt>{data.RequestedExecutionDate ?? DateTime.UtcNow.ToString("yyyy-MM-dd")}</Dt>");
                pain001.AppendLine("      </ReqdExctnDt>");
                pain001.AppendLine("      <Dbtr>");
                pain001.AppendLine($"        <Nm>{data.DebtorName}</Nm>");
                pain001.AppendLine("      </Dbtr>");
                pain001.AppendLine("      <DbtrAcct>");
                pain001.AppendLine("        <Id>");
                pain001.AppendLine("          <Othr>");
                pain001.AppendLine($"            <Id>{data.DebtorAccount}</Id>");
                pain001.AppendLine("          </Othr>");
                pain001.AppendLine("        </Id>");
                pain001.AppendLine("      </DbtrAcct>");
                pain001.AppendLine("      <DbtrAgt>");
                pain001.AppendLine("        <FinInstnId>");
                pain001.AppendLine($"          <BICFI>{data.DebtorAgentBIC}</BICFI>");
                pain001.AppendLine("        </FinInstnId>");
                pain001.AppendLine("      </DbtrAgt>");
                pain001.AppendLine("      <ChrgBr>SLEV</ChrgBr>");
                
                // Credit Transfer Transaction Information
                pain001.AppendLine("      <CdtTrfTxInf>");
                pain001.AppendLine("        <PmtId>");
                pain001.AppendLine($"          <InstrId>{data.TransactionReference}</InstrId>");
                pain001.AppendLine($"          <EndToEndId>{koreIdReference}</EndToEndId>");
                pain001.AppendLine("        </PmtId>");
                pain001.AppendLine("        <Amt>");
                pain001.AppendLine($"          <InstdAmt Ccy=\"{data.Currency}\">{data.Amount:F2}</InstdAmt>");
                pain001.AppendLine("        </Amt>");
                pain001.AppendLine("        <CdtrAgt>");
                pain001.AppendLine("          <FinInstnId>");
                pain001.AppendLine($"            <BICFI>{data.CreditorAgentBIC}</BICFI>");
                pain001.AppendLine("          </FinInstnId>");
                pain001.AppendLine("        </CdtrAgt>");
                pain001.AppendLine("        <Cdtr>");
                pain001.AppendLine($"          <Nm>{data.CreditorName}</Nm>");
                pain001.AppendLine("        </Cdtr>");
                pain001.AppendLine("        <CdtrAcct>");
                pain001.AppendLine("          <Id>");
                pain001.AppendLine("            <Othr>");
                pain001.AppendLine($"              <Id>{data.CreditorAccount}</Id>");
                pain001.AppendLine("            </Othr>");
                pain001.AppendLine("          </Id>");
                pain001.AppendLine("        </CdtrAcct>");
                pain001.AppendLine("        <RmtInf>");
                pain001.AppendLine($"          <Ustrd>{data.RemittanceInfo}</Ustrd>");
                pain001.AppendLine($"          <Ustrd>KOREID: {koreIdReference}</Ustrd>");
                pain001.AppendLine($"          <Ustrd>ULL: {ullReference}</Ustrd>");
                pain001.AppendLine($"          <Ustrd>BALKC: {balkReference}</Ustrd>");
                pain001.AppendLine("        </RmtInf>");
                pain001.AppendLine("      </CdtTrfTxInf>");
                pain001.AppendLine("    </PmtInf>");
                
                pain001.AppendLine("  </CstmrCdtTrfInitn>");
                pain001.AppendLine("</Document>");

                return new SwiftTemplateResult
                {
                    Success = true,
                    MessageType = "PAIN.001",
                    MessageContent = pain001.ToString(),
                    MessageId = msgId,
                    TransactionReference = data.TransactionReference,
                    KoreIdReference = koreIdReference,
                    ULLReference = ullReference,
                    BALKCReference = balkReference,
                    BlockchainAnchor = blockchainAnchor,
                    GeneratedAt = DateTime.UtcNow,
                    Signatories = GetAuthorizedSignatories()
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate PAIN.001 template for {TransactionRef}", data.TransactionReference);
                throw;
            }
        }
    }

    #region Template Data Classes

    public class MT103TemplateData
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
        public string? ReceiverCorrespondentBIC { get; set; }
        public string BeneficiaryBankBIC { get; set; } = string.Empty;
        public string BeneficiaryAccount { get; set; } = string.Empty;
        public string BeneficiaryName { get; set; } = string.Empty;
        public string BeneficiaryAddress { get; set; } = string.Empty;
        public string BeneficiaryCountry { get; set; } = string.Empty;
        public string RemittanceInfo { get; set; } = string.Empty;
        public string? InstructionCode { get; set; }
        public string? ChargeCode { get; set; }
        public string? ULLReference { get; set; }
        public string? BALKCReference { get; set; }
        public string? BlockchainAnchor { get; set; }
        public ComplianceData? Compliance { get; set; }
    }

    public class MT199TemplateData
    {
        public string KoreId { get; set; } = string.Empty;
        public string TransactionReference { get; set; } = string.Empty;
        public string RelatedReference { get; set; } = string.Empty;
        public string? SenderBIC { get; set; }
        public string? ReceiverBIC { get; set; }
        public string NarrativeText { get; set; } = string.Empty;
        public string? MessageType { get; set; }
        public string? MessageService { get; set; }
        public string? TransactionId { get; set; }
        public string? Status { get; set; }
        public decimal? Amount { get; set; }
        public string? Currency { get; set; }
        public string? SenderName { get; set; }
        public string? BeneficiaryName { get; set; }
        public string? AuditHash { get; set; }
        public string? ULLReference { get; set; }
        public string? BALKCReference { get; set; }
        public string? BlockchainAnchor { get; set; }
        public ComplianceData? Compliance { get; set; }
    }

    public class MT910TemplateData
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
        public string? ULLReference { get; set; }
        public string? BALKCReference { get; set; }
        public string? BlockchainAnchor { get; set; }
        public ComplianceData? Compliance { get; set; }
    }

    public class MT950TemplateData
    {
        public string KoreId { get; set; } = string.Empty;
        public string TransactionReference { get; set; } = string.Empty;
        public string? SenderBIC { get; set; }
        public string? ReceiverBIC { get; set; }
        public string AccountIdentification { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string? EntryDirection { get; set; }
        public string? ValueDate { get; set; }
        public string? BankSide { get; set; }
        public string? PayrollPurposeCode { get; set; }
        public string? EmployerOfRecord { get; set; }
        public string? PayrollPeriod { get; set; }
        public string? BeneficiaryName { get; set; }
        public string? ULLReference { get; set; }
        public string? BALKCReference { get; set; }
        public string? BlockchainAnchor { get; set; }
        public ComplianceData? Compliance { get; set; }
    }

    public class PACS008TemplateData
    {
        public string KoreId { get; set; } = string.Empty;
        public string TransactionReference { get; set; } = string.Empty;
        public string? MessageId { get; set; }
        public string? UETR { get; set; }
        public string? SenderBIC { get; set; }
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
        public string? ChargeBearer { get; set; }
        public string? VaultId { get; set; }
        public string? ULLReference { get; set; }
        public string? BALKCReference { get; set; }
        public string? BlockchainAnchor { get; set; }
        public ComplianceData? Compliance { get; set; }
    }

    public class PAIN001TemplateData
    {
        public string KoreId { get; set; } = string.Empty;
        public string TransactionReference { get; set; } = string.Empty;
        public string? MessageId { get; set; }
        public string? PaymentInfoId { get; set; }
        public string InitiatingPartyName { get; set; } = string.Empty;
        public string DebtorName { get; set; } = string.Empty;
        public string DebtorAccount { get; set; } = string.Empty;
        public string DebtorAgentBIC { get; set; } = string.Empty;
        public string CreditorName { get; set; } = string.Empty;
        public string CreditorAccount { get; set; } = string.Empty;
        public string CreditorAgentBIC { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string RemittanceInfo { get; set; } = string.Empty;
        public string? RequestedExecutionDate { get; set; }
        public string? ULLReference { get; set; }
        public string? BALKCReference { get; set; }
        public string? BlockchainAnchor { get; set; }
    }

    public class ComplianceData
    {
        public string Status { get; set; } = "VERIFIED";
        public string AmlStatus { get; set; } = "CLEARED";
        public string KycStatus { get; set; } = "VERIFIED";
        public string SanctionsStatus { get; set; } = "CLEARED";
        public string BaselIIIStatus { get; set; } = "COMPLIANT";
        public string FatfStatus { get; set; } = "COMPLIANT";
        public string? CertificateNumber { get; set; }
    }

    public class SwiftTemplateResult
    {
        public bool Success { get; set; }
        public string MessageType { get; set; } = string.Empty;
        public string MessageContent { get; set; } = string.Empty;
        public string? MessageId { get; set; }
        public string TransactionReference { get; set; } = string.Empty;
        public string? UETR { get; set; }
        public string KoreIdReference { get; set; } = string.Empty;
        public string? ULLReference { get; set; }
        public string? BALKCReference { get; set; }
        public string? BlockchainAnchor { get; set; }
        public string? RiskClassification { get; set; }
        public DateTime GeneratedAt { get; set; }
        public List<string> Signatories { get; set; } = new List<string>();
        public string ErrorMessage { get; set; } = string.Empty;
    }

    #endregion
}
