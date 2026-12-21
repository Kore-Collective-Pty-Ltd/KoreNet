using System.Collections.Concurrent;
using Microsoft.Extensions.Options;
using Microsoft.Extensions.Logging.Abstractions;
using KoreNet.Config.Options;
using KoreNet.Shared.Teams.DTOs;
using KoreNet.Teams.Services;
using Xunit;

namespace KoreNet.Teams.Tests.Services;

public class CardTokenSignerTests
{
    private sealed class TestNonceStore : ITeamsCardNonceStore
    {
        private readonly ConcurrentDictionary<string, DateTimeOffset> _entries = new();
        public bool TryConsume(string nonce, DateTimeOffset expiresAt) => _entries.TryAdd(nonce, expiresAt);
        public bool Contains(string nonce) => _entries.TryGetValue(nonce, out var expiresAt) && expiresAt > DateTimeOffset.UtcNow;
        public Task<int> CleanupAsync(CancellationToken cancellationToken) => Task.FromResult(0);
    }

    private readonly CardTokenSigner _signer;
    private readonly TeamsOptions _options;
    private readonly ITeamsCardNonceStore _cache;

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

        _cache = new TestNonceStore();
        _signer = new CardTokenSigner(Options.Create(_options), NullLogger<CardTokenSigner>.Instance, _cache);
    }

    [Fact]
    public void ApprovalCardAllowsDistinctActorsButRejectsEachActorsReplayAcrossInstances()
    {
        var approval = new TeamsApprovalDto { Id = Guid.NewGuid(), CaseId = Guid.NewGuid(),
            CorrelationId = Guid.NewGuid(), ActionHash = new string('a', 64) };
        var token = _signer.CreateApprovalToken(approval);
        var treasuryActor = Guid.NewGuid();
        var complianceActor = Guid.NewGuid();
        Assert.True(_signer.VerifyApprovalToken(token, approval, treasuryActor).IsValid);
        var otherInstance = new CardTokenSigner(Options.Create(_options), NullLogger<CardTokenSigner>.Instance, _cache);
        Assert.False(otherInstance.VerifyApprovalToken(token, approval, treasuryActor).IsValid);
        Assert.True(otherInstance.VerifyApprovalToken(token, approval, complianceActor).IsValid);
        Assert.False(_signer.VerifyApprovalToken(token, approval, complianceActor).IsValid);
    }

    [Theory]
    [InlineData("request")]
    [InlineData("correlation")]
    [InlineData("hash")]
    public void ApprovalMismatchDoesNotConsumeActorsNonce(string changedField)
    {
        var approval = new TeamsApprovalDto { Id = Guid.NewGuid(), CaseId = Guid.NewGuid(),
            CorrelationId = Guid.NewGuid(), ActionHash = new string('a', 64) };
        var token = _signer.CreateApprovalToken(approval);
        var otherApproval = new TeamsApprovalDto { Id = approval.Id, CaseId = approval.CaseId,
            CorrelationId = approval.CorrelationId, ActionHash = approval.ActionHash };
        if (changedField == "request") otherApproval.Id = Guid.NewGuid();
        if (changedField == "correlation") otherApproval.CorrelationId = Guid.NewGuid();
        if (changedField == "hash") otherApproval.ActionHash = new string('b', 64);
        var actor = Guid.NewGuid();
        Assert.False(_signer.VerifyApprovalToken(token, otherApproval, actor).IsValid);
        Assert.True(_signer.VerifyApprovalToken(token, approval, actor).IsValid);
    }

    [Fact]
    public void LegacyOrUnboundTokensCannotAuthorizeApprovalDecisions()
    {
        var approval = new TeamsApprovalDto { Id = Guid.NewGuid(), CaseId = Guid.NewGuid(),
            CorrelationId = Guid.NewGuid(), ActionHash = new string('a', 64) };
        var token = _signer.CreateToken(approval.CaseId, "approval", approval.CorrelationId);
        Assert.False(_signer.VerifyApprovalToken(token, approval, Guid.NewGuid()).IsValid);
        Assert.False(_signer.VerifyApprovalToken(_signer.CreateApprovalToken(approval), approval, Guid.Empty).IsValid);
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
    public void WrongCaseDoesNotSpendTheValidCardNonce()
    {
        var caseId = Guid.NewGuid();
        var token = _signer.CreateToken(caseId, "approve", Guid.NewGuid());
        Assert.False(_signer.VerifyToken(token, Guid.NewGuid(), "approve").IsValid);
        Assert.True(_signer.VerifyToken(token, caseId, "approve").IsValid);
        Assert.False(_signer.VerifyToken(token, caseId, "approve").IsValid);
    }

    [Fact]
    public void MissingSigningKeyFailsClosed()
    {
        _options.CardSecurity.HmacSecret = "";
        Assert.Throws<InvalidOperationException>(() => new CardTokenSigner(Options.Create(_options),
            NullLogger<CardTokenSigner>.Instance, _cache));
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
