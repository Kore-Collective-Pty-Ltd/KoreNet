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
    }

    public class SwiftMessageService : ISwiftMessageService
    {
        private readonly ILogger<SwiftMessageService> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IKoreIdService _koreIdService;
        private readonly FabricDbContext _dbContext;

        public SwiftMessageService(
            ILogger<SwiftMessageService> logger,
            IAuditTrail auditTrail,
            IKoreIdService koreIdService,
            FabricDbContext dbContext)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _koreIdService = koreIdService;
            _dbContext = dbContext;
        }

        public async Task<MT199Response> ProcessMT199Async(MT199Request request)
        {
            try
            {
                var transactionId = _koreIdService.GenerateTransactionKoreId();
                
                var stagedTransaction = new StagedTransactionEntity
                {
                    Id = Guid.NewGuid(),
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
    }
}
