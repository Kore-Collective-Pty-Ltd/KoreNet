using KoreNation.Module.Services;
using Microsoft.Extensions.Caching.Distributed;
using Microsoft.Extensions.Caching.Memory;
using Microsoft.Extensions.Options;
using Moq;
using Xunit;

namespace KoreNation.Module.Tests;

public class RegistryStoreTests
{
    public sealed class Item
    {
        public string Name = "";
        public int Count;
    }

    private static IDistributedCache NewCache() => new MemoryDistributedCache(Options.Create(new MemoryDistributedCacheOptions()));

    [Fact]
    public async Task Load_EmptyRegistryIsCaseInsensitive()
    {
        var store = new RegistryStore(NewCache(), new InProcessRegistryLock());
        var items = await store.LoadAsync<Item>("items");
        Assert.Empty(items);
        items["ABC"] = new Item();
        Assert.True(items.ContainsKey("abc"));
    }

    [Fact]
    public async Task Update_PersistsOnlyWhenRequested()
    {
        var store = new RegistryStore(NewCache(), new InProcessRegistryLock());
        await store.UpdateAsync<Item, bool>("items", d => { d["a"] = new Item { Name = "A", Count = 1 }; return RegistryMutation<bool>.Save(true); });
        await store.UpdateAsync<Item, bool>("items", d => { d["b"] = new Item { Name = "B" }; return RegistryMutation<bool>.NoChange(false); });

        var loaded = await store.LoadAsync<Item>("items");
        Assert.Single(loaded);
        Assert.Equal("A", loaded["A"].Name);
        Assert.Equal(1, loaded["a"].Count);
    }

    [Fact]
    public async Task Update_FailsClosedWhenLockUnavailable()
    {
        var cache = NewCache();
        var failingLock = new Mock<IRegistryLock>();
        failingLock.Setup(l => l.AcquireAsync(It.IsAny<string>(), It.IsAny<CancellationToken>()))
            .ThrowsAsync(new TimeoutException("lock busy"));
        var store = new RegistryStore(cache, failingLock.Object);

        var mutated = false;
        await Assert.ThrowsAsync<TimeoutException>(() =>
            store.UpdateAsync<Item, bool>("items", d => { mutated = true; return RegistryMutation<bool>.Save(true); }));
        Assert.False(mutated);
        Assert.Null(await cache.GetStringAsync("registry:items"));
    }

    [Fact]
    public async Task Update_SerializesConcurrentReadModifyWrite()
    {
        var store = new RegistryStore(NewCache(), new InProcessRegistryLock());
        await Task.WhenAll(Enumerable.Range(0, 50).Select(_ => Task.Run(() =>
            store.UpdateAsync<Item, bool>("counter", d =>
            {
                var item = d.GetOrAdd("c", _ => new Item { Name = "c" });
                item.Count++;
                return RegistryMutation<bool>.Save(true);
            }))));

        Assert.Equal(50, (await store.LoadAsync<Item>("counter"))["c"].Count);
    }
}
