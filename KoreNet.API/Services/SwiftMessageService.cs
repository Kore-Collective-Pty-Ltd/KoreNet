using System.Text;
using KoreNet.API.Models;
using Common.Fabric.Audit;
using Common.Fabric.Services;
using Fabric.Data.Data;
using Fabric.Data.Data.Models;
using Fabric.Data.Entities;

namespace KoreNet.API.Services
{
    public interface ISwiftMessageService
    {
        Task<MT199Response> ProcessMT199Async(MT199Request request);
        Task<string> GenerateMT103MessageAsync(BankPaymentInstruction instruction, string koreId, CancellationToken ct = default);
        Task<string> GeneratePACS008MessageAsync(BankPaymentInstruction instruction, string koreId, CancellationToken ct = default);
        Task<bool> ValidateSwiftMessageAsync(string message, CancellationToken ct = default);
    }

    public class SwiftMessageService : ISwiftMessageService
    {
        private readonly ILogger<SwiftMessageService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly FabricDbContext _dbContext;
        private readonly IKoreIdService _koreIdService;

        public SwiftMessageService(
            ILogger<SwiftMessageService> logger,
            IAuditTrail auditTrail,
            FabricDbContext dbContext,
            IKoreIdService koreIdService)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _dbContext = dbContext;
            _koreIdService = koreIdService;
        }

