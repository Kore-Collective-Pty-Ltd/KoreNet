using System.Collections.Concurrent;
using System.Security.Cryptography;
using System.Text;
using Common.Fabric.Audit;
using Common.Fabric.Logging;
using GBCC.TransactionFlow.Enums;
using GBCC.TransactionFlow.Models;
using Microsoft.Extensions.Logging;

namespace GBCC.TransactionFlow.Services;

/// <summary>
/// L1 - INGESTION / SIGNAL ADAPTER
/// Receives incoming transactions from MT103/202/910, PACS.008, Wise JSON, Vault JSON, KorePulse logs.
/// Validates payload structure, assigns KoreID if missing, queues for L2 orchestration.
/// </summary>
public interface IL1IngestionService
{
    Task<GbccPipelineResult> IngestAsync(IngestTransactionRequest request, CancellationToken ct = default);
    Task<GbccTransaction?> GetTransactionAsync(string transactionId, CancellationToken ct = default);
    Task<List<GbccTransaction>> GetQueuedTransactionsAsync(int limit = 100, CancellationToken ct = default);
    Task<int> GetQueueDepthAsync(CancellationToken ct = default);
}

public class L1IngestionService : IL1IngestionService
{
    private readonly ILogger<L1IngestionService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly ConcurrentDictionary<string, GbccTransaction> _transactions = new();
    private readonly ConcurrentQueue<string> _ingestionQueue = new();

    private static readonly HashSet<string> SupportedMessageTypes = new(StringComparer.OrdinalIgnoreCase)
    {
        "MT103", "MT202", "MT910", "PACS.008", "WISE_JSON", "VAULT_JSON", "KOREPULSE_LOG", "ISO20022"
    };

    public L1IngestionService(
        ILogger<L1IngestionService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
    }

