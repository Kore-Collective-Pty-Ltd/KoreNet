using Microsoft.Extensions.Caching.Memory;
using Microsoft.Extensions.Options;
using KoreNet.Config.Options;
using KoreNet.Teams.Services;
using Xunit;
using System.Security.Cryptography;

namespace KoreNet.Teams.Tests.Services;

public class CardTokenSignerTests
{
    private readonly CardTokenSigner _signer;
    private readonly TeamsOptions _options;
    private readonly IMemoryCache _cache;

    public CardTokenSignerTests()
    {
        _options = new TeamsOptions
        {
            CardSecurity = new TeamsCardSecurityOptions
            {
                HmacSecret = "test-secret-key-for-hmac-signing-minimum-32-chars",
                TokenTtlSeconds = 3600
            }
        };

        _cache = new MemoryCache(new MemoryCacheOptions());
        _signer = new CardTokenSigner(Options.Create(_options), _cache);
    }

    [Fact]
    public void SignToken_ReturnsNonEmptyToken()
    {
        var caseId = new Guid(RandomNumberGenerator.GetBytes(16));
        var action = "trace";
        var correlationId = new Guid(RandomNumberGenerator.GetBytes(16));

        var token = _signer.SignToken(caseId, action, correlationId);

        Assert.False(string.IsNullOrEmpty(token));
    }

    [Fact]
    public void SignToken_ReturnsDifferentTokensForDifferentInputs()
    {
        var caseId1 = new Guid(RandomNumberGenerator.GetBytes(16));
        var caseId2 = new Guid(RandomNumberGenerator.GetBytes(16));
        var action = "trace";
        var correlationId = new Guid(RandomNumberGenerator.GetBytes(16));

        var token1 = _signer.SignToken(caseId1, action, correlationId);
        var token2 = _signer.SignToken(caseId2, action, correlationId);

        Assert.NotEqual(token1, token2);
    }

    [Fact]
    public void VerifyToken_ReturnsTrueForValidToken()
    {
        var caseId = new Guid(RandomNumberGenerator.GetBytes(16));
        var action = "trace";
        var correlationId = new Guid(RandomNumberGenerator.GetBytes(16));

        var token = _signer.SignToken(caseId, action, correlationId);
        var result = _signer.VerifyToken(token, caseId, action, correlationId);

        Assert.True(result);
    }

    [Fact]
    public void VerifyToken_ReturnsFalseForWrongCaseId()
    {
        var caseId = new Guid(RandomNumberGenerator.GetBytes(16));
        var wrongCaseId = new Guid(RandomNumberGenerator.GetBytes(16));
        var action = "trace";
        var correlationId = new Guid(RandomNumberGenerator.GetBytes(16));

        var token = _signer.SignToken(caseId, action, correlationId);
        var result = _signer.VerifyToken(token, wrongCaseId, action, correlationId);

        Assert.False(result);
    }

    [Fact]
    public void VerifyToken_ReturnsFalseForWrongAction()
    {
        var caseId = new Guid(RandomNumberGenerator.GetBytes(16));
        var action = "trace";
        var wrongAction = "escalate";
        var correlationId = new Guid(RandomNumberGenerator.GetBytes(16));

        var token = _signer.SignToken(caseId, action, correlationId);
        var result = _signer.VerifyToken(token, caseId, wrongAction, correlationId);

        Assert.False(result);
    }

    [Fact]
    public void VerifyToken_ReturnsFalseForTamperedToken()
    {
        var caseId = new Guid(RandomNumberGenerator.GetBytes(16));
        var action = "trace";
        var correlationId = new Guid(RandomNumberGenerator.GetBytes(16));

        var token = _signer.SignToken(caseId, action, correlationId);
        var tamperedToken = token + "tampered";
        var result = _signer.VerifyToken(tamperedToken, caseId, action, correlationId);

        Assert.False(result);
    }

    [Fact]
    public void VerifyToken_ReturnsFalseForEmptyToken()
    {
        var caseId = new Guid(RandomNumberGenerator.GetBytes(16));
        var action = "trace";
        var correlationId = new Guid(RandomNumberGenerator.GetBytes(16));

        var result = _signer.VerifyToken("", caseId, action, correlationId);

        Assert.False(result);
    }

    [Fact]
    public void VerifyToken_ReturnsFalseForReplayedToken()
    {
        var caseId = new Guid(RandomNumberGenerator.GetBytes(16));
        var action = "trace";
        var correlationId = new Guid(RandomNumberGenerator.GetBytes(16));

        var token = _signer.SignToken(caseId, action, correlationId);
        
        // First verification should succeed
        var firstResult = _signer.VerifyToken(token, caseId, action, correlationId);
        Assert.True(firstResult);

        // Second verification (replay) should fail
        var secondResult = _signer.VerifyToken(token, caseId, action, correlationId);
        Assert.False(secondResult);
    }
}
