using Azure.Identity;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Microsoft.Graph;
using System;
using System.Linq;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Messaging;
using GChatMessage = Microsoft.Graph.Models.ChatMessage;
using GItemBody    = Microsoft.Graph.Models.ItemBody;
using GBodyType    = Microsoft.Graph.Models.BodyType;
using GChatMessageAttachment = Microsoft.Graph.Models.ChatMessageAttachment;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/v1/graph")]
    [Authorize]
    public class GraphController : ControllerBase
    {
        private readonly IEventPublisher _eventPublisher;
        private readonly IConfiguration _config;
        private readonly ILogger<GraphController> _logger;

        public GraphController(IEventPublisher eventPublisher, IConfiguration config, ILogger<GraphController> logger)
        {
            _eventPublisher = eventPublisher;
            _config = config;
            _logger = logger;
        }
        /// <summary>
        /// Send a Teams message via Graph API.
        /// </summary>
        [HttpPost("messages")]
        public async Task<IActionResult> SendTeamsMessage([FromBody] JsonElement body, CancellationToken ct = default)
        {
            var correlationId = body.TryGetProperty("correlationId", out var cid) ? cid.GetString() ?? Guid.NewGuid().ToString() : Guid.NewGuid().ToString();

            var teamId    = body.TryGetProperty("teamId",    out var tid)  ? tid.GetString()  : null;
            var channelId = body.TryGetProperty("channelId", out var chid) ? chid.GetString() : null;
            var chatId    = body.TryGetProperty("chatId",    out var ctid) ? ctid.GetString() : null;
            var content   = body.TryGetProperty("content",   out var con)  ? con.GetString()  : null;

            if (string.IsNullOrEmpty(content))
                return BadRequest(new { correlationId, error = "content is required" });

            if (string.IsNullOrEmpty(teamId) && string.IsNullOrEmpty(channelId) && string.IsNullOrEmpty(chatId))
                return BadRequest(new { correlationId, error = "Provide teamId+channelId or chatId" });

            _logger.LogInformation("{CorrelationId} sendTeamsMessage teamId={TeamId} channelId={ChannelId}", correlationId, teamId, channelId);

            try
            {
                var graphClient = BuildGraphClient();
                string messageId;
                string sentAt = DateTime.UtcNow.ToString("O");

                if (!string.IsNullOrEmpty(teamId) && !string.IsNullOrEmpty(channelId))
                {
                    var msg = await graphClient.Teams[teamId].Channels[channelId].Messages.PostAsync(new GChatMessage
                    {
                        Body = new GItemBody { Content = content, ContentType = GBodyType.Html }
                    }, cancellationToken: ct);
                    messageId = msg?.Id ?? Guid.NewGuid().ToString();
                    sentAt = msg?.CreatedDateTime?.ToString("O") ?? sentAt;
                }
                else
                {
                    var msg = await graphClient.Chats[chatId].Messages.PostAsync(new GChatMessage
                    {
                        Body = new GItemBody { Content = content, ContentType = GBodyType.Html }
                    }, cancellationToken: ct);
                    messageId = msg?.Id ?? Guid.NewGuid().ToString();
                    sentAt = msg?.CreatedDateTime?.ToString("O") ?? sentAt;
                }

                return Ok(new { correlationId, messageId, status = "sent", sentAt });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "{CorrelationId} sendTeamsMessage failed", correlationId);
                await PublishError("UNHANDLED_EXCEPTION", ex.Message, correlationId, "korenet-infrastructure-errors", ct);
                return StatusCode(500, new { correlationId, error = "Graph API error. Error event published." });
            }
        }
        /// <summary>
        /// Post an Adaptive Card to Teams via Graph API.
        /// </summary>
        [HttpPost("adaptive-cards")]
        public async Task<IActionResult> PostAdaptiveCard([FromBody] JsonElement body, CancellationToken ct = default)
        {
            var correlationId = body.TryGetProperty("correlationId", out var cid) ? cid.GetString() ?? Guid.NewGuid().ToString() : Guid.NewGuid().ToString();

            var teamId    = body.TryGetProperty("teamId",    out var tid)  ? tid.GetString()  : null;
            var channelId = body.TryGetProperty("channelId", out var chid) ? chid.GetString() : null;
            var chatId    = body.TryGetProperty("chatId",    out var ctid) ? ctid.GetString() : null;

            if (!body.TryGetProperty("card", out var cardElement))
                return BadRequest(new { correlationId, error = "card is required" });

            _logger.LogInformation("{CorrelationId} postAdaptiveCard teamId={TeamId}", correlationId, teamId);

            try
            {
                var graphClient = BuildGraphClient();
                var cardJson    = cardElement.GetRawText();

                // Graph renders the card only when the body references the attachment by id.
                var attachmentId = Guid.NewGuid().ToString();

                var attachment = new GChatMessageAttachment
                {
                    Id          = attachmentId,
                    ContentType = "application/vnd.microsoft.card.adaptive",
                    Content     = cardJson
                };

                var msg = new GChatMessage
                {
                    Body        = new GItemBody { Content = $"<attachment id=\"{attachmentId}\"></attachment>", ContentType = GBodyType.Html },
                    Attachments = [attachment]
                };

                string messageId;
                if (!string.IsNullOrEmpty(teamId) && !string.IsNullOrEmpty(channelId))
                {
                    var result = await graphClient.Teams[teamId].Channels[channelId].Messages.PostAsync(msg, cancellationToken: ct);
                    messageId = result?.Id ?? Guid.NewGuid().ToString();
                }
                else if (!string.IsNullOrEmpty(chatId))
                {
                    var result = await graphClient.Chats[chatId].Messages.PostAsync(msg, cancellationToken: ct);
                    messageId = result?.Id ?? Guid.NewGuid().ToString();
                }
                else
                {
                    return BadRequest(new { correlationId, error = "Provide teamId+channelId or chatId" });
                }

                return Ok(new { correlationId, messageId, status = "posted", timestamp = DateTime.UtcNow });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "{CorrelationId} postAdaptiveCard failed", correlationId);
                await PublishError("UNHANDLED_EXCEPTION", ex.Message, correlationId, "korenet-infrastructure-errors", ct);
                return StatusCode(500, new { correlationId, error = "Graph API error. Error event published." });
            }
        }
        /// <summary>
        /// Read Teams channel context via Graph API.
        /// </summary>
        [HttpGet("channel-context")]
        public async Task<IActionResult> GetChannelContext(
            [FromQuery] string? teamId,
            [FromQuery] string? channelId,
            [FromQuery] string? chatId,
            CancellationToken ct = default)
        {
            var correlationId = Request.Headers["X-Correlation-Id"].FirstOrDefault() ?? Guid.NewGuid().ToString();

            if (string.IsNullOrEmpty(teamId) && string.IsNullOrEmpty(channelId) && string.IsNullOrEmpty(chatId))
                return BadRequest(new { correlationId, error = "Provide teamId+channelId or chatId" });

            _logger.LogInformation("{CorrelationId} getChannelContext teamId={TeamId} channelId={ChannelId}", correlationId, teamId, channelId);

            try
            {
                var graphClient = BuildGraphClient();
                object? result;

                if (!string.IsNullOrEmpty(teamId) && !string.IsNullOrEmpty(channelId))
                {
                    var channel  = await graphClient.Teams[teamId].Channels[channelId].GetAsync(cancellationToken: ct);
                    var messages = await graphClient.Teams[teamId].Channels[channelId].Messages.GetAsync(
                        req => req.QueryParameters.Top = 20, cancellationToken: ct);

                    result = new
                    {
                        correlationId,
                        teamId,
                        channelId,
                        channelName     = channel?.DisplayName,
                        membershipType  = channel?.MembershipType?.ToString(),
                        recentMessages  = messages?.Value?.Select(m => new { m.Id, m.Subject, createdAt = m.CreatedDateTime }).Take(20),
                        timestamp       = DateTime.UtcNow
                    };
                }
                else
                {
                    var chat     = await graphClient.Chats[chatId].GetAsync(cancellationToken: ct);
                    var messages = await graphClient.Chats[chatId].Messages.GetAsync(
                        req => req.QueryParameters.Top = 20, cancellationToken: ct);

                    result = new
                    {
                        correlationId,
                        chatId,
                        chatType        = chat?.ChatType?.ToString(),
                        topic           = chat?.Topic,
                        recentMessages  = messages?.Value?.Select(m => new { m.Id, m.Subject, createdAt = m.CreatedDateTime }).Take(20),
                        timestamp       = DateTime.UtcNow
                    };
                }

                return Ok(result);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "{CorrelationId} getChannelContext failed", correlationId);
                await PublishError("UNHANDLED_EXCEPTION", ex.Message, correlationId, "korenet-infrastructure-errors", ct);
                return StatusCode(500, new { correlationId, error = "Graph API error. Error event published." });
            }
        }

        private GraphServiceClient BuildGraphClient()
        {
            var credential = global::Common.Fabric.Security.AzureCredentialFactory.Create();
            return new GraphServiceClient(credential, new[] { "https://graph.microsoft.com/.default" });
        }

        private async Task PublishError(string code, string message, string correlationId, string topic, CancellationToken ct)
        {
            try
            {
                await _eventPublisher.PublishAsync(topic, new
                {
                    correlationId,
                    severity  = "HIGH",
                    source    = "graph-controller",
                    timestamp = DateTime.UtcNow,
                    error     = new { code, message, category = "infrastructure" }
                }, ct);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "{CorrelationId} Failed to publish error to {Topic}", correlationId, topic);
            }
        }
    }
}
