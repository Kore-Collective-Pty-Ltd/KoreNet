using Xunit;
using KoreNet.Config.Infrastructure;

namespace KoreNet.Config.IntegrationTests;

public class ConfigStoreTests
{
    [Fact]
    public void Set_And_Get_ReturnsValue()
    {
        var store = new InMemoryConfigStore();
        store.Set("LICK", "KeyVaultUrl", "https://kv.kore.korenet.cloud");
        Assert.Equal("https://kv.kore.korenet.cloud", store.Get("LICK", "KeyVaultUrl"));
    }

    [Fact]
    public void Get_ReturnsNullForMissing()
    {
        var store = new InMemoryConfigStore();
        Assert.Null(store.Get("Missing", "Key"));
    }

    [Fact]
    public void GetSection_ReturnsAllKeys()
    {
        var store = new InMemoryConfigStore();
        store.Set("Audit", "RetentionDays", "365");
        store.Set("Audit", "MerkleWindow", "hourly");
        var section = store.GetSection("Audit");
        Assert.Equal(2, section.Count);
    }
}
