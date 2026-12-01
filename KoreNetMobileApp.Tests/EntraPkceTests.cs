using KoreNetMobileApp.Services.Api;
using Xunit;

namespace KoreNetMobileApp.Tests;

public class EntraPkceTests
{
    [Fact]
    public void Challenge_MatchesRfc7636AppendixBVector()
    {
        Assert.Equal("E9Melhoa2OwvFrEMTJguCHaoeK1t8URWbuGJSstw-cM",
            EntraPkceRequest.ComputeChallenge("dBjftJeZ4CVP-mB92K27uhbUJU1p1r_wW1gFWFOEjXk"));
    }

    [Fact]
    public void AuthorizeUri_CarriesS256ChallengeStateNonceAndEncodedRedirect()
    {
        var request = EntraPkceRequest.Create();
        var uri = request.BuildAuthorizeUri("tenant-1", "client-1", "msauth.cloud.korenet.mobile://auth").ToString();

        Assert.StartsWith("https://login.microsoftonline.com/tenant-1/oauth2/v2.0/authorize?", uri);
        Assert.Contains("code_challenge_method=S256", uri);
        Assert.Contains($"code_challenge={request.CodeChallenge}", uri);
        Assert.Contains($"state={request.State}", uri);
        Assert.Contains($"nonce={request.Nonce}", uri);
        Assert.Contains("redirect_uri=msauth.cloud.korenet.mobile%3A%2F%2Fauth", uri);
        Assert.DoesNotContain(request.CodeVerifier, uri);
    }

    [Fact]
    public void Callback_WithMatchingState_ReturnsCode()
    {
        var request = EntraPkceRequest.Create();
        var props = new Dictionary<string, string> { ["state"] = request.State, ["code"] = "auth-code" };

        Assert.Equal("auth-code", request.ValidateCallback(props));
    }

    [Theory]
    [InlineData("forged-state", "auth-code", false)]
    [InlineData(null, "auth-code", false)]
    [InlineData("MATCH", "auth-code", true)]
    public void Callback_RejectsMismatchedOrMissingStateAndErrors(string? state, string code, bool withError)
    {
        var request = EntraPkceRequest.Create();
        var props = new Dictionary<string, string> { ["code"] = code };
        if (state is not null) props["state"] = state == "MATCH" ? request.State : state;
        if (withError) props["error"] = "access_denied";

        Assert.Null(request.ValidateCallback(props));
    }

    [Fact]
    public void Create_ProducesFreshSecretsEachTime()
    {
        var a = EntraPkceRequest.Create();
        var b = EntraPkceRequest.Create();

        Assert.NotEqual(a.CodeVerifier, b.CodeVerifier);
        Assert.NotEqual(a.State, b.State);
        Assert.NotEqual(a.Nonce, b.Nonce);
        Assert.InRange(a.CodeVerifier.Length, 43, 128);
    }
}
