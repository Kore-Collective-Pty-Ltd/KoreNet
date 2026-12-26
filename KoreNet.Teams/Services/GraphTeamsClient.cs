using System.Net.Http.Headers;
using System.Text;
using System.Text.Json;
using Azure.Identity;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;
using Microsoft.Graph;
using Microsoft.Graph.Models;
using Microsoft.Graph.Models.ODataErrors;
using KoreNet.Config.Options;
using KoreNet.Shared.Teams.DTOs;
using KoreNet.Shared.Teams.Interfaces;

namespace KoreNet.Teams.Services;

/// <summary>
/// Microsoft Graph-based Teams client implementation.
/// Handles posting messages, replies, and adaptive cards to Teams channels.
/// </summary>
public sealed class GraphTeamsClient : ITeamsClient
{
    private readonly GraphServiceClient _graphClient;
    private readonly TeamsOptions _options;
    private readonly ILogger<GraphTeamsClient> _logger;
    private readonly HttpClient _httpClient;

    public GraphTeamsClient(
        IOptions<TeamsOptions> options,
        ILogger<GraphTeamsClient> logger,
        IHttpClientFactory httpClientFactory)
    {
        _options = options.Value;
        _logger = logger;
        _httpClient = httpClientFactory.CreateClient("GraphTeams");

        var credential = CreateCredential();
        _graphClient = new GraphServiceClient(credential, new[] { "https://graph.microsoft.com/.default" });
    }

    private Azure.Core.TokenCredential CreateCredential()
    {
        var graphOptions = _options.Graph;

        if (graphOptions.UseCertificateAuth && !string.IsNullOrEmpty(graphOptions.CertThumbprint))
        {
            _logger.LogInformation("Using certificate-based authentication with thumbprint: {Thumbprint}", 
                graphOptions.CertThumbprint[..8] + "...");

            return new ClientCertificateCredential(
                graphOptions.TenantId,
                graphOptions.ClientId,
                graphOptions.CertThumbprint);
        }

        if (!string.IsNullOrEmpty(graphOptions.ClientSecret))
        {
            _logger.LogInformation("Using client secret authentication");

            return new ClientSecretCredential(
                graphOptions.TenantId,
                graphOptions.ClientId,
                graphOptions.ClientSecret);
        }

        _logger.LogInformation("Using default Azure credential chain");
        return global::Common.Fabric.Security.AzureCredentialFactory.Create();
    }

    /// <inheritdoc />
    public async Task<TeamsMessagePostResponse> PostMessageAsync(
        string teamId,
        string channelId,
        string content,
        string importance = "normal",
        CancellationToken cancellationToken = default)
    {
        try
        {
            _logger.LogInformation("Posting message to team {TeamId}, channel {ChannelId}", teamId, channelId);

            var chatMessage = new ChatMessage
            {
                Body = new ItemBody
                {
                    ContentType = BodyType.Html,
                    Content = content
                },
                Importance = ParseImportance(importance)
            };

            var result = await _graphClient.Teams[teamId].Channels[channelId].Messages
                .PostAsync(chatMessage, cancellationToken: cancellationToken);

            if (result == null)
            {
                return new TeamsMessagePostResponse
                {
                    Success = false,
                    Error = "Graph API returned null response"
                };
            }

            _logger.LogInformation("Message posted successfully with ID: {MessageId}", result.Id);

            return new TeamsMessagePostResponse
            {
                Success = true,
                MessageId = result.Id ?? string.Empty,
                ThreadId = result.Id ?? string.Empty,
                WebUrl = result.WebUrl
            };
        }
        catch (ODataError oex) when (IsPermanentGraphError(oex))
        {
            _logger.LogError(oex, "Failed to post message to team {TeamId}, channel {ChannelId} (permanent Graph error {Status})", teamId, channelId, oex.ResponseStatusCode);
            return new TeamsMessagePostResponse { Success = false, Error = oex.Error?.Message ?? oex.Message };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to post message to team {TeamId}, channel {ChannelId}", teamId, channelId);
            throw;
        }
    }

