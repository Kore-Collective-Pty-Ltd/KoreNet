using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Azure.Identity;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Microsoft.Graph;
using Microsoft.Graph.Models;

namespace KoreNet.API.Services.Graph
{
    /// <summary>
    /// Registers and maintains Microsoft Graph change-notification subscriptions that point
    /// at the inbound receiver (<c>POST /api/v1/graph/notifications</c>). This is the write
    /// side that makes inbound Teams/Copilot two-way comms actually flow: without a live
    /// subscription, Graph never calls the receiver.
    ///
    /// Fail-closed: a subscription is never created without both a public notification URL
    /// and a <c>clientState</c> secret, because the receiver rejects notifications whose
    /// clientState does not match — an unvalidated webhook is a security hole, not a feature.
    /// </summary>
    public interface IGraphSubscriptionService
    {
        Task<GraphSubscriptionResult> CreateChannelSubscriptionAsync(
            string teamId, string channelId, string? changeType, CancellationToken ct = default);

        Task<GraphSubscriptionResult> CreateChatSubscriptionAsync(
            string chatId, string? changeType, CancellationToken ct = default);

        Task<GraphSubscriptionResult> CreateMailboxSubscriptionAsync(
            string userId, string? changeType, CancellationToken ct = default);

        Task<GraphSubscriptionResult> RenewAsync(string subscriptionId, CancellationToken ct = default);

        Task<IReadOnlyList<GraphSubscriptionResult>> ListAsync(CancellationToken ct = default);

        Task DeleteAsync(string subscriptionId, CancellationToken ct = default);
    }

    public sealed record GraphSubscriptionResult(
        string? Id,
        string? Resource,
        string? ChangeType,
        string? NotificationUrl,
        DateTimeOffset? ExpirationDateTime);

    public sealed class GraphSubscriptionService : IGraphSubscriptionService
    {
        // Microsoft Graph maximum subscription lifetimes (minutes) by resource family.
        private const int TeamsMaxLifetimeMinutes = 55;     // channel/chat messages: ~60 min cap
        private const int MailMaxLifetimeMinutes = 4230;    // mailbox messages: ~3 days cap

        private readonly IConfiguration _config;
        private readonly ILogger<GraphSubscriptionService> _logger;

        public GraphSubscriptionService(IConfiguration config, ILogger<GraphSubscriptionService> logger)
        {
            _config = config;
            _logger = logger;
        }

        public Task<GraphSubscriptionResult> CreateChannelSubscriptionAsync(
            string teamId, string channelId, string? changeType, CancellationToken ct = default)
        {
            if (string.IsNullOrWhiteSpace(teamId) || string.IsNullOrWhiteSpace(channelId))
                throw new ArgumentException("teamId and channelId are required for a channel subscription.");
            return CreateAsync(
                $"teams/{teamId}/channels/{channelId}/messages",
                changeType ?? "created,updated",
                TeamsMaxLifetimeMinutes, ct);
        }

        public Task<GraphSubscriptionResult> CreateChatSubscriptionAsync(
            string chatId, string? changeType, CancellationToken ct = default)
        {
            if (string.IsNullOrWhiteSpace(chatId))
                throw new ArgumentException("chatId is required for a chat subscription.");
            return CreateAsync(
                $"chats/{chatId}/messages",
                changeType ?? "created,updated",
                TeamsMaxLifetimeMinutes, ct);
        }

        public Task<GraphSubscriptionResult> CreateMailboxSubscriptionAsync(
            string userId, string? changeType, CancellationToken ct = default)
        {
            if (string.IsNullOrWhiteSpace(userId))
                throw new ArgumentException("userId is required for a mailbox subscription.");
            return CreateAsync(
                $"users/{userId}/mailFolders('Inbox')/messages",
                changeType ?? "created",
                MailMaxLifetimeMinutes, ct);
        }

        private async Task<GraphSubscriptionResult> CreateAsync(
            string resource, string changeType, int lifetimeMinutes, CancellationToken ct)
        {
            var notificationUrl = ResolveNotificationUrl();
            var clientState = ResolveClientState();

            var subscription = new Subscription
            {
                ChangeType = changeType,
                NotificationUrl = notificationUrl,
                Resource = resource,
                ClientState = clientState,
                ExpirationDateTime = DateTimeOffset.UtcNow.AddMinutes(lifetimeMinutes - 1)
            };

            var client = BuildGraphClient();
            var created = await client.Subscriptions.PostAsync(subscription, cancellationToken: ct);

            _logger.LogInformation(
                "Graph subscription created id={Id} resource={Resource} changeType={ChangeType} expires={Expiry}",
                created?.Id, resource, changeType, created?.ExpirationDateTime);

            return ToResult(created);
        }

