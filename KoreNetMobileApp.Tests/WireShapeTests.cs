using System.Text.Json;
using KoreNetMobileApp.Models;
using Xunit;

namespace KoreNetMobileApp.Tests;

/// <summary>
/// Wire-shape contract tests against the verified live KoreNet API surface
/// (probed 2026-10-03). These pin the envelope and field names the client
/// must honour — if the backend contract changes, these tests should fail
/// rather than silently rendering empty data.
/// </summary>
public class WireShapeTests
{
    private static readonly JsonSerializerOptions Options = new() { PropertyNameCaseInsensitive = true };

    [Fact]
    public void VaultListResponse_DeserializesVerifiedEnvelope()
    {
        const string json = """
        {
          "totalCount": 2,
          "page": 1,
          "pageSize": 50,
          "vaults": [
            {
              "vaultId": "vlt-001",
              "vaultName": "Treasury Vault",
              "balance": 1250.75,
              "currency": "ZAR",
              "owner": "kore-ops",
              "issuedCards": ["card-1"],
              "pairedWallets": [],
              "createdAt": "2026-09-01T10:00:00Z"
            },
            {
              "vaultId": "vlt-002",
              "vaultName": "Operations Vault",
              "balance": 0,
              "currency": "USD",
              "owner": "kore-ops",
              "issuedCards": [],
              "pairedWallets": [],
              "createdAt": "2026-09-02T10:00:00Z"
            }
          ]
        }
        """;

        var envelope = JsonSerializer.Deserialize<VaultListResponse>(json, Options);

        Assert.NotNull(envelope);
        Assert.Equal(2, envelope!.TotalCount);
        Assert.Equal(2, envelope.Vaults.Count);
        Assert.Equal("vlt-001", envelope.Vaults[0].VaultId);
        Assert.Equal("Treasury Vault", envelope.Vaults[0].Name);
        Assert.Equal("kore-ops", envelope.Vaults[0].Owner);
        Assert.Single(envelope.Vaults[0].IssuedCards);
        Assert.Equal(1250.75m, envelope.Vaults[0].Balance);
    }

    [Fact]
    public void AuthenticationRequest_SerializesUsernameNotEmail()
    {
        var json = JsonSerializer.Serialize(new AuthenticationRequest
        {
            Username = "operator@kore.net",
            Password = "secret"
        });

        using var doc = JsonDocument.Parse(json);
        Assert.True(doc.RootElement.TryGetProperty("username", out _));
        Assert.False(doc.RootElement.TryGetProperty("email", out _));
    }

    [Fact]
    public void AuthenticationResponse_ParsesSnakeCaseTokenFields()
    {
        const string json = """
        {
          "access_token": "eyJhbGciOi...",
          "refresh_token": "rt-123",
          "expires_in": 3600
        }
        """;

        var response = JsonSerializer.Deserialize<AuthenticationResponse>(json, Options);

        Assert.NotNull(response);
        Assert.Equal("eyJhbGciOi...", response!.EffectiveToken);
        Assert.Equal("rt-123", response.RefreshToken);
        Assert.Equal(3600, response.ExpiresIn);
    }

    [Fact]
    public void AuthenticationResponse_ParsesCamelCaseFallback()
    {
        const string json = """{ "token": "tok-abc", "refreshToken": "rt-xyz" }""";

        var response = JsonSerializer.Deserialize<AuthenticationResponse>(json, Options);

        Assert.NotNull(response);
        Assert.Equal("tok-abc", response!.EffectiveToken);
        Assert.Equal("rt-xyz", response.RefreshToken);
    }

    [Fact]
    public void AuthenticationResponse_EmptyTokenDetected()
    {
        const string json = """{ "detail": "Invalid credentials" }""";

        var response = JsonSerializer.Deserialize<AuthenticationResponse>(json, Options);

        Assert.NotNull(response);
        Assert.Equal(string.Empty, response!.EffectiveToken);
    }
}