    /// <inheritdoc />
    public async Task<TeamsMessagePostResponse> ReplyToThreadAsync(
        string teamId,
        string channelId,
        string parentMessageId,
        string content,
        CancellationToken cancellationToken = default)
    {
        try
        {
            _logger.LogInformation("Replying to thread {ParentMessageId} in team {TeamId}, channel {ChannelId}",
                parentMessageId, teamId, channelId);

            var chatMessage = new ChatMessage
            {
                Body = new ItemBody
                {
                    ContentType = BodyType.Html,
                    Content = content
                }
            };

            var result = await _graphClient.Teams[teamId].Channels[channelId].Messages[parentMessageId].Replies
                .PostAsync(chatMessage, cancellationToken: cancellationToken);

            if (result == null)
            {
                return new TeamsMessagePostResponse
                {
                    Success = false,
                    Error = "Graph API returned null response"
                };
            }

            _logger.LogInformation("Reply posted successfully with ID: {MessageId}", result.Id);

            return new TeamsMessagePostResponse
            {
                Success = true,
                MessageId = result.Id ?? string.Empty,
                ThreadId = parentMessageId,
                WebUrl = result.WebUrl
            };
        }
        catch (ODataError oex) when (IsPermanentGraphError(oex))
        {
            _logger.LogError(oex, "Failed to reply to thread {ParentMessageId} (permanent Graph error {Status})", parentMessageId, oex.ResponseStatusCode);
            return new TeamsMessagePostResponse { Success = false, Error = oex.Error?.Message ?? oex.Message };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to reply to thread {ParentMessageId}", parentMessageId);
            throw;
        }
    }

    /// <inheritdoc />
    public async Task<TeamsMessagePostResponse> PostAdaptiveCardAsync(
        string teamId,
        string channelId,
        string adaptiveCardJson,
        string fallbackText,
        CancellationToken cancellationToken = default)
    {
        try
        {
            _logger.LogInformation("Posting adaptive card to team {TeamId}, channel {ChannelId}", teamId, channelId);

            // Graph renders the card only when the body references the attachment by id.
            var attachmentId = Guid.NewGuid().ToString();

            var attachment = new ChatMessageAttachment
            {
                Id = attachmentId,
                ContentType = "application/vnd.microsoft.card.adaptive",
                Content = adaptiveCardJson
            };

            var chatMessage = new ChatMessage
            {
                Body = new ItemBody
                {
                    ContentType = BodyType.Html,
                    Content = BuildCardBody(attachmentId, fallbackText)
                },
                Attachments = new List<ChatMessageAttachment> { attachment }
            };

            var result = await _graphClient.Teams[teamId].Channels[channelId].Messages
                .PostAsync(chatMessage, cancellationToken: cancellationToken);

            if (result == null)
            {
                return new TeamsMessagePostResponse
                {
                    Success = false,
                    Error = "Graph API returned null response"
                };
            }

            _logger.LogInformation("Adaptive card posted successfully with ID: {MessageId}", result.Id);

            return new TeamsMessagePostResponse
            {
                Success = true,
                MessageId = result.Id ?? string.Empty,
                ThreadId = result.Id ?? string.Empty,
                WebUrl = result.WebUrl
            };
        }
        catch (ODataError oex) when (IsPermanentGraphError(oex))
        {
            _logger.LogError(oex, "Failed to post adaptive card to team {TeamId}, channel {ChannelId} (permanent Graph error {Status})", teamId, channelId, oex.ResponseStatusCode);
            return new TeamsMessagePostResponse { Success = false, Error = oex.Error?.Message ?? oex.Message };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to post adaptive card to team {TeamId}, channel {ChannelId}", teamId, channelId);
            throw;
        }
    }

    /// <inheritdoc />
    public async Task<TeamsMessagePostResponse> ReplyWithAdaptiveCardAsync(
        string teamId,
        string channelId,
        string parentMessageId,
        string adaptiveCardJson,
        string fallbackText,
        CancellationToken cancellationToken = default)
    {
        try
        {
            _logger.LogInformation("Replying with adaptive card to thread {ParentMessageId}", parentMessageId);

            // Graph renders the card only when the body references the attachment by id.
            var attachmentId = Guid.NewGuid().ToString();

            var attachment = new ChatMessageAttachment
            {
                Id = attachmentId,
                ContentType = "application/vnd.microsoft.card.adaptive",
                Content = adaptiveCardJson
            };

            var chatMessage = new ChatMessage
            {
                Body = new ItemBody
                {
                    ContentType = BodyType.Html,
                    Content = BuildCardBody(attachmentId, fallbackText)
                },
                Attachments = new List<ChatMessageAttachment> { attachment }
            };

            var result = await _graphClient.Teams[teamId].Channels[channelId].Messages[parentMessageId].Replies
                .PostAsync(chatMessage, cancellationToken: cancellationToken);

            if (result == null)
            {
                return new TeamsMessagePostResponse
                {
                    Success = false,
                    Error = "Graph API returned null response"
                };
            }

            _logger.LogInformation("Adaptive card reply posted successfully with ID: {MessageId}", result.Id);

            return new TeamsMessagePostResponse
            {
                Success = true,
                MessageId = result.Id ?? string.Empty,
                ThreadId = parentMessageId,
                WebUrl = result.WebUrl
            };
        }
        catch (ODataError oex) when (IsPermanentGraphError(oex))
        {
            _logger.LogError(oex, "Failed to reply with adaptive card to thread {ParentMessageId} (permanent Graph error {Status})", parentMessageId, oex.ResponseStatusCode);
            return new TeamsMessagePostResponse { Success = false, Error = oex.Error?.Message ?? oex.Message };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to reply with adaptive card to thread {ParentMessageId}", parentMessageId);
            throw;
        }
    }

