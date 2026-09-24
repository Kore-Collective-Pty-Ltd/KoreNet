using KoreNet.Bankserv.SA.Core.Entities;
using KoreNet.Bankserv.SA.Core.Enums;
using KoreNet.Bankserv.SA.Core.Interfaces;
using KoreNet.Bankserv.SA.Core.ValueObjects;
using Microsoft.Extensions.Logging;

namespace KoreNet.Bankserv.SA.Application.Services;

public interface IBankservIngestService
{
    Task<BankservFile> IngestFileAsync(Guid tenantId, string fileName, string checksum,
        BankservFileType fileType, long fileSizeBytes, string evidenceJson, string actor, CancellationToken ct = default);
    Task<BankservReturn> RecordReturnAsync(Guid tenantId, string reasonCode, string payloadJson,
        Guid? itemId, Guid? transactionId, string actor, CancellationToken ct = default);
    Task<BankservSettlementConfirmation> RecordSettlementAsync(Guid tenantId, Guid transactionId,
        DateTime settlementTs, string payloadJson, string? settlementRef, string actor, CancellationToken ct = default);
}

public sealed class BankservIngestService : IBankservIngestService
{
    private readonly IBankservFileRepository _fileRepo;
    private readonly IBankservReturnRepository _returnRepo;
    private readonly IBankservSettlementRepository _settlementRepo;
    private readonly ILogger<BankservIngestService> _logger;

    public BankservIngestService(
        IBankservFileRepository fileRepo, IBankservReturnRepository returnRepo,
        IBankservSettlementRepository settlementRepo, ILogger<BankservIngestService> logger)
    {
        _fileRepo = fileRepo;
        _returnRepo = returnRepo;
        _settlementRepo = settlementRepo;
        _logger = logger;
    }

    public async Task<BankservFile> IngestFileAsync(Guid tenantId, string fileName, string checksum,
        BankservFileType fileType, long fileSizeBytes, string evidenceJson, string actor, CancellationToken ct = default)
    {
        var existing = await _fileRepo.GetByChecksumAsync(checksum, ct);
        if (existing is not null)
        {
            _logger.LogWarning("Duplicate file detected: checksum={Checksum}, marking as duplicate", checksum);
            existing.MarkDuplicate(actor);
            await _fileRepo.UpdateAsync(existing, ct);
            return existing;
        }

        var file = BankservFile.Create(tenantId, fileName, checksum, fileType, fileSizeBytes, evidenceJson, actor);
        await _fileRepo.AddAsync(file, ct);
        _logger.LogInformation("Bankserv file ingested: {FileName}, type={FileType}", fileName, fileType);
        return file;
    }

    public async Task<BankservReturn> RecordReturnAsync(Guid tenantId, string reasonCode, string payloadJson,
        Guid? itemId, Guid? transactionId, string actor, CancellationToken ct = default)
    {
        var (description, category) = BankservReturnCodeMapping.Resolve(reasonCode);
        var ret = BankservReturn.Create(tenantId, reasonCode, description, category, payloadJson, itemId, transactionId, actor);
        await _returnRepo.AddAsync(ret, ct);
        _logger.LogInformation("Bankserv return recorded: code={Code}, category={Category}", reasonCode, category);
        return ret;
    }

    public async Task<BankservSettlementConfirmation> RecordSettlementAsync(Guid tenantId, Guid transactionId,
        DateTime settlementTs, string payloadJson, string? settlementRef, string actor, CancellationToken ct = default)
    {
        var existing = await _settlementRepo.GetByTransactionIdAsync(transactionId, ct);
        if (existing is not null)
        {
            _logger.LogWarning("Settlement confirmation already exists for txn {TxnId}, idempotent skip", transactionId);
            return existing;
        }

        var conf = BankservSettlementConfirmation.Create(tenantId, transactionId, settlementTs, payloadJson, settlementRef, actor);
        await _settlementRepo.AddAsync(conf, ct);
        _logger.LogInformation("Settlement confirmation recorded for txn {TxnId}", transactionId);
        return conf;
    }
}
