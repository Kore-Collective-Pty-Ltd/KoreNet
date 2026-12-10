using System.Security.Claims;
using Microsoft.Bot.Builder;
using Microsoft.Bot.Schema;
using System.Collections.Concurrent;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using MSTeamsNotification.Module.Services;
using Newtonsoft.Json.Linq;
using Xunit;

namespace MSTeamsNotification.Module.Tests;

public sealed class HumanAuthorityDecisionInvokeHandlerTests
{
    private const string Tenant = "22222222-2222-4222-8222-222222222222";
    private const string Owner = "11111111-1111-4111-8111-111111111111";
    private const string Intruder = "33333333-3333-4333-8333-333333333333";

    [Fact]
    public void CardUsesActionExecuteWithBotGeneratedBindingAndNoIdentity()
    {
        var card = HumanAuthorityDecisionCardBuilder.Build("advice-42");

        var actions = (JArray)card["actions"]!;
        Assert.All(actions, a => Assert.Equal("Action.Execute", a["type"]!.Value<string>()));
        var data = actions[0]["data"]!;
        Assert.True(Guid.TryParse(data["decisionId"]!.Value<string>(), out _));
        Assert.True(Guid.TryParse(data["correlationId"]!.Value<string>(), out _));
        Assert.Equal("advice-42", data["adviceId"]!.Value<string>());
        Assert.Null(data["decisionMaker"]);
        var required = card["body"]!.Where(e => e["type"]?.Value<string>() == "Input.Text" && e["isRequired"]!.Value<bool>())
            .Select(e => e["id"]!.Value<string>());
        Assert.Equal(new[] { "humanOverrideOrder", "affectedAction" }, required);
    }

    [Fact]
    public async Task RecordsOwnerDirectionBoundToActivityIdentityNotCardText()
    {
        var handler = CreateHandler(Config(), out _);
        var decisionId = Guid.NewGuid();
        var turn = Turn(HumanAuthorityDecisionCardBuilder.DirectionVerb, Owner, decisionId,
            new { humanOverrideOrder = "Proceed with the rollout", affectedAction = "deployment", decisionMaker = "forged" });

        var body = Body(await handler.TryHandleAsync(turn, CancellationToken.None));

        Assert.Equal(200, body["statusCode"]!.Value<int>());
        Assert.Equal("application/vnd.microsoft.card.adaptive", body["type"]!.Value<string>());
        var facts = body["value"]!["body"]![1]!["facts"]!.ToDictionary(f => f["title"]!.Value<string>()!, f => f["value"]!.Value<string>());
        Assert.Equal("HUMAN_DIRECTION_OR_OVERRIDE", facts["Decision"]);
        Assert.Equal("Bryan Maiden", facts["Decision maker"]);
        Assert.Equal("NOT_EXECUTED", facts["Execution status"]);
        Assert.Equal(decisionId.ToString("D"), facts["Decision ID"]);
    }

    [Fact]
    public async Task RejectsActorWhoIsNotTheConfiguredHumanAuthority()
    {
        var handler = CreateHandler(Config(), out var store, out var errors);
        var decisionId = Guid.NewGuid();

        var body = Body(await handler.TryHandleAsync(Turn(HumanAuthorityDecisionCardBuilder.AcceptAdviceVerb, Intruder, decisionId),
            CancellationToken.None));

        Assert.Equal(403, body["statusCode"]!.Value<int>());
        Assert.False(store.Records.ContainsKey(decisionId));
        var published = Assert.Single(errors.Published);
        Assert.Equal(("korenet-vault-errors", "HUMAN_AUTHORITY_ACTOR_REJECTED"), (published.Topic, published.Code));
    }

