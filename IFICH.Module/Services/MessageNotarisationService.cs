using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using IFICH.Module.Enums;
using IFICH.Module.Interfaces;
using IFICH.Module.Models;

namespace IFICH.Module.Services
{
    /// <summary>
    /// IFICH Message Notarisation Service - Version 77777.7.7
    /// 
    /// CANONICAL MESSAGE VALIDATION AND NOTARISATION.
    /// 
    /// This service implements:
    /// - Canonical message validation (SWIFT MT, ISO 20022, etc.)
    /// - Receipt notarisation
    /// - Message integrity verification
    /// - KoreID compliance validation
    /// 
    /// Replaces broker/fixer networks and informal trust channels.
    /// </summary>
    public class MessageNotarisationService : IMessageNotarisationService
    {
        private readonly ILogger<MessageNotarisationService> _logger;
        private readonly IEvidenceRegistryService _evidenceRegistry;

        private static readonly ConcurrentDictionary<string, NotarisedMessage> _messagesById = new();
        private static readonly ConcurrentDictionary<string, List<NotarisedMessage>> _messagesByKoreId = new();
        private static long _messageSequence = 0;
        private static byte[]? _cachedHmacKeyBytes;
        private static readonly object _hmacKeyLock = new();

        private static byte[] GetHmacKeyBytes()
        {
            if (_cachedHmacKeyBytes is not null) return _cachedHmacKeyBytes;
            lock (_hmacKeyLock)
            {
                if (_cachedHmacKeyBytes is not null) return _cachedHmacKeyBytes;
                var key = Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY")
                    ?? throw new InvalidOperationException("[PRODUCTION-ENFORCEMENT] KORE_LICK_HMAC_KEY environment variable is required.");
                _cachedHmacKeyBytes = Encoding.UTF8.GetBytes(key);
                return _cachedHmacKeyBytes;
            }
        }

        private static readonly HashSet<string> SupportedMessageTypes = new()
        {
            "MT103", "MT103+", "MT103STP", "MT199", "MT202", "MT202COV", "MT910", "MT940", "MT950",
            "pacs.008", "pacs.002", "pacs.004", "pacs.009", "pain.001", "pain.002", "camt.053", "camt.054"
        };

        public MessageNotarisationService(
            ILogger<MessageNotarisationService> logger,
            IEvidenceRegistryService evidenceRegistry)
        {
            _logger = logger;
            _evidenceRegistry = evidenceRegistry;
        }