        public async Task<MT199Response> ProcessMT199Async(MT199Request request)
        {
            try
            {
                // PRODUCTION: ID generation requires real KoreID service integration
                _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
                throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");
                
                var stagedTransaction = new StagedTransactionEntity
                {
                    Id = Guid.Empty,
                    VaultId = "SWIFT-MT199-MESSAGES",
                    Type = "MT199",
                    Amount = 0,
                    Currency = "USD",
                    State = StagedTransactionState.Committed,
                    PreparedAt = DateTimeOffset.UtcNow,
                    PreparedBy = "KoreNet.API.SwiftController",
                    MetadataJson = System.Text.Json.JsonSerializer.Serialize(new
                    {
                        transactionId,
                        messageId = request.MessageId,
                        relatedReference = request.RelatedReference,
                        senderBic = request.SenderBic,
                        receiverBic = request.ReceiverBic,
                        narrative = request.Narrative,
                        authorizedOfficers = request.AuthorizedOfficers,
                        digitalStamp = request.DigitalStamp,
                        processedAt = DateTime.UtcNow
                    })
                };

                _dbContext.StagedTransactions.Add(stagedTransaction);
                await _dbContext.SaveChangesAsync();

                await _auditTrail.LogAsync("MT199Processing", new
                {
                    messageId = request.MessageId,
                    transactionId,
                    senderBic = request.SenderBic,
                    receiverBic = request.ReceiverBic,
                    relatedReference = request.RelatedReference,
                    narrative = string.Join(" | ", request.Narrative),
                    authorizedOfficers = request.AuthorizedOfficers,
                    status = "COMMITTED"
                });

                _logger.LogInformation(
                    "MT199 message processed successfully. MessageId={MessageId}, TransactionId={TransactionId}",
                    request.MessageId, transactionId);

                return new MT199Response
                {
                    Success = true,
                    MessageId = request.MessageId,
                    TransactionId = transactionId,
                    Status = "COMMITTED",
                    Message = "MT199 message processed and stored successfully"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error processing MT199 message: {MessageId}", request.MessageId);
                return new MT199Response
                {
                    Success = false,
                    MessageId = request.MessageId,
                    Status = "FAILED",
                    Message = $"Error processing MT199: {ex.Message}"
                };
            }
        }

        public async Task<string> GenerateMT103MessageAsync(
            BankPaymentInstruction instruction, 
            string koreId, 
            CancellationToken ct = default)
        {
            _logger.LogInformation("Generating MT103 message for UETR: {Uetr}, KoreID: {KoreId}", 
                instruction.Uetr, koreId);

            var valueDate = DateTime.Parse(instruction.ValueDate);
            var formattedAmount = instruction.Amount.ToString("F2").Replace(".", ",");

            var mt103 = new StringBuilder();
            mt103.AppendLine("{1:F01KORENETVXXX0000000000}");
            mt103.AppendLine("{2:I103CHASUS33XXXXN}");
            mt103.AppendLine("{3:");
            mt103.AppendLine($"{{108:{instruction.Uetr}}}");
            mt103.AppendLine("}");
            mt103.AppendLine("{4:");
            mt103.AppendLine($":20:PAY-{valueDate:yyyyMMdd}-{koreId.Substring(0, 8)}");
            mt103.AppendLine(":23B:CRED");
            mt103.AppendLine($":32A:{valueDate:yyMMdd}{instruction.Currency}{formattedAmount}");
            mt103.AppendLine(":50K:/KoreNet INF-01-SOV Vault Custody");
            mt103.AppendLine("KoreNet Primary Settlement Node");
            mt103.AppendLine(":52A:KORENETVXXX");
            mt103.AppendLine($":57A:{instruction.Beneficiary.SwiftCode}");
            mt103.AppendLine($":59:/{instruction.Beneficiary.AccountNumber}");
            mt103.AppendLine(instruction.Beneficiary.AccountName);
            mt103.AppendLine($":70:{instruction.Purpose}");
            mt103.AppendLine($"KoreID: {koreId}");
            mt103.AppendLine(":71A:OUR");
            mt103.AppendLine(":72:/ACK/REQUEST ACKNOWLEDGMENT");
            mt103.AppendLine("-}");

            var message = mt103.ToString();

            await _auditTrail.LogAsync("MT103Generated", new
            {
                uetr = instruction.Uetr,
                koreId,
                beneficiary = instruction.Beneficiary.AccountName,
                amount = instruction.Amount,
                currency = instruction.Currency,
                timestamp = DateTime.UtcNow
            });

            _logger.LogInformation("MT103 message generated successfully for UETR: {Uetr}", instruction.Uetr);

            return message;
        }

        public async Task<string> GeneratePACS008MessageAsync(
            BankPaymentInstruction instruction, 
            string koreId, 
            CancellationToken ct = default)
        {
            _logger.LogInformation("Generating PACS.008 message for UETR: {Uetr}, KoreID: {KoreId}", 
                instruction.Uetr, koreId);

            var valueDate = DateTime.Parse(instruction.ValueDate);
            // PRODUCTION: ID generation requires real KoreID service integration
            _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
            throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

            var pacs008 = $@"<?xml version=""1.0"" encoding=""UTF-8""?>
<Document xmlns=""urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08"">
  <FIToFICstmrCdtTrf>
    <GrpHdr>
      <MsgId>{messageId}</MsgId>
      <CreDtTm>{DateTime.UtcNow:yyyy-MM-ddTHH:mm:ss}</CreDtTm>
      <NbOfTxs>1</NbOfTxs>
      <TtlIntrBkSttlmAmt Ccy=""{instruction.Currency}"">{instruction.Amount:F2}</TtlIntrBkSttlmAmt>
      <IntrBkSttlmDt>{valueDate:yyyy-MM-dd}</IntrBkSttlmDt>
      <SttlmInf>
        <SttlmMtd>INDA</SttlmMtd>
      </SttlmInf>
    </GrpHdr>
    <CdtTrfTxInf>
      <PmtId>
        <InstrId>{koreId}</InstrId>
        <EndToEndId>{instruction.Uetr}</EndToEndId>
        <TxId>{instruction.Uetr}</TxId>
        <UETR>{instruction.Uetr}</UETR>
      </PmtId>
      <IntrBkSttlmAmt Ccy=""{instruction.Currency}"">{instruction.Amount:F2}</IntrBkSttlmAmt>
      <IntrBkSttlmDt>{valueDate:yyyy-MM-dd}</IntrBkSttlmDt>
      <ChrgBr>DEBT</ChrgBr>
      <Dbtr>
        <Nm>KoreNet Primary Settlement Node</Nm>
        <PstlAdr>
          <Ctry>ZA</Ctry>
        </PstlAdr>
      </Dbtr>
      <DbtrAcct>
        <Id>
          <Othr>
            <Id>KoreNet-INF-01-SOV</Id>
          </Othr>
        </Id>
      </DbtrAcct>
      <DbtrAgt>
        <FinInstnId>
          <BICFI>KORENETVXXX</BICFI>
        </FinInstnId>
      </DbtrAgt>
      <CdtrAgt>
        <FinInstnId>
          <BICFI>{instruction.Beneficiary.SwiftCode}</BICFI>
        </FinInstnId>
      </CdtrAgt>
      <Cdtr>
        <Nm>{instruction.Beneficiary.AccountName}</Nm>
      </Cdtr>
      <CdtrAcct>
        <Id>
          <Othr>
            <Id>{instruction.Beneficiary.AccountNumber}</Id>
          </Othr>
        </Id>
      </CdtrAcct>
      <RmtInf>
        <Ustrd>{instruction.Purpose} | KoreID: {koreId}</Ustrd>
      </RmtInf>
    </CdtTrfTxInf>
  </FIToFICstmrCdtTrf>
</Document>";

            await _auditTrail.LogAsync("PACS008Generated", new
            {
                uetr = instruction.Uetr,
                koreId,
                messageId,
                beneficiary = instruction.Beneficiary.AccountName,
                amount = instruction.Amount,
                currency = instruction.Currency,
                timestamp = DateTime.UtcNow
            });

            _logger.LogInformation("PACS.008 message generated successfully for UETR: {Uetr}", instruction.Uetr);

            return pacs008;
        }

        public async Task<bool> ValidateSwiftMessageAsync(string message, CancellationToken ct = default)
        {
            _logger.LogInformation("Validating SWIFT message");

            if (string.IsNullOrEmpty(message))
            {
                return false;
            }

            var hasBlock1 = message.Contains("{1:");
            var hasBlock2 = message.Contains("{2:");
            var hasBlock3 = message.Contains("{3:");
            var hasBlock4 = message.Contains("{4:");
            var hasUetr = message.Contains("{108:");
            var hasKoreId = message.Contains("KoreID:");

            var isValid = hasBlock1 && hasBlock2 && hasBlock3 && hasBlock4 && hasUetr && hasKoreId;

            await _auditTrail.LogAsync("SwiftMessageValidated", new
            {
                isValid,
                hasBlock1,
                hasBlock2,
                hasBlock3,
                hasBlock4,
                hasUetr,
                hasKoreId,
                timestamp = DateTime.UtcNow
            });

            return isValid;
        }
    }
}
