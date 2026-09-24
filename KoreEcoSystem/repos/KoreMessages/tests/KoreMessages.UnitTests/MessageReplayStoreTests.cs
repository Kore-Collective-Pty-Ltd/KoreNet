using Azure;
using Azure.Data.Tables;
using KoreMessages.Api.Services;
using Xunit;

namespace KoreMessages.UnitTests;

public sealed class MessageReplayStoreTests
{
    [Fact]
    public async Task DevelopmentStoreAcceptsFirstMessageAndReturnsOriginalEnvelopeForReplay()
    {
        var store = new DevelopmentMessageReplayStore();

        var first = await store.AcceptAsync("key-1", "hash-1", "envelope-1");
        var replay = await store.AcceptAsync("key-1", "hash-1", "envelope-2");

        Assert.False(first.Conflict);
        Assert.Null(first.ExistingEnvelopeId);
        Assert.False(replay.Conflict);
        Assert.Equal("envelope-1", replay.ExistingEnvelopeId);
    }

    [Fact]
    public async Task DevelopmentStoreRejectsIdempotencyKeyReusedForDifferentPayload()
    {
        var store = new DevelopmentMessageReplayStore();

        await store.AcceptAsync("key-1", "hash-1", "envelope-1");
        var replay = await store.AcceptAsync("key-1", "hash-2", "envelope-2");

        Assert.True(replay.Conflict);
        Assert.Equal("envelope-1", replay.ExistingEnvelopeId);
    }

    [Fact]
    public async Task AzureStoreReadsExistingEntityAfterAtomicCreateConflict()
    {
        var table = new ConflictReplayTable("hash-1", "envelope-1");
        var store = new AzureTableMessageReplayStore(table);

        var replay = await store.AcceptAsync("key-1", "hash-1", "envelope-2");

        Assert.False(replay.Conflict);
        Assert.Equal("envelope-1", replay.ExistingEnvelopeId);
        Assert.Equal(1, table.GetCount);
    }

    [Fact]
    public async Task AzureStoreRejectsDifferentPayloadAfterAtomicCreateConflict()
    {
        var table = new ConflictReplayTable("hash-1", "envelope-1");
        var store = new AzureTableMessageReplayStore(table);

        var replay = await store.AcceptAsync("key-1", "hash-2", "envelope-2");

        Assert.True(replay.Conflict);
        Assert.Equal("envelope-1", replay.ExistingEnvelopeId);
    }

    private sealed class ConflictReplayTable(string hash, string envelopeId) : IMessageReplayTable
    {
        public int GetCount { get; private set; }

        public Task AddAsync(TableEntity entity, CancellationToken cancellationToken) =>
            throw new RequestFailedException(409, "EntityAlreadyExists");

        public Task<TableEntity> GetAsync(
            string partitionKey,
            string rowKey,
            CancellationToken cancellationToken)
        {
            GetCount++;
            return Task.FromResult(new TableEntity(partitionKey, rowKey)
            {
                ["CanonicalHash"] = hash,
                ["EnvelopeId"] = envelopeId
            });
        }

        public Task AssertReadyAsync(string partitionKey, CancellationToken cancellationToken) =>
            Task.CompletedTask;
    }
}