    /// <inheritdoc />
    public async Task<bool> UpdateMessageAsync(
        string teamId,
        string channelId,
        string messageId,
        string content,
        CancellationToken cancellationToken = default)
    {
        try
        {
            _logger.LogInformation("Updating message {MessageId} in team {TeamId}, channel {ChannelId}",
                messageId, teamId, channelId);

            var chatMessage = new ChatMessage
            {
                Body = new ItemBody
                {
                    ContentType = BodyType.Html,
                    Content = content
                }
            };

            await _graphClient.Teams[teamId].Channels[channelId].Messages[messageId]
                .PatchAsync(chatMessage, cancellationToken: cancellationToken);

            _logger.LogInformation("Message {MessageId} updated successfully", messageId);
            return true;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to update message {MessageId}", messageId);
            return false;
        }
    }

    /// <inheritdoc />
    public async Task<ChannelInfo?> GetChannelInfoAsync(
        string teamId,
        string channelId,
        CancellationToken cancellationToken = default)
    {
        try
        {
            var channel = await _graphClient.Teams[teamId].Channels[channelId]
                .GetAsync(cancellationToken: cancellationToken);

            if (channel == null)
            {
                return null;
            }

            return new ChannelInfo
            {
                Id = channel.Id ?? string.Empty,
                DisplayName = channel.DisplayName ?? string.Empty,
                Description = channel.Description,
                WebUrl = channel.WebUrl,
                IsGeneral = channel.DisplayName?.Equals("General", StringComparison.OrdinalIgnoreCase) ?? false
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to get channel info for team {TeamId}, channel {ChannelId}", teamId, channelId);
            return null;
        }
    }

    /// <inheritdoc />
    public async Task<IReadOnlyList<ChannelInfo>> ListChannelsAsync(
        string teamId,
        CancellationToken cancellationToken = default)
    {
        try
        {
            var channels = await _graphClient.Teams[teamId].Channels
                .GetAsync(cancellationToken: cancellationToken);

            if (channels?.Value == null)
            {
                return Array.Empty<ChannelInfo>(); // Production: empty array return
            }

            return channels.Value.Select(c => new ChannelInfo
            {
                Id = c.Id ?? string.Empty,
                DisplayName = c.DisplayName ?? string.Empty,
                Description = c.Description,
                WebUrl = c.WebUrl,
                IsGeneral = c.DisplayName?.Equals("General", StringComparison.OrdinalIgnoreCase) ?? false
            }).ToList();
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Failed to list channels for team {TeamId}", teamId);
            return Array.Empty<ChannelInfo>(); // Production: empty array return
        }
    }

    /// <inheritdoc />
    public async Task<bool> IsHealthyAsync(CancellationToken cancellationToken = default)
    {
        try
        {
            var teamId = _options.Graph.TeamId;
            if (string.IsNullOrEmpty(teamId))
            {
                _logger.LogWarning("Team ID not configured, cannot perform health check");
                return false;
            }

            var team = await _graphClient.Teams[teamId]
                .GetAsync(cancellationToken: cancellationToken);

            return team != null;
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Teams client health check failed");
            return false;
        }
    }

    private static bool IsPermanentGraphError(ODataError error)
        => error.ResponseStatusCode is >= 400 and < 500 and not 429;

    private static ChatMessageImportance? ParseImportance(string importance)
    {
        return importance.ToLowerInvariant() switch
        {
            "high" => ChatMessageImportance.High,
            "urgent" => ChatMessageImportance.Urgent,
            _ => ChatMessageImportance.Normal
        };
    }

    /// <summary>
    /// Builds the HTML body for an Adaptive Card post. Graph only renders the card when
    /// the body references the attachment by the same id carried on the attachment.
    /// </summary>
    private static string BuildCardBody(string attachmentId, string? fallbackText)
    {
        var reference = $"<attachment id=\"{attachmentId}\"></attachment>";
        return string.IsNullOrWhiteSpace(fallbackText)
            ? reference
            : $"{fallbackText}<br/>{reference}";
    }
}
