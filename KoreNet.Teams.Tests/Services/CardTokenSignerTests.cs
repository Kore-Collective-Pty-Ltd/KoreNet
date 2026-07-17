using Microsoft.Extensions.Caching.Memory;
using Microsoft.Extensions.Options;
using Microsoft.Extensions.Logging.Abstractions;
using KoreNet.Config.Options;
using KoreNet.Teams.Services;
using Xunit;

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
        _signer = new CardTokenSigner(Options.Create(_options), NullLogger<CardTokenSigner>.Instance, _cache);
    }

    [Fact]
    public void CreateToken_ReturnsNonEmptyToken()
    {
        var caseId = Guid.NewGuid();
        var action = "trace";
        var correlationId = Guid.NewGuid();

        var token = _signer.CreateToken(caseId, action, correlationId);

        Assert.False(string.IsNullOrEmpty(token));
    }

    [Fact]
    public void CreateToken_ReturnsDifferentTokensForDifferentInputs()
    {
        var caseId1 = Guid.NewGuid();
        var caseId2 = Guid.NewGuid();
        var action = "trace";
        var correlationId = Guid.NewGuid();

        var token1 = _signer.CreateToken(caseId1, action, correlationId);
        var token2 = _signer.CreateToken(caseId2, action, correlationId);

        Assert.NotEqual(token1, token2);
    }

    [Fact]
    public void VerifyToken_ReturnsValidForValidToken()
    {
        var caseId = Guid.NewGuid();
        var action = "trace";
        var correlationId = Guid.NewGuid();

        var token = _signer.CreateToken(caseId, action, correlationId);
        var result = _signer.VerifyToken(token, caseId, action);

        Assert.True(result.IsValid);
    }

    [Fact]
    public void VerifyToken_ReturnsInvalidForWrongCaseId()
    {
        var caseId = Guid.NewGuid();
        var wrongCaseId = Guid.NewGuid();
        var action = "trace";
        var correlationId = Guid.NewGuid();

        var token = _signer.CreateToken(caseId, action, correlationId);
        var result = _signer.VerifyToken(token, wrongCaseId, action);

        Assert.False(result.IsValid);
    }

    [Fact]
    public void VerifyToken_ReturnsInvalidForWrongAction()
    {
        var caseId = Guid.NewGuid();
        var action = "trace";
        var wrongAction = "escalate";
        var correlationId = Guid.NewGuid();

        var token = _signer.CreateToken(caseId, action, correlationId);
        var result = _signer.VerifyToken(token, caseId, wrongAction);

        Assert.False(result.IsValid);
    }

    [Fact]
    public void VerifyToken_ReturnsFalseForTamperedToken()
    {
        var caseId = Guid.NewGuid();
        var action = "trace";
        var correlationId = Guid.NewGuid();

        var token = _signer.CreateToken(caseId, action, correlationId);
        var tamperedToken = token + "tampered";
        var result = _signer.VerifyToken(tamperedToken, caseId, action);

        Assert.False(result.IsValid);
    }

    [Fact]
    public void VerifyToken_ReturnsInvalidForEmptyToken()
    {
        var caseId = Guid.NewGuid();
        var action = "trace";

        var result = _signer.VerifyToken("", caseId, action);

        Assert.False(result.IsValid);
    }

    [Fact]
    public void VerifyToken_ReturnsFalseForReplayedToken()
    {
        var caseId = Guid.NewGuid();
        var action = "trace";
        var correlationId = Guid.NewGuid();

        var token = _signer.CreateToken(caseId, action, correlationId);
        
        // First verification should succeed
        var firstResult = _signer.VerifyToken(token, caseId, action);
        Assert.True(firstResult.IsValid);

        // Second verification (replay) should fail
        var secondResult = _signer.VerifyToken(token, caseId, action);
        Assert.False(secondResult.IsValid);
    }
}
