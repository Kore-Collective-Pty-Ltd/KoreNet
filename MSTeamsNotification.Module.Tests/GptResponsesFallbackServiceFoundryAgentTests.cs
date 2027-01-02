using System.Net;
using System.Text;
using System.Text.Json;
using Azure.Core;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using MSTeamsNotification.Module.Services;
using OpenAI.Chat;
using Xunit;

namespace MSTeamsNotification.Module.Tests;

public sealed class GptResponsesFallbackServiceFoundryAgentTests
{
    private const string Project = "https://example.services.ai.azure.com/api/projects/p";
    private const string Endpoint = "https://example.openai.azure.com";

    private static readonly AgentPersona Persona = new(
        "OMEGAFINAL Certification Authority", "KoreNet Fleet Agent", "#1E3A5F", "hi",
        new[] { new PersonaCommand("certify", "Coordinate certification evidence") },
        FoundryAgentName: "korenet-omegafinal-certification-authority");

    [Fact]
    public async Task AgentPersona_CallsProjectResponsesWithAgentReferenceAndBearerToken()
    {
        var handler = new ScriptedHandler(_ => Reply(HttpStatusCode.OK, "agent answer"));
        var service = Create(handler, withApiKey: false);

        var text = await service.GetResponseAsync(Persona, "who are you", "Bryan", "conv-1");

        Assert.Equal("agent answer", text);
        var call = Assert.Single(handler.Calls);
        Assert.Equal($"{Project}/openai/v1/responses", call.Uri);
        Assert.Equal("Bearer test-token", call.Authorization);
        Assert.False(call.HasApiKey);
        using var body = JsonDocument.Parse(call.Body);
        Assert.Equal("korenet-omegafinal-certification-authority",
            body.RootElement.GetProperty("agent_reference").GetProperty("name").GetString());
        Assert.False(body.RootElement.TryGetProperty("model", out _));
        var input = body.RootElement.GetProperty("input");
        Assert.Equal("developer", input[0].GetProperty("role").GetString());
        Assert.Equal("[Bryan]: who are you", input[input.GetArrayLength() - 1].GetProperty("content").GetString());
    }

    [Fact]
    public async Task AgentFailure_FallsBackToModelPathWithApiKey()
    {
        var handler = new ScriptedHandler(req => req.RequestUri!.AbsoluteUri.StartsWith(Project)
            ? Reply(HttpStatusCode.InternalServerError, null)
            : Reply(HttpStatusCode.OK, "model answer"));
        var service = Create(handler, withApiKey: true);

        var text = await service.GetResponseAsync(Persona, "hello", "Bryan", "conv-2");

        Assert.Equal("model answer", text);
        Assert.Equal(2, handler.Calls.Count);
        var fallback = handler.Calls[1];
        Assert.StartsWith($"{Endpoint}/openai/responses", fallback.Uri);
        Assert.True(fallback.HasApiKey);
        Assert.Null(fallback.Authorization);
    }

    [Fact]
    public async Task PersonaWithoutAgent_UsesModelPathOnly()
    {
        var handler = new ScriptedHandler(_ => Reply(HttpStatusCode.OK, "model answer"));
        var service = Create(handler, withApiKey: true);

        var text = await service.GetResponseAsync(Persona with { FoundryAgentName = null }, "hello", "Bryan", "conv-3");

        Assert.Equal("model answer", text);
        Assert.StartsWith($"{Endpoint}/openai/responses", Assert.Single(handler.Calls).Uri);
    }

    [Fact]
    public async Task NoApiKey_ModelPathUsesProjectEndpointWithBearerToken()
    {
        var handler = new ScriptedHandler(_ => Reply(HttpStatusCode.OK, "model answer"));
        var service = Create(handler, withApiKey: false);

        var text = await service.GetResponseAsync(PersonaRouterPersonas.Toadstool, "what do you do", "Bryan", "conv-5");

        Assert.Equal("model answer", text);
        var call = Assert.Single(handler.Calls);
        Assert.Equal($"{Project}/openai/v1/responses", call.Uri);
        Assert.Equal("Bearer test-token", call.Authorization);
        Assert.False(call.HasApiKey);
        using var body = JsonDocument.Parse(call.Body);
        Assert.Equal("gpt-5.4-pro", body.RootElement.GetProperty("model").GetString());
        Assert.Contains("vault ceremony",
            body.RootElement.GetProperty("input")[0].GetProperty("content").GetString());
    }

    [Fact]
    public async Task NoProjectEndpoint_NeverCallsAgent()
    {
        var handler = new ScriptedHandler(_ => Reply(HttpStatusCode.OK, "model answer"));
        var service = Create(handler, withApiKey: true, project: null);

        await service.GetResponseAsync(Persona, "hello", "Bryan", "conv-4");

        Assert.DoesNotContain(handler.Calls, c => c.Uri.StartsWith(Project));
    }

    private static class PersonaRouterPersonas
    {
        public static AgentPersona Toadstool => new PersonaRouter().PrincessToadstool;
    }

    private static GptResponsesFallbackService Create(ScriptedHandler handler, bool withApiKey, string? project = Project)
    {
        var settings = new Dictionary<string, string?>
        {
            ["AzureOpenAI__Endpoint"] = Endpoint,
            ["AzureOpenAI__ApiKey"] = withApiKey ? "test-key" : "",
            ["AzureAI__ProjectEndpoint"] = project ?? "",
        };
        var configuration = new ConfigurationBuilder().AddInMemoryCollection(settings).Build();
        var memory = new Mock<IConversationMemoryService>();
        memory.Setup(m => m.GetConversationHistoryAsync(It.IsAny<string>(), It.IsAny<string>()))
            .ReturnsAsync(new List<ChatMessage>());
        var factory = new Mock<IHttpClientFactory>();
        factory.Setup(f => f.CreateClient(It.IsAny<string>())).Returns(new HttpClient(handler));
        return new GptResponsesFallbackService(
            NullLogger<GptResponsesFallbackService>.Instance, memory.Object, configuration, factory.Object,
            new StubTokenCredential());
    }

    private static HttpResponseMessage Reply(HttpStatusCode status, string? text)
    {
        var json = text is null
            ? "{\"error\":{\"message\":\"boom\"}}"
            : JsonSerializer.Serialize(new
            {
                output = new object[]
                {
                    new { type = "message", content = new object[] { new { type = "output_text", text } } }
                }
            });
        return new HttpResponseMessage(status) { Content = new StringContent(json, Encoding.UTF8, "application/json") };
    }

    private sealed record Call(string Uri, string? Authorization, bool HasApiKey, string Body);

    private sealed class ScriptedHandler(Func<HttpRequestMessage, HttpResponseMessage> respond) : HttpMessageHandler
    {
        public List<Call> Calls { get; } = new();

        protected override async Task<HttpResponseMessage> SendAsync(HttpRequestMessage request, CancellationToken cancellationToken)
        {
            Calls.Add(new Call(
                request.RequestUri!.AbsoluteUri,
                request.Headers.Authorization?.ToString(),
                request.Headers.Contains("api-key"),
                await request.Content!.ReadAsStringAsync(cancellationToken)));
            return respond(request);
        }
    }

    private sealed class StubTokenCredential : TokenCredential
    {
        public override AccessToken GetToken(TokenRequestContext requestContext, CancellationToken cancellationToken) =>
            new("test-token", DateTimeOffset.UtcNow.AddMinutes(5));

        public override ValueTask<AccessToken> GetTokenAsync(TokenRequestContext requestContext, CancellationToken cancellationToken) =>
            ValueTask.FromResult(GetToken(requestContext, cancellationToken));
    }
}
