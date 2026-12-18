using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Fabric.Data.Data;
using Fabric.Data.Entities.CorePlatform;

namespace KoreNet.API.Services.CorePlatform
{
    public interface ISentinelChatService
    {
        Task<SentinelChatConversationEntity> StartConversationAsync(string tenantId, string userId, string persona, string subject, string rbacContext);
        Task<SentinelChatMessageEntity> SendMessageAsync(string conversationId, string senderId, string senderType, string content, string attachments);
        Task<SentinelChatConversationEntity> EscalateConversationAsync(string conversationId, string escalateTo, string reason, string escalatedBy);
        Task<SentinelChatConversationEntity?> GetConversationAsync(string conversationId);
        Task<SentinelChatMessageEntity[]> GetMessagesAsync(string conversationId);
        Task<SentinelChatConversationEntity[]> ListConversationsAsync(string tenantId, string? persona = null, string? status = null);
        Task CloseConversationAsync(string conversationId, string closedBy);
    }

    public class SentinelChatService : ISentinelChatService
    {
        private readonly FabricDbContext _db;
        private readonly ILogger<SentinelChatService> _logger;

        private static readonly Dictionary<string, string> PersonaRouting = new()
        {
            { "ops", "ops-team@korenet.vip" },
            { "treasury", "treasury-team@korenet.vip" },
            { "compliance", "compliance-team@korenet.vip" },
            { "support", "support-team@korenet.vip" },
            { "relationship_manager", "rm-team@korenet.vip" }
        };

        private static readonly string[] ValidPersonas = new[] { "ops", "treasury", "compliance", "support", "relationship_manager" };

        public SentinelChatService(FabricDbContext db, ILogger<SentinelChatService> logger)
        {
            _db = db;
            _logger = logger;
        }

        public async Task<SentinelChatConversationEntity> StartConversationAsync(string tenantId, string userId, string persona, string subject, string rbacContext)
        {
            if (!ValidPersonas.Contains(persona.ToLowerInvariant()))
                throw new ArgumentException($"Invalid persona: {persona}. Valid: {string.Join(", ", ValidPersonas)}");

            var conversationId = $"CHAT-{Guid.NewGuid():N}"[..32];
            var assignedTo = PersonaRouting.GetValueOrDefault(persona.ToLowerInvariant(), "support-team@korenet.vip");

            var conversation = new SentinelChatConversationEntity
            {
                ConversationId = conversationId,
                TenantId = tenantId,
                UserId = userId,
                Persona = persona.ToLowerInvariant(),
                Status = "active",
                AssignedTo = assignedTo,
                Priority = "normal",
                Subject = subject,
                RbacContext = rbacContext,
                AuditHash = ComputeAuditHash(conversationId, tenantId, userId)
            };

            _db.Set<SentinelChatConversationEntity>().Add(conversation);

            var systemMessage = new SentinelChatMessageEntity
            {
                ConversationId = conversationId,
                SenderId = "system",
                SenderType = "system",
                Content = $"Conversation started with {persona} persona. Assigned to {assignedTo}.",
                Metadata = JsonSerializer.Serialize(new { persona, assignedTo, subject }),
                AuditHash = ComputeAuditHash(conversationId, "system", "start")
            };

            _db.Set<SentinelChatMessageEntity>().Add(systemMessage);
            await _db.SaveChangesAsync();

            _logger.LogInformation("SentinelChat conversation started: {ConversationId} persona={Persona} tenant={TenantId}", conversationId, persona, tenantId);
            return conversation;
        }

        public async Task<SentinelChatMessageEntity> SendMessageAsync(string conversationId, string senderId, string senderType, string content, string attachments)
        {
            var conversation = await _db.Set<SentinelChatConversationEntity>().FindAsync(conversationId)
                ?? throw new InvalidOperationException($"Conversation {conversationId} not found");

            if (conversation.Status == "closed")
                throw new InvalidOperationException("Cannot send message to closed conversation");

            var message = new SentinelChatMessageEntity
            {
                ConversationId = conversationId,
                SenderId = senderId,
                SenderType = senderType,
                Content = content,
                Attachments = attachments,
                AuditHash = ComputeAuditHash(conversationId, senderId, content[..Math.Min(32, content.Length)])
            };

            _db.Set<SentinelChatMessageEntity>().Add(message);

            conversation.UpdatedAt = DateTime.UtcNow;
            await _db.SaveChangesAsync();

            _logger.LogInformation("SentinelChat message sent: conversation={ConversationId} sender={SenderId}", conversationId, senderId);
            return message;
        }

