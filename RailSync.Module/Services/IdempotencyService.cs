using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Microsoft.Extensions.Logging;
using RailSync.Module.Entities;

namespace RailSync.Module.Services
{
    /// <summary>
    /// Idempotency Service - Bulletproof deduplication with deterministic key generation.
    /// Implements idempotency key strategy per source/type as specified in the Rail Sync specification.
    /// On collision: treat as duplicate, attach as additional evidence (do not re-trigger effects).
    /// </summary>
    public interface IIdempotencyService
    {
        /// <summary>Generate deterministic idempotency key for an external event</summary>
        string GenerateIdempotencyKey(string source, string eventType, Dictionary<string, object?> keyComponents);

        /// <summary>Check if an idempotency key already exists</summary>
        Task<IdempotencyCheckResult> CheckIdempotencyAsync(string idempotencyKey, CancellationToken cancellationToken = default);

        /// <summary>Register a new idempotency key</summary>
        Task<IdempotencyKeyEntity> RegisterKeyAsync(
            string idempotencyKey,
            string source,
            string eventType,
            Guid eventId,
            string payloadHash,
            Dictionary<string, object?>? keyComponents = null,
            CancellationToken cancellationToken = default);

        /// <summary>Record a duplicate occurrence of an existing key</summary>
        Task<IdempotencyKeyEntity> RecordDuplicateAsync(
            string idempotencyKey,
            Guid duplicateEventId,
            CancellationToken cancellationToken = default);

        /// <summary>Mark an idempotency key as processed</summary>
        Task MarkProcessedAsync(
            string idempotencyKey,
            string processingResult,
            Guid? paymentId = null,
            CancellationToken cancellationToken = default);

        /// <summary>Generate idempotency key for SWIFT messages</summary>
        string GenerateSwiftIdempotencyKey(
            Guid? uetr,
            string messageType,
            string senderBic,
            string receiverBic,
            decimal amount,
            string currency,
            DateTime valueDate);

        /// <summary>Generate idempotency key for statement lines</summary>
        string GenerateStatementIdempotencyKey(
            string statementId,
            string accountNumber,
            int lineIndex,
            decimal amount,
            string currency,
            DateTime valueDate);

        /// <summary>Generate idempotency key for Fedwire/CHIPS</summary>
        string GenerateFedwireChipsIdempotencyKey(
            string transactionReference,
            decimal amount,
            string currency,
            string senderRouting,
            string receiverRouting);

        /// <summary>Generate idempotency key for internal events</summary>
        string GenerateInternalIdempotencyKey(string systemEventId);

        /// <summary>Compute SHA256 hash of payload</summary>
        string ComputePayloadHash(string payload);
    }

    /// <summary>Result of idempotency check</summary>
    public class IdempotencyCheckResult
    {
        public bool IsDuplicate { get; set; }
        public IdempotencyKeyEntity? ExistingKey { get; set; }
        public int OccurrenceCount { get; set; }
        public DateTime? FirstSeenAt { get; set; }
    }

    /// <summary>Implementation of IIdempotencyService</summary>
    public class IdempotencyService : IIdempotencyService
    {
        private readonly IIdempotencyKeyRepository _repository;
        private readonly ILogger<IdempotencyService> _logger;

        public IdempotencyService(
            IIdempotencyKeyRepository repository,
            ILogger<IdempotencyService> logger)
        {
            _repository = repository;
            _logger = logger;
        }

        public string GenerateIdempotencyKey(string source, string eventType, Dictionary<string, object?> keyComponents)
        {
            var sortedComponents = keyComponents
                .Where(kv => kv.Value != null)
                .OrderBy(kv => kv.Key)
                .Select(kv => $"{kv.Key}={NormalizeValue(kv.Value)}")
                .ToList();

            var keyString = $"{source}|{eventType}|{string.Join("|", sortedComponents)}";
            return ComputeHash(keyString);
        }

