using System.Text.Json;
using MSTeamsNotification.Module.Services;
using Xunit;

namespace MSTeamsNotification.Module.Tests;

public sealed class KoreNetTeamsCardAndAddressingTests
{
    [Theory]
    [InlineData("what does princess toadstool do", true)]
    [InlineData("Toadstool, status", true)]
    [InlineData("status", false)]
    [InlineData("is there a toadstool in the garden", false)]
    public void PrincessToadstool_IsAddressedByName(string text, bool expected)
        => Assert.Equal(expected, PersonaRouter.IsAddressedToPrincessToadstool(text));

    [Fact]
    public void Card_RendersMarkdownTablesAsReflowingFactSets()
    {
        var card = Card("## Settlement\nSummary line\n\n| Corridor | Status |\n|---|---|\n| ZA-AE | OK |\n| ZA-LU | Pending |");

        var body = card.GetProperty("body").EnumerateArray().ToArray();
        var factSets = body.Where(e => e.GetProperty("type").GetString() == "FactSet").ToArray();
        Assert.Equal(2, factSets.Length);
        Assert.Equal("ZA-LU", factSets[1].GetProperty("facts")[0].GetProperty("value").GetString());
        Assert.Contains(body, e => e.TryGetProperty("text", out var t) && t.GetString() == "Settlement");
        Assert.DoesNotContain(body, e => e.TryGetProperty("text", out var t) && t.GetString()!.Contains("|---"));
        Assert.Equal(KoreNetMessageFactory.InboxUrl, card.GetProperty("actions")[0].GetProperty("url").GetString());
    }

    [Fact]
    public void Card_TruncatesOversizedReplies()
    {
        var json = JsonSerializer.Serialize(KoreNetMessageFactory.BuildCard("t", new string('x', 100_000)));

        Assert.Contains("(truncated)", json);
        Assert.True(json.Length < 28_000, $"card was {json.Length} bytes");
    }

    private static JsonElement Card(string body)
        => JsonSerializer.SerializeToElement(KoreNetMessageFactory.BuildCard("Title", body));
}
