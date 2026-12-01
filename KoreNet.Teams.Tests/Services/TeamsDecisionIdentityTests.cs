using System.Security.Claims;
using System.Text.Json;
using KoreNet.Teams.Services;
using KoreNet.Config.Options;
using KoreNet.Shared.Teams.Interfaces;
using KoreNet.Shared.Teams.DTOs;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging.Abstractions;
using Microsoft.Extensions.Options;
using Moq;
using Teams.Integration.Module.Controllers;
using Teams.Integration.Module.Services;
using Xunit;

namespace KoreNet.Teams.Tests.Services;

public sealed class TeamsDecisionIdentityTests
{
    private const string ActorId = "11111111-1111-4111-8111-111111111111";

    [Theory]
    [InlineData("tenant", "access_as_user", "user", true)]
    [InlineData("other", "access_as_user", "user", false)]
    [InlineData("tenant", "other_scope", "user", false)]
    [InlineData("tenant", "", "app", false)]
    [InlineData("tenant", "access_as_user", "app", false)]
    public void BridgeRequiresTenantBoundDelegatedScope(string tenant, string scope, string identityType, bool expected)
    {
        var tenantId = "22222222-2222-4222-8222-222222222222";
        var principal = new ClaimsPrincipal(new ClaimsIdentity(new[] { new Claim("oid", ActorId),
            new Claim("tid", tenant == "tenant" ? tenantId : ActorId), new Claim("scp", scope),
            new Claim("idtyp", identityType) }, "test"));
        Assert.Equal(expected, TeamsApprovalAuthentication.IsDelegatedUser(principal, tenantId, "access_as_user"));
    }

    [Fact]
    public async Task PublisherPreservesPersistedApprovalCorrelation()
    {
        var caseDto = new TeamsCaseDto { Id = Guid.NewGuid() };
        var approval = new TeamsApprovalDto { Id = Guid.NewGuid(), CaseId = caseDto.Id, CorrelationId = Guid.NewGuid() };
        var signer = new Mock<ICardTokenSigner>(MockBehavior.Strict);
        signer.Setup(service => service.CreateApprovalToken(approval)).Returns("bound-card");
        var client = new Mock<ITeamsClient>();
        string? postedCard = null;
        client.Setup(service => service.PostAdaptiveCardAsync(It.IsAny<string>(), It.IsAny<string>(),
                It.IsAny<string>(), It.IsAny<string>(), It.IsAny<CancellationToken>()))
            .Callback<string, string, string, string, CancellationToken>((team, channel, card, text, cancellation) => postedCard = card)
            .ReturnsAsync(new TeamsMessagePostResponse { Success = true, MessageId = "test-message" });
        var publisher = new ProactiveMessagingService(NullLogger<ProactiveMessagingService>.Instance,
            Options.Create(new TeamsOptions()), client.Object, Mock.Of<ITeamsMessageComposer>(),
            new AdaptiveCardFactory(NullLogger<AdaptiveCardFactory>.Instance), signer.Object, Mock.Of<ITeamsRoutingPolicy>());

        var result = await publisher.SendApprovalRequestAsync(caseDto, approval);

        Assert.True(result.Success);
        Assert.Equal(approval.CorrelationId, result.CorrelationId);
        using var cardDocument = JsonDocument.Parse(postedCard!);
        foreach (var cardAction in cardDocument.RootElement.GetProperty("actions").EnumerateArray())
            Assert.Equal(approval.CorrelationId, cardAction.GetProperty("data").GetProperty("correlationId").GetGuid());
    }

    private static TeamsWebhookController Controller(ClaimsPrincipal user, Mock<ICardTokenSigner> signer,
        IApprovalService? approvals = null, IRbacEvaluator? rbac = null)
    {
        return new TeamsWebhookController(
            NullLogger<TeamsWebhookController>.Instance,
            Options.Create(new TeamsOptions()),
            Mock.Of<ICaseService>(), approvals ?? Mock.Of<IApprovalService>(), Mock.Of<IAuditWriter>(),
            signer.Object, rbac ?? Mock.Of<IRbacEvaluator>(), Mock.Of<ITeamsClient>(),
            Mock.Of<ITeamsMessageComposer>(), new AdaptiveCardFactory(NullLogger<AdaptiveCardFactory>.Instance),
            Mock.Of<ICaseStateMachine>(), Mock.Of<ILickSignatureVerifier>(), Mock.Of<IAgentMemoryStore>(),
            Mock.Of<IM365ApprovalService>())
        {
            ControllerContext = new ControllerContext { HttpContext = new DefaultHttpContext { User = user } }
        };
    }