        public async Task<GraphSubscriptionResult> RenewAsync(string subscriptionId, CancellationToken ct = default)
        {
            if (string.IsNullOrWhiteSpace(subscriptionId))
                throw new ArgumentException("subscriptionId is required.");

            var client = BuildGraphClient();
            var existing = await client.Subscriptions[subscriptionId].GetAsync(cancellationToken: ct);

            // Mailbox subscriptions live far longer than Teams ones; renew to that family's cap.
            var lifetime = (existing?.Resource?.Contains("mailFolders", StringComparison.OrdinalIgnoreCase) ?? false)
                ? MailMaxLifetimeMinutes
                : TeamsMaxLifetimeMinutes;

            var patch = new Subscription
            {
                ExpirationDateTime = DateTimeOffset.UtcNow.AddMinutes(lifetime - 1)
            };

            var updated = await client.Subscriptions[subscriptionId].PatchAsync(patch, cancellationToken: ct);
            _logger.LogInformation(
                "Graph subscription renewed id={Id} expires={Expiry}",
                subscriptionId, updated?.ExpirationDateTime);
            return ToResult(updated ?? existing);
        }

        public async Task<IReadOnlyList<GraphSubscriptionResult>> ListAsync(CancellationToken ct = default)
        {
            var client = BuildGraphClient();
            var page = await client.Subscriptions.GetAsync(cancellationToken: ct);
            return page?.Value?.Select(ToResult).ToList() ?? new List<GraphSubscriptionResult>();
        }

        public async Task DeleteAsync(string subscriptionId, CancellationToken ct = default)
        {
            if (string.IsNullOrWhiteSpace(subscriptionId))
                throw new ArgumentException("subscriptionId is required.");
            var client = BuildGraphClient();
            await client.Subscriptions[subscriptionId].DeleteAsync(cancellationToken: ct);
            _logger.LogInformation("Graph subscription deleted id={Id}", subscriptionId);
        }

        private GraphServiceClient BuildGraphClient()
        {
            var credential = global::Common.Fabric.Security.AzureCredentialFactory.Create();
            return new GraphServiceClient(credential, new[] { "https://graph.microsoft.com/.default" });
        }

        private string ResolveNotificationUrl()
        {
            var baseUrl = GetFirstReal(
                _config["MicrosoftGraph:NotificationBaseUrl"],
                Environment.GetEnvironmentVariable("GRAPH_NOTIFICATION_BASE_URL"));
            if (string.IsNullOrWhiteSpace(baseUrl))
                throw new InvalidOperationException(
                    "Graph notification base URL is not configured. Set MicrosoftGraph:NotificationBaseUrl "
                    + "(or GRAPH_NOTIFICATION_BASE_URL) to the public HTTPS host of this API. Fail-closed: no "
                    + "subscription is created without a reachable notification endpoint.");
            return $"{baseUrl.TrimEnd('/')}/api/v1/graph/notifications";
        }

        private string ResolveClientState()
        {
            var clientState = GetFirstReal(
                _config["MicrosoftGraph:WebhookClientState"],
                Environment.GetEnvironmentVariable("GRAPH_WEBHOOK_CLIENT_STATE"));
            if (string.IsNullOrWhiteSpace(clientState))
                throw new InvalidOperationException(
                    "Graph webhook clientState secret is not configured. Set MicrosoftGraph:WebhookClientState "
                    + "(or GRAPH_WEBHOOK_CLIENT_STATE). Fail-closed: the inbound receiver rejects notifications "
                    + "whose clientState does not match, so an unvalidated subscription would be a security hole.");
            return clientState;
        }

        private static GraphSubscriptionResult ToResult(Subscription? s) =>
            new(s?.Id, s?.Resource, s?.ChangeType, s?.NotificationUrl, s?.ExpirationDateTime);

        private static string? GetFirstReal(params string?[] values)
        {
            foreach (var v in values)
            {
                if (string.IsNullOrWhiteSpace(v)) continue;
                var trimmed = v.Trim();
                if (trimmed.StartsWith("#{", StringComparison.Ordinal)
                    || trimmed.StartsWith("${", StringComparison.Ordinal)
                    || trimmed.Equals("placeholder", StringComparison.OrdinalIgnoreCase))
                    continue;
                return trimmed;
            }
            return null;
        }
    }
}