        public async Task<NotarisedMessage> NotariseMessageAsync(
            NotariseMessageRequest request,
            CancellationToken ct = default)
        {
            _logger.LogInformation(
                "IFICH_MESSAGE: Notarising message for KoreId {KoreId}, Type {MessageType}",
                request.KoreId, request.MessageType);

            var validationResult = await ValidateMessageAsync(request.MessageType, request.RawMessage, ct);
            if (!validationResult.IsValid)
            {
                throw new InvalidOperationException(
                    $"Message validation failed: {string.Join(", ", validationResult.Errors)}");
            }

            var sequence = Interlocked.Increment(ref _messageSequence);
            var now = DateTime.UtcNow;

            var messageHash = GenerateMessageHash(request.RawMessage, now);
            var chainHash = GenerateChainHash(request.KoreId, messageHash, sequence);
            var lickSignature = GenerateLickSignature(request.KoreId, messageHash, now);

            using var rng = RandomNumberGenerator.Create();
            var idBytes = new byte[16];
            rng.GetBytes(idBytes);

            var message = new NotarisedMessage
            {
                Id = new Guid(idBytes),
                MessageId = $"IFICH-MSG-{sequence:D12}",
                KoreId = request.KoreId,
                MessageType = request.MessageType,
                MessageFormat = request.MessageFormat,
                RawMessage = request.RawMessage,
                MessageHash = messageHash,
                PreviousMessageHash = GetPreviousMessageHash(request.KoreId),
                ChainHash = chainHash,
                SenderParticipantId = request.SenderParticipantId,
                ReceiverParticipantId = request.ReceiverParticipantId,
                RelatedKoreId = request.RelatedKoreId,
                NotarisedAt = now,
                NotarisedBy = request.NotarisedBy,
                LickSignature = lickSignature,
                IsValid = true,
                ValidationErrors = new List<string>(),
                Metadata = request.Metadata
            };

            _messagesById[message.MessageId] = message;

            if (!_messagesByKoreId.ContainsKey(request.KoreId))
            {
                _messagesByKoreId[request.KoreId] = new List<NotarisedMessage>();
            }
            _messagesByKoreId[request.KoreId].Add(message);

            await _evidenceRegistry.RecordEvidenceAsync(new RecordEvidenceRequest
            {
                EvidenceType = EvidenceType.MESSAGE,
                KoreId = request.KoreId,
                EvidencePayload = JsonSerializer.Serialize(new
                {
                    EventType = "MESSAGE_NOTARISED",
                    message.Id,
                    message.MessageId,
                    message.KoreId,
                    message.MessageType,
                    message.MessageFormat,
                    message.MessageHash,
                    message.ChainHash,
                    message.SenderParticipantId,
                    message.ReceiverParticipantId,
                    message.LickSignature,
                    message.NotarisedAt,
                    Statement = "MESSAGE NOTARISED BY IFICH - CANONICAL TRUTH ESTABLISHED"
                }),
                RecordedBy = "IFICH_MESSAGE_NOTARISATION"
            }, ct);

            _logger.LogInformation(
                "IFICH_MESSAGE: Message notarised. MessageId: {MessageId}, Hash: {Hash}",
                message.MessageId, message.MessageHash);

            return message;
        }

        public Task<NotarisedMessage?> GetNotarisedMessageAsync(string messageId, CancellationToken ct = default)
        {
            _messagesById.TryGetValue(messageId, out var message);
            return Task.FromResult(message); // Production: sync result wrapped
        }

        public Task<MessageValidationResult> ValidateMessageAsync(
            string messageType,
            string rawMessage,
            CancellationToken ct = default)
        {
            var result = new MessageValidationResult
            {
                IsValid = true,
                MessageType = messageType,
                ValidatedAt = DateTime.UtcNow
            };

            if (string.IsNullOrWhiteSpace(rawMessage))
            {
                result.IsValid = false;
                result.Errors.Add("Message content is empty");
                return Task.FromResult(result); // Production: sync result wrapped
            }

            if (!SupportedMessageTypes.Contains(messageType.ToUpperInvariant()))
            {
                result.Warnings.Add($"Message type {messageType} is not in the standard supported list");
            }

            if (messageType.StartsWith("MT", StringComparison.OrdinalIgnoreCase))
            {
                ValidateSwiftMessage(rawMessage, result);
            }
            else if (messageType.StartsWith("pacs", StringComparison.OrdinalIgnoreCase) ||
                     messageType.StartsWith("pain", StringComparison.OrdinalIgnoreCase) ||
                     messageType.StartsWith("camt", StringComparison.OrdinalIgnoreCase))
            {
                ValidateIso20022Message(rawMessage, result);
            }

            ValidateKoreIdPresence(rawMessage, result);

            return Task.FromResult(result); // Production: sync result wrapped
        }

        public Task<bool> VerifyNotarisationAsync(string messageId, CancellationToken ct = default)
        {
            if (!_messagesById.TryGetValue(messageId, out var message))
            {
                return Task.FromResult(false); // Production: sync result wrapped
            }

            var recalculatedHash = GenerateMessageHash(message.RawMessage, message.NotarisedAt);
            if (recalculatedHash != message.MessageHash)
            {
                _logger.LogWarning(
                    "IFICH_MESSAGE: Hash mismatch for {MessageId}. Expected: {Expected}, Actual: {Actual}",
                    messageId, message.MessageHash, recalculatedHash);
                return Task.FromResult(false); // Production: sync result wrapped
            }

            return Task.FromResult(true); // Production: sync result wrapped
        }