    [Theory]
    [InlineData("approve", false, ActorId)]
    [InlineData("reject", false, ActorId)]
    [InlineData("APPROVE", true, "22222222-2222-4222-8222-222222222222")]
    [InlineData("REJECT", true, "invalid")]
    public async Task RefusesUnauthenticatedOrMismatchedActorBeforeTokenProcessing(
        string actionName, bool authenticated, string submittedActor)
    {
        var identity = new ClaimsIdentity(new[] { new Claim("oid", ActorId) }, authenticated ? "test" : null);
        var signer = new Mock<ICardTokenSigner>(MockBehavior.Strict);
        var controller = Controller(new ClaimsPrincipal(identity), signer);
        var action = new TeamsCardActionDto { Action = actionName, ActorAadId = submittedActor,
            ActorGroups = new[] { "APPROVER_TREASURY" }, CorrelationId = Guid.NewGuid() };

        var response = Assert.IsType<ObjectResult>(await controller.HandleCardAction(action));

        Assert.Equal(403, response.StatusCode);
        signer.VerifyNoOtherCalls();
    }

    [Theory]
    [InlineData("approve")]
    [InlineData("reject")]
    public async Task UsesOnlyAuthenticatedGroupAndNameClaims(string actionName)
    {
        var identity = new ClaimsIdentity(new[] { new Claim("oid", ActorId),
            new Claim("groups", "trusted-group"), new Claim("name", "Authenticated name") }, "test");
        var signer = new Mock<ICardTokenSigner>();
        signer.Setup(service => service.VerifyApprovalToken(It.IsAny<string>(), It.IsAny<TeamsApprovalDto>(), It.IsAny<Guid>()))
            .Returns(new CardTokenVerificationResponse { IsValid = false, Error = "test stop before decision" });
        var controller = Controller(new ClaimsPrincipal(identity), signer);
        var action = new TeamsCardActionDto { Action = actionName, ActorAadId = ActorId,
            ActorDisplayName = "Forged name", ActorGroups = new[] { "forged-group" },
            CorrelationId = Guid.NewGuid(), CardToken = "test-token" };

        Assert.IsType<BadRequestObjectResult>(await controller.HandleCardAction(action));

        Assert.Equal(new[] { "trusted-group" }, action.ActorGroups);
        Assert.Equal("Authenticated name", action.ActorDisplayName);
    }

    [Theory]
    [InlineData("trace")]
    [InlineData("execute")]
    [InlineData("approve")]
    public async Task UnrelatedTokenCannotAuthorizeDecision(string tokenAction)
    {
        var signer = new Mock<ICardTokenSigner>();
        signer.Setup(service => service.VerifyApprovalToken(It.IsAny<string>(), It.IsAny<TeamsApprovalDto>(), It.IsAny<Guid>())).Returns(new CardTokenVerificationResponse
        {
            IsValid = true, Payload = new CardTokenPayload { CaseId = Guid.NewGuid().ToString(),
                CorrelationId = Guid.NewGuid().ToString(), Action = tokenAction }
        });
        var controller = Controller(new ClaimsPrincipal(new ClaimsIdentity(new[] { new Claim("oid", ActorId) }, "test")), signer);
        Assert.IsType<BadRequestObjectResult>(await controller.HandleCardAction(new TeamsCardActionDto
        {
            Action = "APPROVE", ActorAadId = ActorId, CaseId = Guid.NewGuid(), ApprovalId = Guid.NewGuid(),
            CorrelationId = Guid.NewGuid(), CardToken = "test-token"
        }));
    }