        public async Task<SentinelChatConversationEntity> EscalateConversationAsync(string conversationId, string escalateTo, string reason, string escalatedBy)
        {
            var conversation = await _db.Set<SentinelChatConversationEntity>().FindAsync(conversationId)
                ?? throw new InvalidOperationException($"Conversation {conversationId} not found");

            conversation.IsEscalated = true;
            conversation.EscalatedTo = escalateTo;
            conversation.Priority = "high";
            conversation.UpdatedAt = DateTime.UtcNow;

            var escalationMessage = new SentinelChatMessageEntity
            {
                ConversationId = conversationId,
                SenderId = "system",
                SenderType = "system",
                Content = $"Conversation escalated to {escalateTo} by {escalatedBy}. Reason: {reason}",
                Metadata = JsonSerializer.Serialize(new { escalateTo, reason, escalatedBy }),
                AuditHash = ComputeAuditHash(conversationId, "system", "escalate")
            };

            _db.Set<SentinelChatMessageEntity>().Add(escalationMessage);
            await _db.SaveChangesAsync();

            _logger.LogInformation("SentinelChat escalated: {ConversationId} to {EscalateTo}", conversationId, escalateTo);
            return conversation;
        }

        public async Task<SentinelChatConversationEntity?> GetConversationAsync(string conversationId)
        {
            return await _db.Set<SentinelChatConversationEntity>().FindAsync(conversationId);
        }

        public async Task<SentinelChatMessageEntity[]> GetMessagesAsync(string conversationId)
        {
            return await _db.Set<SentinelChatMessageEntity>()
                .Where(m => m.ConversationId == conversationId)
                .OrderBy(m => m.SentAt)
                .ToArrayAsync();
        }

        public async Task<SentinelChatConversationEntity[]> ListConversationsAsync(string tenantId, string? persona = null, string? status = null)
        {
            var query = _db.Set<SentinelChatConversationEntity>().Where(c => c.TenantId == tenantId);
            if (!string.IsNullOrEmpty(persona))
                query = query.Where(c => c.Persona == persona);
            if (!string.IsNullOrEmpty(status))
                query = query.Where(c => c.Status == status);
            return await query.OrderByDescending(c => c.UpdatedAt).ToArrayAsync();
        }

        public async Task CloseConversationAsync(string conversationId, string closedBy)
        {
            var conversation = await _db.Set<SentinelChatConversationEntity>().FindAsync(conversationId)
                ?? throw new InvalidOperationException($"Conversation {conversationId} not found");

            conversation.Status = "closed";
            conversation.ClosedAt = DateTime.UtcNow;
            conversation.UpdatedAt = DateTime.UtcNow;

            var closeMessage = new SentinelChatMessageEntity
            {
                ConversationId = conversationId,
                SenderId = "system",
                SenderType = "system",
                Content = $"Conversation closed by {closedBy}.",
                AuditHash = ComputeAuditHash(conversationId, "system", "close")
            };

            _db.Set<SentinelChatMessageEntity>().Add(closeMessage);
            await _db.SaveChangesAsync();

            _logger.LogInformation("SentinelChat closed: {ConversationId} by {Actor}", conversationId, closedBy);
        }

        private static string ComputeAuditHash(string id1, string id2, string id3)
        {
            using var sha = SHA256.Create();
            var input = $"{id1}:{id2}:{id3}:{DateTime.UtcNow:O}";
            var hash = sha.ComputeHash(Encoding.UTF8.GetBytes(input));
            return Convert.ToHexString(hash)[..32];
        }
    }
}
