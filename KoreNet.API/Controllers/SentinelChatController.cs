using System;
using System.Linq;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;
using KoreNet.API.Models.CorePlatform;
using KoreNet.API.Services.CorePlatform;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/sentinel-chat")]
    public class SentinelChatController : ControllerBase
    {
        private readonly ISentinelChatService _chatService;
        private readonly ILogger<SentinelChatController> _logger;

        public SentinelChatController(ISentinelChatService chatService, ILogger<SentinelChatController> logger)
        {
            _chatService = chatService;
            _logger = logger;
        }

        [HttpPost("conversations")]
        public async Task<IActionResult> StartConversation([FromBody] SentinelChatStartRequest request)
        {
            if (!ModelState.IsValid) return BadRequest(ModelState);

            var userId = HttpContext.User.Identity?.Name ?? "anonymous";
            var conversation = await _chatService.StartConversationAsync(
                request.TenantId, userId, request.Persona, request.Subject,
                JsonSerializer.Serialize(new { tenantId = request.TenantId, userId })
            );

            return Ok(new SentinelChatStartResponse
            {
                Success = true,
                ConversationId = conversation.ConversationId,
                Persona = conversation.Persona,
                AssignedTo = conversation.AssignedTo,
                Message = $"Conversation started with {conversation.Persona} persona"
            });
        }

        [HttpPost("messages")]
        public async Task<IActionResult> SendMessage([FromBody] SentinelChatSendRequest request)
        {
            if (!ModelState.IsValid) return BadRequest(ModelState);

            var senderId = HttpContext.User.Identity?.Name ?? "anonymous";
            var message = await _chatService.SendMessageAsync(
                request.ConversationId, senderId, "user", request.Content,
                JsonSerializer.Serialize(request.Attachments ?? Array.Empty<string>())
            );

            return Ok(new SentinelChatSendResponse
            {
                Success = true,
                MessageId = message.Id,
                Message = "Message sent"
            });
        }

        [HttpPost("conversations/{conversationId}/escalate")]
        public async Task<IActionResult> EscalateConversation(string conversationId, [FromBody] SentinelChatEscalateRequest request)
        {
            var escalatedBy = HttpContext.User.Identity?.Name ?? "admin";
            var conversation = await _chatService.EscalateConversationAsync(
                conversationId, request.EscalateTo, request.Reason, escalatedBy
            );

            return Ok(new { success = true, conversationId = conversation.ConversationId, escalatedTo = conversation.EscalatedTo, isEscalated = conversation.IsEscalated });
        }

        [HttpGet("conversations/{conversationId}")]
        public async Task<IActionResult> GetConversation(string conversationId)
        {
            var conversation = await _chatService.GetConversationAsync(conversationId);
            if (conversation == null) return NotFound(new { message = $"Conversation {conversationId} not found" });

            var messages = await _chatService.GetMessagesAsync(conversationId);
            return Ok(new SentinelChatHistoryResponse
            {
                Conversation = new SentinelChatConversationDto
                {
                    ConversationId = conversation.ConversationId,
                    Persona = conversation.Persona,
                    Status = conversation.Status,
                    Subject = conversation.Subject,
                    AssignedTo = conversation.AssignedTo,
                    IsEscalated = conversation.IsEscalated,
                    CreatedAt = conversation.CreatedAt,
                    UpdatedAt = conversation.UpdatedAt
                },
                Messages = messages.Select(m => new SentinelChatMessageDto
                {
                    Id = m.Id,
                    SenderId = m.SenderId,
                    SenderType = m.SenderType,
                    Content = m.Content,
                    SentAt = m.SentAt
                }).ToArray()
            });
        }

        [HttpGet("conversations/tenant/{tenantId}")]
        public async Task<IActionResult> ListConversations(string tenantId, [FromQuery] string? persona = null, [FromQuery] string? status = null)
        {
            var conversations = await _chatService.ListConversationsAsync(tenantId, persona, status);
            return Ok(new
            {
                conversations = conversations.Select(c => new SentinelChatConversationDto
                {
                    ConversationId = c.ConversationId,
                    Persona = c.Persona,
                    Status = c.Status,
                    Subject = c.Subject,
                    AssignedTo = c.AssignedTo,
                    IsEscalated = c.IsEscalated,
                    CreatedAt = c.CreatedAt,
                    UpdatedAt = c.UpdatedAt
                }).ToArray(),
                totalCount = conversations.Length
            });
        }

        [HttpPost("conversations/{conversationId}/close")]
        public async Task<IActionResult> CloseConversation(string conversationId)
        {
            var closedBy = HttpContext.User.Identity?.Name ?? "admin";
            await _chatService.CloseConversationAsync(conversationId, closedBy);
            return Ok(new { success = true, message = "Conversation closed" });
        }
    }
}