    [Theory]
    [InlineData("approve", 1, false)]
    [InlineData("reject", 2, false)]
    [InlineData("approve", 1, true)]
    [InlineData("reject", 2, true)]
    public async Task BoundAuthenticatedCardRecordsTheChosenDecision(string actionName, int decision, bool invoke)
    {
        var caseId = Guid.NewGuid();
        var approvalId = Guid.NewGuid();
        var correlationId = Guid.NewGuid();
        var approval = new TeamsApprovalDto { Id = approvalId, CaseId = caseId, CorrelationId = correlationId };
        var factory = new AdaptiveCardFactory(NullLogger<AdaptiveCardFactory>.Instance);
        using var card = JsonDocument.Parse(factory.CreateApprovalCard(
            new TeamsCaseDto { Id = caseId }, approval, "bound-card"));
        Assert.Equal("1.5", card.RootElement.GetProperty("version").GetString());
        foreach (var renderedAction in card.RootElement.GetProperty("actions").EnumerateArray())
            Assert.Equal("Action.Execute", renderedAction.GetProperty("type").GetString());
        var cardAction = card.RootElement.GetProperty("actions").EnumerateArray()
            .Select(element => element.GetProperty("data"))
            .Single(data => data.GetProperty("action").GetString() == actionName);
        var submittedAction = cardAction.Deserialize<TeamsCardActionDto>(
            new JsonSerializerOptions { PropertyNameCaseInsensitive = true })!;
        submittedAction.ActorAadId = ActorId;
        Assert.Equal(correlationId, submittedAction.CorrelationId);
        var signer = new Mock<ICardTokenSigner>();
        signer.Setup(service => service.VerifyApprovalToken("bound-card", approval, Guid.Parse(ActorId))).Returns(new CardTokenVerificationResponse
        {
            IsValid = true, Payload = new CardTokenPayload { CaseId = caseId.ToString(),
                CorrelationId = correlationId.ToString(), Action = "approval" }
        });
        var approvals = new Mock<IApprovalService>();
        approvals.Setup(service => service.GetApprovalAsync(approvalId, It.IsAny<CancellationToken>()))
            .ReturnsAsync(approval);
        approvals.Setup(service => service.RecordDecisionAsync(approvalId, ActorId, "Trusted", "treasury", decision,
            It.IsAny<string?>(), It.IsAny<CancellationToken>())).ReturnsAsync(new TeamsApprovalDecisionDto());
        var rbac = new Mock<IRbacEvaluator>();
        rbac.Setup(service => service.EvaluateAsync(ActorId, It.IsAny<IEnumerable<string>>(), "APPROVER_TREASURY", actionName))
            .ReturnsAsync(new RbacEvaluationResponse { IsAuthorized = true, MatchedRole = "treasury" });
        var controller = Controller(new ClaimsPrincipal(new ClaimsIdentity(new[] { new Claim("oid", ActorId),
            new Claim("name", "Trusted"), new Claim("groups", "trusted-group") }, "test")), signer, approvals.Object, rbac.Object);

        if (invoke)
        {
            submittedAction.ActorAadId = "untrusted-body-actor";
            var activity = JsonSerializer.SerializeToElement(new { type = "invoke", name = "adaptiveCard/action",
                value = new { action = new { type = "Action.Execute", verb = actionName, data = submittedAction } } });
            var response = Assert.IsType<OkObjectResult>(await controller.HandleWebhook(activity));
            var envelope = JsonSerializer.SerializeToElement(response.Value);
            Assert.Equal(200, envelope.GetProperty("statusCode").GetInt32());
            Assert.Equal("application/vnd.microsoft.card.adaptive", envelope.GetProperty("type").GetString());
        }
        else
            Assert.IsType<OkObjectResult>(await controller.HandleCardAction(submittedAction));

        approvals.Verify(service => service.RecordDecisionAsync(approvalId, ActorId, "Trusted", "treasury", decision,
            It.IsAny<string?>(), It.IsAny<CancellationToken>()), Times.Once);
    }

    [Theory]
    [InlineData("approve")]
    [InlineData("reject")]
    public async Task ExecuteInvokeCannotUseBodyIdentityWithoutAuthenticatedUser(string actionName)
    {
        var signer = new Mock<ICardTokenSigner>(MockBehavior.Strict);
        var controller = Controller(new ClaimsPrincipal(new ClaimsIdentity()), signer);
        var activity = JsonSerializer.SerializeToElement(new { type = "invoke", name = "adaptiveCard/action",
            from = new { aadObjectId = ActorId },
            value = new { action = new { type = "Action.Execute", verb = actionName,
                data = new TeamsCardActionDto { Action = actionName, ActorAadId = ActorId } } } });

        var response = Assert.IsType<OkObjectResult>(await controller.HandleWebhook(activity));

        Assert.Equal(403, JsonSerializer.SerializeToElement(response.Value).GetProperty("statusCode").GetInt32());
        signer.VerifyNoOtherCalls();
    }

    [Fact]
    public async Task MalformedExecuteDecisionReturnsErrorEnvelopeWithoutSpendingToken()
    {
        var signer = new Mock<ICardTokenSigner>(MockBehavior.Strict);
        var controller = Controller(new ClaimsPrincipal(new ClaimsIdentity(new[] { new Claim("oid", ActorId) }, "test")), signer);
        var activity = JsonSerializer.SerializeToElement(new { type = "invoke", name = "adaptiveCard/action",
            value = new { action = new { type = "Action.Execute", verb = "approve",
                data = new { action = "approve", caseId = "not-a-guid" } } } });

        var response = Assert.IsType<OkObjectResult>(await controller.HandleWebhook(activity));

        Assert.Equal(400, JsonSerializer.SerializeToElement(response.Value).GetProperty("statusCode").GetInt32());
        signer.VerifyNoOtherCalls();
    }
}