    [Fact]
    public async Task FailsClosedWhenOwnerIsNotConfigured()
    {
        var handler = CreateHandler(Config(owner: null), out _, out var errors);

        var body = Body(await handler.TryHandleAsync(Turn(HumanAuthorityDecisionCardBuilder.AcceptAdviceVerb, Owner, Guid.NewGuid()),
            CancellationToken.None));

        Assert.Equal(503, body["statusCode"]!.Value<int>());
        Assert.Equal("korenet-infrastructure-errors", Assert.Single(errors.Published).Topic);
    }

    [Fact]
    public async Task StoreFailureReportsOutcomeUnknownAndRoutesInfrastructureError()
    {
        var failing = new Mock<IHumanAuthorityDecisionStore>();
        failing.Setup(s => s.TryRecordAsync(It.IsAny<Guid>(), It.IsAny<string>(), It.IsAny<CancellationToken>()))
            .ThrowsAsync(new TimeoutException("redis"));
        var handler = CreateHandler(Config(), out _, out var errors, failing.Object);

        var body = Body(await handler.TryHandleAsync(Turn(HumanAuthorityDecisionCardBuilder.AcceptAdviceVerb, Owner, Guid.NewGuid()),
            CancellationToken.None));

        Assert.Equal(500, body["statusCode"]!.Value<int>());
        var published = Assert.Single(errors.Published);
        Assert.Equal(("korenet-infrastructure-errors", "HUMAN_AUTHORITY_RECORD_FAILED"), (published.Topic, published.Code));
    }

    [Fact]
    public async Task DirectionWithoutRequiredInputsIsRejectedAndNotRecorded()
    {
        var handler = CreateHandler(Config(), out var store);
        var decisionId = Guid.NewGuid();

        var body = Body(await handler.TryHandleAsync(
            Turn(HumanAuthorityDecisionCardBuilder.DirectionVerb, Owner, decisionId, new { humanOverrideOrder = "  " }),
            CancellationToken.None));

        Assert.Equal(400, body["statusCode"]!.Value<int>());
        Assert.False(store.Records.ContainsKey(decisionId));
    }

    [Fact]
    public async Task RepeatedDecisionIdReturnsOriginalRecordWithoutReRecording()
    {
        var handler = CreateHandler(Config(), out var store);
        var decisionId = Guid.NewGuid();
        await handler.TryHandleAsync(Turn(HumanAuthorityDecisionCardBuilder.DirectionVerb, Owner, decisionId,
            new { humanOverrideOrder = "first", affectedAction = "deployment" }), CancellationToken.None);

        var body = Body(await handler.TryHandleAsync(Turn(HumanAuthorityDecisionCardBuilder.DirectionVerb, Owner, decisionId,
            new { humanOverrideOrder = "second", affectedAction = "payment" }), CancellationToken.None));

        Assert.StartsWith("Human authority decision — already recorded", body["value"]!["body"]![0]!["text"]!.Value<string>());
        var stored = JObject.Parse(store.Records[decisionId]);
        Assert.Equal("first", stored["humanOverrideOrder"]!.Value<string>());
    }

    [Fact]
    public async Task ConcurrentClicksOnOneDecisionRecordExactlyOnce()
    {
        var handler = CreateHandler(Config(), out var store);
        var decisionId = Guid.NewGuid();

        var responses = await Task.WhenAll(Enumerable.Range(0, 8).Select(i => handler.TryHandleAsync(
            Turn(HumanAuthorityDecisionCardBuilder.DirectionVerb, Owner, decisionId,
                new { humanOverrideOrder = $"order-{i}", affectedAction = "deployment" }), CancellationToken.None)));

        var titles = responses.Select(r => Body(r)["value"]!["body"]![0]!["text"]!.Value<string>()).ToList();
        Assert.Equal(1, titles.Count(t => t == "Human authority decision recorded"));
        Assert.Equal(7, titles.Count(t => t == "Human authority decision — already recorded"));
        Assert.Equal(1, store.Writes);
    }

