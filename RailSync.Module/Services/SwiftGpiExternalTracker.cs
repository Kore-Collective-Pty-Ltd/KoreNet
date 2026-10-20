using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace RailSync.Module.Services
{
  public interface ISwiftGpiExternalTracker
  {
    Task<UetrTrackerStatus> QueryAsync(Guid uetr, string rail, CancellationToken ct = default);
  }

  /// <summary>
  /// Live SWIFT GPI tracker [byte 0x97] no simulated ACSC. Fail-closed when API key missing.
  /// </summary>
  public sealed class SwiftGpiExternalTracker : ISwiftGpiExternalTracker
  {
    private readonly ILogger<SwiftGpiExternalTracker> _logger;
    private readonly IConfiguration _configuration;
    private readonly IHttpClientFactory _httpClientFactory;
    private static readonly JsonSerializerOptions JsonOpts = new() { PropertyNameCaseInsensitive = true };

    public SwiftGpiExternalTracker(
      ILogger<SwiftGpiExternalTracker> logger,
      IConfiguration configuration,
      IHttpClientFactory httpClientFactory)
    {
      _logger = logger;
      _configuration = configuration;
      _httpClientFactory = httpClientFactory;
    }

    public async Task<UetrTrackerStatus> QueryAsync(Guid uetr, string rail, CancellationToken ct = default)
    {
      var result = new UetrTrackerStatus
      {
        Uetr = uetr,
        Rail = rail,
        QueriedAt = DateTime.UtcNow,
        IsSimulated = false,
        TrackerAvailable = false,
      };

      if (!string.Equals(rail, "SWIFT", StringComparison.OrdinalIgnoreCase))
      {
        result.Status = "UNSUPPORTED_RAIL";
        result.Description = $"External tracker not implemented for rail {rail}";
        result.TrackerSource = "NONE";
        return result;
      }

      var apiKey = _configuration["SwiftGpi:ApiKey"]
        ?? Environment.GetEnvironmentVariable("SWIFT_GPI_API_KEY");
      if (string.IsNullOrWhiteSpace(apiKey))
      {
        _logger.LogWarning(
          "SWIFT GPI: ApiKey not configured [byte 0x97] returning NOT_CONFIGURED (no simulation) for UETR {Uetr}",
          uetr);
        result.Status = "NOT_CONFIGURED";
        result.Description =
          "SWIFT GPI tracker API key not configured (SwiftGpi:ApiKey). Simulated ACSC responses are disabled.";
        result.TrackerSource = "NONE";
        return result;
      }

      // api.swift.com requires an OAuth2 access token minted from the consumer
      // key/secret pair of a developer-portal app subscribed to the gpi tracker
      // product. A raw consumer key sent as Bearer is rejected with SwAP502 401.
      // When a consumer secret is configured we exchange it for an access token
      // (cached until expiry); otherwise we fall back to sending the key as
      // Bearer for environments that store a pre-minted token in ApiKey.
      var consumerSecret = _configuration["SwiftGpi:ApiSecret"]
        ?? _configuration["SwiftGpi:ConsumerSecret"]
        ?? Environment.GetEnvironmentVariable("SWIFT_GPI_API_SECRET")
        ?? Environment.GetEnvironmentVariable("SWIFT_GPI_CONSUMER_SECRET");
      var consumerKey = _configuration["SwiftGpi:ConsumerKey"]
        ?? Environment.GetEnvironmentVariable("SWIFT_GPI_CONSUMER_KEY")
        ?? apiKey;

      string bearerToken;
      if (!string.IsNullOrWhiteSpace(consumerSecret))
      {
        var token = await GetAccessTokenAsync(consumerKey, consumerSecret, ct).ConfigureAwait(false);
        if (token is null)
        {
          result.Status = "GPI_AUTH_FAILED";
          result.Description =
            "SWIFT OAuth token exchange failed — check SwiftGpi consumer key/secret pair";
          result.TrackerSource = "SWIFT_GPI_LIVE";
          result.TrackerAvailable = true;
          return result;
        }
        bearerToken = token;
      }
      else
      {
        bearerToken = apiKey;
      }

      var gpiApiUrl = (_configuration["SwiftGpi:ApiUrl"] ?? "https://gpi-tracker.swift.com/api/v1").TrimEnd('/');
      // ApiUrl may be a full {UETR} template (e.g. gpi-tracker-base-url:
      // "…/payment-transactions/{UETR}") or a base URL we append /payments/ to.
      var trackerUrl = gpiApiUrl.Contains("{uetr}", StringComparison.OrdinalIgnoreCase)
        ? gpiApiUrl.Replace("{uetr}", uetr.ToString("D"), StringComparison.OrdinalIgnoreCase)
        : $"{gpiApiUrl}/payments/{uetr:D}";
      var client = _httpClientFactory.CreateClient("SwiftGpi");
      var request = new HttpRequestMessage(HttpMethod.Get, trackerUrl);
      request.Headers.TryAddWithoutValidation("Authorization", $"Bearer {bearerToken}");
      request.Headers.TryAddWithoutValidation("Accept", "application/json");

      try
      {
        var response = await client.SendAsync(request, ct).ConfigureAwait(false);
        result.TrackerAvailable = true;
        result.TrackerSource = "SWIFT_GPI_LIVE";

        if (!response.IsSuccessStatusCode)
        {
          result.Status = "GPI_QUERY_FAILED";
          result.Description = $"SWIFT GPI HTTP {(int)response.StatusCode}";
          return result;
        }

        var content = await response.Content.ReadAsStringAsync(ct).ConfigureAwait(false);
        using var doc = JsonDocument.Parse(content);
        var root = doc.RootElement;
        var status = root.TryGetProperty("status", out var s) ? s.GetString() : null;
        var lastUpdated = root.TryGetProperty("lastUpdated", out var lu) ? lu.GetString() : null;

        result.Status = string.IsNullOrWhiteSpace(status) ? "UNKNOWN" : status!;
        result.Description = GpiStatusDescription(result.Status);
        if (DateTime.TryParse(lastUpdated, out var dt))
          result.LastUpdated = dt;
        else
          result.LastUpdated = DateTime.UtcNow;

        return result;
      }
      catch (Exception ex)
      {
        _logger.LogError(ex, "SWIFT GPI query failed for UETR {Uetr}", uetr);
        result.Status = "GPI_QUERY_ERROR";
        result.Description = ex.Message;
        result.TrackerSource = "SWIFT_GPI_LIVE";
        result.TrackerAvailable = true;
        return result;
      }
    }

    private static string? _cachedToken;
    private static DateTimeOffset _cachedTokenExpiry = DateTimeOffset.MinValue;
    private static readonly SemaphoreSlim TokenLock = new(1, 1);

    /// <summary>
    /// Exchange the developer-portal consumer key/secret for an OAuth2 access
    /// token at the SWIFT token endpoint. Tokens are cached until shortly
    /// before their expiry.
    /// </summary>
    private async Task<string?> GetAccessTokenAsync(
      string consumerKey, string consumerSecret, CancellationToken ct)
    {
      if (_cachedToken is not null && DateTimeOffset.UtcNow < _cachedTokenExpiry)
        return _cachedToken;

      await TokenLock.WaitAsync(ct).ConfigureAwait(false);
      try
      {
        if (_cachedToken is not null && DateTimeOffset.UtcNow < _cachedTokenExpiry)
          return _cachedToken;

        var tokenUrl = (_configuration["SwiftGpi:TokenUrl"]
          ?? Environment.GetEnvironmentVariable("SWIFT_GPI_TOKEN_URL")
          ?? "https://api.swift.com/oauth2/v1/oauth/token").Trim();

        var client = _httpClientFactory.CreateClient("SwiftGpi");
        var tokenRequest = new HttpRequestMessage(HttpMethod.Post, tokenUrl)
        {
          Content = new FormUrlEncodedContent(new Dictionary<string, string>
          {
            ["grant_type"] = "client_credentials",
            ["client_id"] = consumerKey,
            ["client_secret"] = consumerSecret,
          }),
        };
        tokenRequest.Headers.TryAddWithoutValidation("Accept", "application/json");

        var response = await client.SendAsync(tokenRequest, ct).ConfigureAwait(false);
        if (!response.IsSuccessStatusCode)
        {
          var errBody = await response.Content.ReadAsStringAsync(ct).ConfigureAwait(false);
          _logger.LogWarning(
            "SWIFT GPI OAuth token exchange returned HTTP {Status}: {Body}",
            (int)response.StatusCode, errBody);
          return null;
        }

        var content = await response.Content.ReadAsStringAsync(ct).ConfigureAwait(false);
        using var doc = JsonDocument.Parse(content);
        var root = doc.RootElement;
        var accessToken = root.TryGetProperty("access_token", out var at) ? at.GetString() : null;
        if (string.IsNullOrWhiteSpace(accessToken))
          return null;

        var expiresIn = root.TryGetProperty("expires_in", out var ei) && ei.TryGetInt32(out var secs)
          ? secs
          : 3600;
        _cachedToken = accessToken;
        _cachedTokenExpiry = DateTimeOffset.UtcNow.AddSeconds(Math.Max(60, expiresIn - 120));
        return _cachedToken;
      }
      catch (Exception ex)
      {
        _logger.LogError(ex, "SWIFT GPI OAuth token exchange failed");
        return null;
      }
      finally
      {
        TokenLock.Release();
      }
    }

    private static string GpiStatusDescription(string status) =>
      status.ToUpperInvariant() switch
      {
        "ACSP" => "Accepted Settlement In Process",
        "ACCC" => "Accepted Settlement Completed",
        "RJCT" => "Rejected",
        "PDNG" => "Pending",
        "CANC" => "Cancelled",
        _ => status,
      };
  }

  internal sealed class NoOpSwiftGpiExternalTracker : ISwiftGpiExternalTracker
  {
    public Task<UetrTrackerStatus> QueryAsync(Guid uetr, string rail, CancellationToken ct = default)
    {
      return Task.FromResult(new UetrTrackerStatus
      {
        Uetr = uetr,
        Rail = rail,
        Status = "NOT_CONFIGURED",
        Description = "GPI tracker service not registered",
        TrackerSource = "NONE",
        IsSimulated = false,
        TrackerAvailable = false,
        QueriedAt = DateTime.UtcNow,
      });
    }
  }
}