        public async Task<IdempotencyCheckResult> CheckIdempotencyAsync(
            string idempotencyKey,
            CancellationToken cancellationToken = default)
        {
            var existingKey = await _repository.GetByKeyAsync(idempotencyKey, cancellationToken);

            if (existingKey == null)
            {
                return new IdempotencyCheckResult
                {
                    IsDuplicate = false,
                    ExistingKey = null,
                    OccurrenceCount = 0,
                    FirstSeenAt = null
                };
            }

            _logger.LogInformation(
                "Duplicate detected for idempotency key {IdempotencyKey}, occurrence count: {Count}",
                idempotencyKey,
                existingKey.OccurrenceCount);

            return new IdempotencyCheckResult
            {
                IsDuplicate = true,
                ExistingKey = existingKey,
                OccurrenceCount = existingKey.OccurrenceCount,
                FirstSeenAt = existingKey.FirstSeenAt
            };
        }

        public async Task<IdempotencyKeyEntity> RegisterKeyAsync(
            string idempotencyKey,
            string source,
            string eventType,
            Guid eventId,
            string payloadHash,
            Dictionary<string, object?>? keyComponents = null,
            CancellationToken cancellationToken = default)
        {
            var now = DateTime.UtcNow;
            var entity = new IdempotencyKeyEntity
            {
                Id = new Guid(RandomNumberGenerator.GetBytes(16)),
                IdempotencyKey = idempotencyKey,
                Source = source,
                EventType = eventType,
                FirstEventId = eventId,
                FirstSeenAt = now,
                LastSeenAt = now,
                OccurrenceCount = 1,
                AllEventIdsJson = JsonSerializer.Serialize(new[] { eventId }),
                FirstPayloadHash = payloadHash,
                Processed = false,
                KeyComponentsJson = keyComponents != null ? JsonSerializer.Serialize(keyComponents) : null,
                CreatedAt = now
            };

            await _repository.AddAsync(entity, cancellationToken);

            _logger.LogDebug(
                "Registered new idempotency key {IdempotencyKey} for {Source}/{EventType}",
                idempotencyKey,
                source,
                eventType);

            return entity;
        }

        public async Task<IdempotencyKeyEntity> RecordDuplicateAsync(
            string idempotencyKey,
            Guid duplicateEventId,
            CancellationToken cancellationToken = default)
        {
            var existingKey = await _repository.GetByKeyAsync(idempotencyKey, cancellationToken);
            if (existingKey == null)
            {
                throw new InvalidOperationException($"Idempotency key not found: {idempotencyKey}");
            }

            existingKey.OccurrenceCount++;
            existingKey.LastSeenAt = DateTime.UtcNow;
            existingKey.UpdatedAt = DateTime.UtcNow;

            var eventIds = string.IsNullOrEmpty(existingKey.AllEventIdsJson)
                ? new List<Guid>()
                : JsonSerializer.Deserialize<List<Guid>>(existingKey.AllEventIdsJson) ?? new List<Guid>();

            eventIds.Add(duplicateEventId);
            existingKey.AllEventIdsJson = JsonSerializer.Serialize(eventIds);

            await _repository.UpdateAsync(existingKey, cancellationToken);

            _logger.LogWarning(
                "Recorded duplicate occurrence for idempotency key {IdempotencyKey}, total count: {Count}",
                idempotencyKey,
                existingKey.OccurrenceCount);

            return existingKey;
        }

        public async Task MarkProcessedAsync(
            string idempotencyKey,
            string processingResult,
            Guid? paymentId = null,
            CancellationToken cancellationToken = default)
        {
            var existingKey = await _repository.GetByKeyAsync(idempotencyKey, cancellationToken);
            if (existingKey == null)
            {
                throw new InvalidOperationException($"Idempotency key not found: {idempotencyKey}");
            }

            existingKey.Processed = true;
            existingKey.ProcessedAt = DateTime.UtcNow;
            existingKey.ProcessingResult = processingResult;
            existingKey.PaymentId = paymentId;
            existingKey.UpdatedAt = DateTime.UtcNow;

            await _repository.UpdateAsync(existingKey, cancellationToken);

            _logger.LogDebug(
                "Marked idempotency key {IdempotencyKey} as processed with result {Result}",
                idempotencyKey,
                processingResult);
        }