    [Fact]
    public async Task IgnoresOtherVerbsAndActionSubmit()
    {
        var handler = CreateHandler(Config(), out _);

        Assert.Null(await handler.TryHandleAsync(Turn("korenet.777.status", Owner, Guid.NewGuid()), CancellationToken.None));
        Assert.Null(await handler.TryHandleAsync(
            Turn(HumanAuthorityDecisionCardBuilder.AcceptAdviceVerb, Owner, Guid.NewGuid(), actionType: "Action.Submit"),
            CancellationToken.None));
    }

    private sealed class CapturingErrors : IHumanAuthorityErrorPublisher
    {
        public ConcurrentBag<(string Topic, string Code)> Published { get; } = new();

        public Task PublishAsync(string topic, string severity, string code, string message, string correlationId,
            IReadOnlyDictionary<string, string?> context, CancellationToken cancellationToken)
        {
            Published.Add((topic, code));
            return Task.CompletedTask;
        }
    }

    private sealed class InMemoryStore : IHumanAuthorityDecisionStore
    {
        private int _writes;
        public ConcurrentDictionary<Guid, string> Records { get; } = new();
        public int Writes => _writes;

        public async Task<(bool Recorded, string Record)> TryRecordAsync(Guid decisionId, string record, CancellationToken cancellationToken)
        {
            await Task.Yield();
            if (!Records.TryAdd(decisionId, record)) return (false, Records[decisionId]);
            Interlocked.Increment(ref _writes);
            return (true, record);
        }
    }

    private static JObject Body(InvokeResponse? response)
    {
        Assert.NotNull(response);
        return JObject.FromObject(response!.Body);
    }

    private static IConfiguration Config(string? owner = Owner)
    {
        var values = new Dictionary<string, string?>
        {
            ["Teams:HumanAuthority:TenantId"] = Tenant,
            ["Teams:HumanAuthority:OwnerAadObjectId"] = owner,
            ["Sentinel:CardAuditEnabled"] = "false"
        };
        return new ConfigurationBuilder().AddInMemoryCollection(values).Build();
    }

    private static HumanAuthorityDecisionInvokeHandler CreateHandler(IConfiguration config, out InMemoryStore store) => CreateHandler(config, out store, out _);

    private static HumanAuthorityDecisionInvokeHandler CreateHandler(IConfiguration config, out InMemoryStore store, out CapturingErrors errors, IHumanAuthorityDecisionStore? storeOverride = null)
    {
        store = new InMemoryStore();
        var audit = new SentinelCardAuditPublisher(config, NullLogger<SentinelCardAuditPublisher>.Instance);
        errors = new CapturingErrors();
        return new HumanAuthorityDecisionInvokeHandler(config, storeOverride ?? store, audit, errors, NullLogger<HumanAuthorityDecisionInvokeHandler>.Instance);
    }

    private static ITurnContext<IInvokeActivity> Turn(string verb, string actor, Guid decisionId, object? inputs = null,
        string actionType = "Action.Execute")
    {
        var data = JObject.FromObject(new { decisionId = decisionId.ToString("D"), correlationId = Guid.NewGuid().ToString("D") });
        if (inputs is not null) data.Merge(JObject.FromObject(inputs));
        var state = new TurnContextStateCollection();
        state.Add(BotAdapter.BotIdentityKey, new ClaimsIdentity([], "BotFramework"));
        var activity = new Activity
        {
            Type = "invoke", Name = "adaptiveCard/action", ChannelId = "msteams",
            From = new ChannelAccount { Id = "teams-user", AadObjectId = actor },
            ChannelData = JObject.FromObject(new { tenant = new { id = Tenant } }),
            Value = new JObject { ["action"] = new JObject { ["type"] = actionType, ["verb"] = verb, ["data"] = data } }
        };
        var turn = new Mock<ITurnContext<IInvokeActivity>>();
        turn.SetupGet(context => context.Activity).Returns(activity);
        turn.SetupGet(context => context.TurnState).Returns(state);
        return turn.Object;
    }
}