        public Task<List<NotarisedMessage>> GetMessagesForKoreIdAsync(string koreId, CancellationToken ct = default)
        {
            if (_messagesByKoreId.TryGetValue(koreId, out var messages))
            {
                return Task.FromResult(messages.OrderBy(m => m.NotarisedAt).ToList());
            }
            return Task.FromResult(new List<NotarisedMessage>());
        }

        #region Private Methods

        private static void ValidateSwiftMessage(string rawMessage, MessageValidationResult result)
        {
            if (!rawMessage.Contains(":20:") && !rawMessage.Contains("20:"))
            {
                result.Warnings.Add("SWIFT message may be missing Field 20 (Transaction Reference)");
            }

            if (!rawMessage.Contains(":32A:") && !rawMessage.Contains("32A:"))
            {
                result.Warnings.Add("SWIFT message may be missing Field 32A (Value Date/Currency/Amount)");
            }

            if (rawMessage.Contains(":70:") || rawMessage.Contains("70:"))
            {
                result.ParsedFields["HasRemittanceInfo"] = true;
            }
        }

        private static void ValidateIso20022Message(string rawMessage, MessageValidationResult result)
        {
            if (!rawMessage.Contains("<") || !rawMessage.Contains(">"))
            {
                result.Warnings.Add("ISO 20022 message does not appear to be valid XML");
            }

            if (rawMessage.Contains("<MsgId>"))
            {
                result.ParsedFields["HasMessageId"] = true;
            }

            if (rawMessage.Contains("<EndToEndId>"))
            {
                result.ParsedFields["HasEndToEndId"] = true;
            }

            if (rawMessage.Contains("<UETR>"))
            {
                result.ParsedFields["HasUETR"] = true;
            }
        }

        private static void ValidateKoreIdPresence(string rawMessage, MessageValidationResult result)
        {
            var koreIdPattern = @"\d{6}\d{2}/[A-Fa-f0-9]{8}-[A-Fa-f0-9]{4}-[A-Fa-f0-9]{4}-[A-Fa-f0-9]{4}-[A-Fa-f0-9]{12}";
            if (System.Text.RegularExpressions.Regex.IsMatch(rawMessage, koreIdPattern))
            {
                result.ParsedFields["HasKoreId"] = true;
            }
            else
            {
                result.Warnings.Add("Message does not contain a KoreID in the expected format");
            }
        }

        private string? GetPreviousMessageHash(string koreId)
        {
            if (_messagesByKoreId.TryGetValue(koreId, out var messages) && messages.Count > 0)
            {
                return messages.OrderByDescending(m => m.NotarisedAt).First().MessageHash;
            }
            return null;
        }

        private static string GenerateMessageHash(string rawMessage, DateTime timestamp)
        {
            var payload = $"{rawMessage}|{timestamp:O}";
            using var sha256 = SHA256.Create();
            var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(payload));
            return Convert.ToBase64String(hashBytes);
        }

        private static string GenerateChainHash(string koreId, string messageHash, long sequence)
        {
            var payload = $"{koreId}|{messageHash}|{sequence}";
            using var sha256 = SHA256.Create();
            var hashBytes = sha256.ComputeHash(Encoding.UTF8.GetBytes(payload));
            return Convert.ToBase64String(hashBytes);
        }

        private static string GenerateLickSignature(string koreId, string messageHash, DateTime timestamp)
        {
            var payload = $"IFICH_MESSAGE|{koreId}|{messageHash}|{timestamp:O}|sovereign";
            using var hmac = new HMACSHA256(GetHmacKeyBytes());
            var signatureBytes = hmac.ComputeHash(Encoding.UTF8.GetBytes(payload));
            return Convert.ToBase64String(signatureBytes);
        }

        #endregion
    }
}