    public async Task<GbccPipelineResult> IngestAsync(IngestTransactionRequest request, CancellationToken ct = default)
    {
        _logger.LogInformation("L1-INGESTION: Receiving transaction {TransactionId} via {MessageType}",
            request.TransactionId, request.MessageType);

        // Validate required fields
        if (string.IsNullOrEmpty(request.TransactionId))
        {
            return new GbccPipelineResult
            {
                Success = false,
                Layer = "L1-INGESTION",
                ErrorCode = "MISSING_TX_ID",
                ErrorMessage = "TransactionId is required"
            };
        }

        if (request.Amount <= 0)
        {
            return new GbccPipelineResult
            {
                Success = false,
                TransactionId = request.TransactionId,
                Layer = "L1-INGESTION",
                ErrorCode = "INVALID_AMOUNT",
                ErrorMessage = "Amount must be greater than zero"
            };
        }

        // Validate message type if provided
        if (!string.IsNullOrEmpty(request.MessageType) && !SupportedMessageTypes.Contains(request.MessageType))
        {
            _logger.LogWarning("L1-INGESTION: Unsupported message type {MessageType} for {TransactionId}",
                request.MessageType, request.TransactionId);
        }

        // Check for duplicate ingestion
        if (_transactions.ContainsKey(request.TransactionId))
        {
            return new GbccPipelineResult
            {
                Success = false,
                TransactionId = request.TransactionId,
                Layer = "L1-INGESTION",
                ErrorCode = "DUPLICATE_TX",
                ErrorMessage = $"Transaction {request.TransactionId} already ingested"
            };
        }

        // Assign KoreId if not provided
        var koreId = string.IsNullOrEmpty(request.KoreId)
            ? GenerateKoreId()
            : request.KoreId;

        // Create GBCC transaction
        var transaction = new GbccTransaction
        {
            TransactionId = request.TransactionId,
            KoreId = koreId,
            Uetr = request.Uetr,
            Pid = request.Pid,
            Ssi = request.Ssi,
            VaultId = request.VaultId,
            EscrowAddress = request.EscrowAddress,
            UllRid = request.UllRid,
            CurrentState = TransactionState.INIT,
            Amount = request.Amount,
            Currency = request.Currency,
            SenderBankCode = request.SenderBankCode,
            SenderBankBic = request.SenderBankBic,
            SenderAccountNumber = request.SenderAccountNumber,
            SenderAccountName = request.SenderAccountName,
            ReceiverBankCode = request.ReceiverBankCode,
            ReceiverBankBic = request.ReceiverBankBic,
            ReceiverAccountNumber = request.ReceiverAccountNumber,
            ReceiverAccountName = request.ReceiverAccountName,
            Corridor = request.Corridor,
            RailType = request.RailType,
            CreatedAt = DateTime.UtcNow,
            Metadata = request.Metadata ?? new Dictionary<string, string>()
        };

        // Record initial state transition
        var initialTransition = new GbccStateTransition
        {
            TransitionId = GenerateId("ST"),
            TransactionId = request.TransactionId,
            FromState = TransactionState.INIT,
            ToState = TransactionState.INIT,
            Trigger = "L1_INGESTION",
            Evidence = $"Ingested via {request.MessageType}",
            TransitionHash = ComputeHash($"{request.TransactionId}|INIT|{DateTime.UtcNow:O}"),
            TransitionedAt = DateTime.UtcNow,
            TransitionedBy = "L1-IngestionService"
        };
        transaction.StateTransitions.Add(initialTransition);

        // Store and queue
        _transactions[request.TransactionId] = transaction;
        _ingestionQueue.Enqueue(request.TransactionId);

        await _auditTrail.LogAsync("GBCC.L1.Ingest", new
        {
            request.TransactionId,
            koreId,
            request.Amount,
            request.Currency,
            request.MessageType,
            timestamp = DateTime.UtcNow
        });

        _logger.LogInformation(
            "L1-INGESTION: Transaction {TransactionId} (KoreId: {KoreId}) queued. Queue depth: {QueueDepth}",
            request.TransactionId, koreId, _ingestionQueue.Count);

        return new GbccPipelineResult
        {
            Success = true,
            TransactionId = request.TransactionId,
            CurrentState = TransactionState.INIT,
            Layer = "L1-INGESTION",
            Message = $"Transaction ingested and queued. KoreId: {koreId}",
            Details = new Dictionary<string, string>
            {
                ["koreId"] = koreId,
                ["queueDepth"] = _ingestionQueue.Count.ToString(),
                ["messageType"] = request.MessageType
            }
        };
    }

    public Task<GbccTransaction?> GetTransactionAsync(string transactionId, CancellationToken ct = default)
    {
        _transactions.TryGetValue(transactionId, out var tx);
        return Task.FromResult(tx);
    }

    public Task<List<GbccTransaction>> GetQueuedTransactionsAsync(int limit = 100, CancellationToken ct = default)
    {
        var queued = _transactions.Values
            .Where(t => t.CurrentState == TransactionState.INIT)
            .OrderBy(t => t.CreatedAt)
            .Take(limit)
            .ToList();
        return Task.FromResult(queued);
    }

    public Task<int> GetQueueDepthAsync(CancellationToken ct = default)
    {
        return Task.FromResult(_ingestionQueue.Count);
    }

    private static string GenerateKoreId()
    {
        var bytes = RandomNumberGenerator.GetBytes(8);
        return $"KORE-{DateTime.UtcNow:yyyyMMdd}-{Convert.ToHexString(bytes).ToUpper()[..12]}";
    }

    private static string GenerateId(string prefix)
    {
        var bytes = RandomNumberGenerator.GetBytes(6);
        return $"{prefix}-{DateTime.UtcNow:yyyyMMddHHmmss}-{Convert.ToHexString(bytes).ToUpper()}";
    }

    private static string ComputeHash(string data)
    {
        var bytes = SHA256.HashData(Encoding.UTF8.GetBytes(data));
        return Convert.ToHexString(bytes).ToLowerInvariant();
    }
}