        public string GenerateSwiftIdempotencyKey(
            Guid? uetr,
            string messageType,
            string senderBic,
            string receiverBic,
            decimal amount,
            string currency,
            DateTime valueDate)
        {
            var components = new Dictionary<string, object?>
            {
                ["uetr"] = uetr?.ToString("N"), // UETR without hyphens per KoreNet requirements
                ["msg_type"] = messageType,
                ["sender_bic"] = senderBic?.ToUpperInvariant(),
                ["receiver_bic"] = receiverBic?.ToUpperInvariant(),
                ["amount"] = amount.ToString("F4"),
                ["currency"] = currency?.ToUpperInvariant(),
                ["value_date"] = valueDate.ToString("yyyyMMdd")
            };

            return GenerateIdempotencyKey(ExternalEventSource.SWIFT, messageType, components);
        }

        public string GenerateStatementIdempotencyKey(
            string statementId,
            string accountNumber,
            int lineIndex,
            decimal amount,
            string currency,
            DateTime valueDate)
        {
            var components = new Dictionary<string, object?>
            {
                ["statement_id"] = statementId,
                ["account"] = accountNumber,
                ["line_index"] = lineIndex.ToString(),
                ["amount"] = amount.ToString("F4"),
                ["currency"] = currency?.ToUpperInvariant(),
                ["value_date"] = valueDate.ToString("yyyyMMdd")
            };

            return GenerateIdempotencyKey(ExternalEventSource.NOSTRO_STATEMENT, "STATEMENT_LINE", components);
        }

        public string GenerateFedwireChipsIdempotencyKey(
            string transactionReference,
            decimal amount,
            string currency,
            string senderRouting,
            string receiverRouting)
        {
            var components = new Dictionary<string, object?>
            {
                ["tx_ref"] = transactionReference,
                ["amount"] = amount.ToString("F4"),
                ["currency"] = currency?.ToUpperInvariant(),
                ["sender_routing"] = senderRouting,
                ["receiver_routing"] = receiverRouting
            };

            return GenerateIdempotencyKey(ExternalEventSource.FEDWIRE, "TRANSFER", components);
        }

        public string GenerateInternalIdempotencyKey(string systemEventId)
        {
            var components = new Dictionary<string, object?>
            {
                ["system_event_id"] = systemEventId
            };

            return GenerateIdempotencyKey("INTERNAL", "SYSTEM_EVENT", components);
        }

        public string ComputePayloadHash(string payload)
        {
            return ComputeHash(payload);
        }

        private static string ComputeHash(string input)
        {
            var bytes = Encoding.UTF8.GetBytes(input);
            var hashBytes = SHA256.HashData(bytes);
            return Convert.ToHexString(hashBytes).ToLowerInvariant();
        }

        private static string NormalizeValue(object? value)
        {
            return value switch
            {
                null => "",
                string s => s.Trim().ToUpperInvariant(),
                decimal d => d.ToString("F4"),
                double dbl => dbl.ToString("F4"),
                DateTime dt => dt.ToString("yyyyMMddHHmmss"),
                Guid g => g.ToString("N"), // No hyphens per KoreNet UETR requirements
                _ => value.ToString() ?? ""
            };
        }
    }

    /// <summary>Repository interface for IdempotencyKeyEntity</summary>
    public interface IIdempotencyKeyRepository
    {
        Task<IdempotencyKeyEntity?> GetByKeyAsync(string idempotencyKey, CancellationToken cancellationToken = default);
        Task<IdempotencyKeyEntity?> GetByIdAsync(Guid id, CancellationToken cancellationToken = default);
        Task AddAsync(IdempotencyKeyEntity entity, CancellationToken cancellationToken = default);
        Task UpdateAsync(IdempotencyKeyEntity entity, CancellationToken cancellationToken = default);
        Task<List<IdempotencyKeyEntity>> GetDuplicatesAsync(int minOccurrences = 2, CancellationToken cancellationToken = default);
        Task<int> GetDuplicateCountAsync(DateTime since, CancellationToken cancellationToken = default);
    }
}
