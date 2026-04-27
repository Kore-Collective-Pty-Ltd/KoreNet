using System.IdentityModel.Tokens.Jwt;
using System.Security.Claims;
using Microsoft.Bot.Builder;
using Microsoft.Bot.Builder.Integration.AspNet.Core;
using Microsoft.Bot.Connector.Authentication;
using Microsoft.Bot.Schema;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace MSTeamsNotification.Module.Services;

/// <summary>
/// Custom BotFrameworkAuthentication that supports multiple bot identities.
/// Each bot agent has its own Azure AD app registration with unique credentials.
/// Incoming requests are routed to the correct authentication context based on JWT audience.
/// </summary>
public class MultiBotAuthentication : BotFrameworkAuthentication
{
    private readonly Dictionary<string, BotFrameworkAuthentication> _authInstances = new(StringComparer.OrdinalIgnoreCase);
    private readonly BotFrameworkAuthentication _defaultAuth;
    private readonly ILogger<MultiBotAuthentication> _logger;

    public MultiBotAuthentication(
        IConfiguration configuration,
        IHttpClientFactory httpClientFactory,
        ILogger<MultiBotAuthentication> logger)
    {
        _logger = logger;
        var tenantId = configuration["MicrosoftAppTenantId"] ?? "";

        // Load default (ops bot) credentials
        var defaultAppId = configuration["MicrosoftAppId"] ?? "";
        var defaultAppPassword = ResolveSecret(configuration["MicrosoftAppPassword"]);
        if (!string.IsNullOrEmpty(defaultAppId))
        {
            var auth = CreateAuthInstance(defaultAppId, defaultAppPassword, tenantId, httpClientFactory);
            _authInstances[defaultAppId] = auth;
            _defaultAuth = auth;
            _logger.LogInformation("Registered default bot: {AppId}", defaultAppId);
        }

        // Load agent bot credentials from BotAgents configuration section
        var agentsSection = configuration.GetSection("BotAgents");
        foreach (var agent in agentsSection.GetChildren())
        {
            var appId = agent["AppId"];
            var appPassword = ResolveSecret(agent["AppPassword"]);
            if (!string.IsNullOrEmpty(appId) && !string.IsNullOrEmpty(appPassword) && !_authInstances.ContainsKey(appId))
            {
                _authInstances[appId] = CreateAuthInstance(appId, appPassword, tenantId, httpClientFactory);
                _logger.LogInformation("Registered bot agent: {AgentName} ({AppId})", agent.Key, appId);
            }
        }

        _defaultAuth ??= _authInstances.Values.FirstOrDefault()
            ?? throw new InvalidOperationException("No bot credentials configured. Set MicrosoftAppId/MicrosoftAppPassword or BotAgents section.");

        _logger.LogInformation("MultiBotAuthentication initialized with {Count} bot(s)", _authInstances.Count);
    }

    public override async Task<AuthenticateRequestResult> AuthenticateRequestAsync(
        Activity activity, string authHeader, CancellationToken cancellationToken)
    {
        var targetAppId = ExtractAudienceFromToken(authHeader);

        if (targetAppId != null && _authInstances.TryGetValue(targetAppId, out var auth))
        {
            _logger.LogDebug("Authenticating request for bot {AppId}", targetAppId);
            return await auth.AuthenticateRequestAsync(activity, authHeader, cancellationToken);
        }

        _logger.LogWarning("No matching bot for audience {Audience}, falling back to default", targetAppId);
        return await _defaultAuth.AuthenticateRequestAsync(activity, authHeader, cancellationToken);
    }

    public override Task<AuthenticateRequestResult> AuthenticateStreamingRequestAsync(
        string authHeader, string channelIdHeader, CancellationToken cancellationToken)
    {
        var targetAppId = ExtractAudienceFromToken(authHeader);

        if (targetAppId != null && _authInstances.TryGetValue(targetAppId, out var auth))
        {
            return auth.AuthenticateStreamingRequestAsync(authHeader, channelIdHeader, cancellationToken);
        }

        return _defaultAuth.AuthenticateStreamingRequestAsync(authHeader, channelIdHeader, cancellationToken);
    }

    public override ConnectorFactory CreateConnectorFactory(ClaimsIdentity claimsIdentity)
    {
        var appId = ExtractAppIdFromClaims(claimsIdentity);

        if (appId != null && _authInstances.TryGetValue(appId, out var auth))
        {
            return auth.CreateConnectorFactory(claimsIdentity);
        }

        return _defaultAuth.CreateConnectorFactory(claimsIdentity);
    }

    public override Task<UserTokenClient> CreateUserTokenClientAsync(
        ClaimsIdentity claimsIdentity, CancellationToken cancellationToken)
    {
        var appId = ExtractAppIdFromClaims(claimsIdentity);

        if (appId != null && _authInstances.TryGetValue(appId, out var auth))
        {
            return auth.CreateUserTokenClientAsync(claimsIdentity, cancellationToken);
        }

        return _defaultAuth.CreateUserTokenClientAsync(claimsIdentity, cancellationToken);
    }

    /// <summary>
    /// Returns true if the given app ID is registered as a valid bot.
    /// </summary>
    public bool IsRegisteredBot(string appId) => _authInstances.ContainsKey(appId);

    /// <summary>
    /// Gets all registered bot app IDs.
    /// </summary>
    public IReadOnlyCollection<string> RegisteredBotIds => _authInstances.Keys.ToList().AsReadOnly();

    private static BotFrameworkAuthentication CreateAuthInstance(
        string appId, string appPassword, string tenantId, IHttpClientFactory httpClientFactory)
    {
        var config = new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["MicrosoftAppId"] = appId,
                ["MicrosoftAppPassword"] = appPassword,
                ["MicrosoftAppType"] = "SingleTenant",
                ["MicrosoftAppTenantId"] = tenantId
            })
            .Build();

        return new ConfigurationBotFrameworkAuthentication(config, httpClientFactory: httpClientFactory);
    }

    private static string? ExtractAudienceFromToken(string? authHeader)
    {
        if (string.IsNullOrEmpty(authHeader) || !authHeader.StartsWith("Bearer ", StringComparison.OrdinalIgnoreCase))
            return null;

        try
        {
            var token = authHeader.Substring(7);
            var handler = new JwtSecurityTokenHandler();
            if (!handler.CanReadToken(token))
                return null;

            var jwt = handler.ReadJwtToken(token);
            return jwt.Audiences?.FirstOrDefault();
        }
        catch
        {
            return null;
        }
    }

    private static string? ExtractAppIdFromClaims(ClaimsIdentity? claimsIdentity)
    {
        if (claimsIdentity == null) return null;

        return claimsIdentity.FindFirst(AuthenticationConstants.AudienceClaim)?.Value
            ?? claimsIdentity.FindFirst("aud")?.Value
            ?? claimsIdentity.FindFirst("appid")?.Value;
    }

    private static string ResolveSecret(string? value)
    {
        if (string.IsNullOrWhiteSpace(value))
            return string.Empty;

        var trimmed = value.Trim();
        if (trimmed.StartsWith("${", StringComparison.Ordinal) &&
            trimmed.EndsWith("}", StringComparison.Ordinal) &&
            trimmed.Length > 3)
        {
            var envVar = trimmed[2..^1];
            return Environment.GetEnvironmentVariable(envVar) ?? string.Empty;
        }

        return trimmed;
    }
}
