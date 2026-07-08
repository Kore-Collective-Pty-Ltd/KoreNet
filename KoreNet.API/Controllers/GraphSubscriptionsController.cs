using System;
using System.Threading;
using System.Threading.Tasks;
using KoreNet.API.Services.Graph;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Controllers
{
    /// <summary>
    /// Gated admin surface to register / renew / list / delete the Microsoft Graph
    /// change-notification subscriptions that drive inbound Teams/Copilot 2-way comms.
    /// Subscriptions point at <c>POST /api/v1/graph/notifications</c> (see
    /// <see cref="InboundCommsController"/>). Subscription management is privileged —
    /// anyone with these endpoints can make Graph fire webhooks at our endpoint —
    /// so the controller requires authorization.
    /// </summary>
    [ApiController]
    [Route("api/v1/graph/subscriptions")]
    [Authorize]
    public sealed class GraphSubscriptionsController : ControllerBase
    {
        private readonly IGraphSubscriptionService _subscriptions;
        private readonly ILogger<GraphSubscriptionsController> _logger;

        public GraphSubscriptionsController(
            IGraphSubscriptionService subscriptions,
            ILogger<GraphSubscriptionsController> logger)
        {
            _subscriptions = subscriptions;
            _logger = logger;
        }

        /// <summary>Register a Graph subscription for a Teams channel's messages.</summary>
        [HttpPost("channel")]
        public async Task<IActionResult> SubscribeChannel(
            [FromBody] ChannelSubscriptionRequest request, CancellationToken ct = default)
        {
            if (request is null || string.IsNullOrWhiteSpace(request.TeamId) || string.IsNullOrWhiteSpace(request.ChannelId))
                return BadRequest(new { error = "teamId and channelId are required" });
            return await ExecuteAsync(
                () => _subscriptions.CreateChannelSubscriptionAsync(request.TeamId, request.ChannelId, request.ChangeType, ct),
                "channel");
        }

        /// <summary>Register a Graph subscription for a Teams chat's messages.</summary>
        [HttpPost("chat")]
        public async Task<IActionResult> SubscribeChat(
            [FromBody] ChatSubscriptionRequest request, CancellationToken ct = default)
        {
            if (request is null || string.IsNullOrWhiteSpace(request.ChatId))
                return BadRequest(new { error = "chatId is required" });
            return await ExecuteAsync(
                () => _subscriptions.CreateChatSubscriptionAsync(request.ChatId, request.ChangeType, ct),
                "chat");
        }

        /// <summary>Register a Graph subscription for the ops mailbox Inbox.</summary>
        [HttpPost("mailbox")]
        public async Task<IActionResult> SubscribeMailbox(
            [FromBody] MailboxSubscriptionRequest request, CancellationToken ct = default)
        {
            if (request is null || string.IsNullOrWhiteSpace(request.UserId))
                return BadRequest(new { error = "userId is required" });
            return await ExecuteAsync(
                () => _subscriptions.CreateMailboxSubscriptionAsync(request.UserId, request.ChangeType, ct),
                "mailbox");
        }

        /// <summary>Renew an existing subscription before it expires.</summary>
        [HttpPost("{subscriptionId}/renew")]
        public async Task<IActionResult> Renew(string subscriptionId, CancellationToken ct = default) =>
            await ExecuteAsync(() => _subscriptions.RenewAsync(subscriptionId, ct), "renew");

        /// <summary>List all active Graph subscriptions for this app.</summary>
        [HttpGet]
        public async Task<IActionResult> List(CancellationToken ct = default)
        {
            try
            {
                var items = await _subscriptions.ListAsync(ct);
                return Ok(new { count = items.Count, subscriptions = items });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Graph subscription list failed");
                return StatusCode(500, new { error = ex.Message });
            }
        }

        /// <summary>Delete a subscription (tear down a webhook cleanly).</summary>
        [HttpDelete("{subscriptionId}")]
        public async Task<IActionResult> Delete(string subscriptionId, CancellationToken ct = default)
        {
            try
            {
                await _subscriptions.DeleteAsync(subscriptionId, ct);
                return Ok(new { deleted = subscriptionId });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Graph subscription delete failed for {SubscriptionId}", subscriptionId);
                return StatusCode(500, new { error = ex.Message });
            }
        }

        private async Task<IActionResult> ExecuteAsync(Func<Task<GraphSubscriptionResult>> action, string kind)
        {
            try
            {
                var result = await action();
                _logger.LogInformation("Graph {Kind} subscription op succeeded id={Id}", kind, result.Id);
                return Ok(result);
            }
            catch (InvalidOperationException ex)
            {
                // Fail-closed configuration error (no notification URL / clientState).
                _logger.LogWarning(ex, "Graph {Kind} subscription rejected (config)", kind);
                return StatusCode(StatusCodes.Status409Conflict, new { error = ex.Message, failClosed = true });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Graph {Kind} subscription op failed", kind);
                return StatusCode(500, new { error = ex.Message });
            }
        }
    }

    public sealed record ChannelSubscriptionRequest(string TeamId, string ChannelId, string? ChangeType = null);
    public sealed record ChatSubscriptionRequest(string ChatId, string? ChangeType = null);
    public sealed record MailboxSubscriptionRequest(string UserId, string? ChangeType = null);
}
