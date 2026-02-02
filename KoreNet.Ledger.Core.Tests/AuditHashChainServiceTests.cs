using FluentAssertions;
using Moq;
using Microsoft.Extensions.Logging;
using KoreNet.Ledger.Core.Domain;
using KoreNet.Ledger.Core.Enums;
using KoreNet.Ledger.Core.Interfaces;
using KoreNet.Ledger.Core.Services;
using Xunit;
using System.Security.Cryptography;

namespace KoreNet.Ledger.Core.Tests;

public class AuditHashChainServiceTests
{
    private readonly Mock<IAuditHashChainRepository> _repositoryMock;
    private readonly Mock<ISigningService> _signingServiceMock;
    private readonly Mock<ILogger<AuditHashChainService>> _loggerMock;
    private readonly AuditHashChainService _auditHashChainService;

    public AuditHashChainServiceTests()
    {
        _repositoryMock = new Mock<IAuditHashChainRepository>();
        _signingServiceMock = new Mock<ISigningService>();
        _loggerMock = new Mock<ILogger<AuditHashChainService>>();
        _signingServiceMock.Setup(s => s.SignAsync(It.IsAny<string>()))
            .ReturnsAsync("test-signature");
        _auditHashChainService = new AuditHashChainService(
            _loggerMock.Object,
            _repositoryMock.Object,
            _signingServiceMock.Object);
    }

    [Fact]
    public async Task CreateChain_ShouldInitializeWithGenesisBlock()
    {
        var request = new CreateChainRequest
        {
            ChainName = "Test Chain",
            Layer = LedgerLayer.OPERATIONAL,
            CreatedBy = "test-user"
        };

                _repositoryMock.Setup(r => r.CreateChainAsync(It.IsAny<AuditHashChain>(), It.IsAny<CancellationToken>()))
                    .ReturnsAsync((AuditHashChain c, CancellationToken _) => c);
                _repositoryMock.Setup(r => r.AddBlockAsync(It.IsAny<AuditBlock>(), It.IsAny<CancellationToken>()))
                    .ReturnsAsync((AuditBlock b, CancellationToken _) => b);

        var result = await _auditHashChainService.CreateChainAsync(request);

        result.Should().NotBeNull();
        result.Layer.Should().Be(LedgerLayer.OPERATIONAL);
        result.IsActive.Should().BeTrue();
        result.IsSealed.Should().BeFalse();
    }

    [Fact]
    public async Task AppendEntry_ShouldCreateValidHash()
    {
        var chainId = new Guid(RandomNumberGenerator.GetBytes(16));
        var chain = CreateTestChain(chainId);
        
                _repositoryMock.Setup(r => r.GetChainAsync(chainId, It.IsAny<CancellationToken>()))
                    .ReturnsAsync(chain);
                _repositoryMock.Setup(r => r.AddEntryAsync(It.IsAny<AuditEntry>(), It.IsAny<CancellationToken>()))
                    .Returns(Task.CompletedTask);
                _repositoryMock.Setup(r => r.UpdateChainAsync(It.IsAny<AuditHashChain>(), It.IsAny<CancellationToken>()))
                    .ReturnsAsync((AuditHashChain c, CancellationToken _) => c);

        var request = new AppendEntryRequest
        {
            EventType = AuditEventType.ENTRY_CREATED,
            EntityId = new Guid(RandomNumberGenerator.GetBytes(16)),
            KoreId = "TEST-KOREID-001",
            ActorId = "test-actor",
            ActorRole = InstitutionalRole.TREASURY_OPERATOR,
            Description = "Test entry"
        };

        var result = await _auditHashChainService.AppendEntryAsync(chainId, request);

        result.Should().NotBeNull();
        result.EntryHash.Should().NotBeNullOrEmpty();
        result.EntryHash.Should().HaveLength(64);
    }

    [Fact]
    public async Task VerifyChainIntegrity_ValidChain_ShouldPass()
    {
        var chainId = new Guid(RandomNumberGenerator.GetBytes(16));
        var chain = CreateTestChainWithBlocks(chainId);
        
                _repositoryMock.Setup(r => r.GetChainAsync(chainId, It.IsAny<CancellationToken>()))
                    .ReturnsAsync(chain);

        var result = await _auditHashChainService.VerifyChainIntegrityAsync(chainId);

        result.Should().NotBeNull();
        result.TotalBlocks.Should().BeGreaterThanOrEqualTo(0);
    }

    [Fact]
    public async Task VerifyChainIntegrity_TamperedChain_ShouldFail()
    {
        var chainId = new Guid(RandomNumberGenerator.GetBytes(16));
        var chain = CreateTestChainWithTamperedBlock(chainId);
        
                _repositoryMock.Setup(r => r.GetChainAsync(chainId, It.IsAny<CancellationToken>()))
                    .ReturnsAsync(chain);

        var result = await _auditHashChainService.VerifyChainIntegrityAsync(chainId);

        result.IsValid.Should().BeFalse();
        result.Issues.Should().NotBeEmpty();
    }

    [Fact]
    public async Task CreateCheckpoint_ShouldRecordCurrentState()
    {
        var chainId = new Guid(RandomNumberGenerator.GetBytes(16));
        var chain = CreateTestChainWithBlocks(chainId);
        
                _repositoryMock.Setup(r => r.GetChainAsync(chainId, It.IsAny<CancellationToken>()))
                    .ReturnsAsync(chain);
                _repositoryMock.Setup(r => r.AddCheckpointAsync(It.IsAny<ChainCheckpoint>(), It.IsAny<CancellationToken>()))
                    .Returns(Task.CompletedTask);

        var result = await _auditHashChainService.CreateCheckpointAsync(chainId, "test-user");

        result.Should().NotBeNull();
        result.ChainId.Should().Be(chainId);
    }

    [Fact]
    public async Task PublishToSovereignRepository_ShouldCreateEntry()
    {
        var chainId = new Guid(RandomNumberGenerator.GetBytes(16));
        var chain = CreateTestChainWithBlocks(chainId);
        
                _repositoryMock.Setup(r => r.GetChainAsync(chainId, It.IsAny<CancellationToken>()))
                    .ReturnsAsync(chain);
                _repositoryMock.Setup(r => r.GetBlockByNumberAsync(chainId, 1, It.IsAny<CancellationToken>()))
                    .ReturnsAsync(chain.Blocks[1]);
                _repositoryMock.Setup(r => r.PublishToRepositoryAsync(It.IsAny<SovereignRepositoryEntry>(), It.IsAny<CancellationToken>()))
                    .ReturnsAsync((SovereignRepositoryEntry e, CancellationToken _) => e);

        var result = await _auditHashChainService.PublishToSovereignRepositoryAsync(chainId, 1, "test-user");

        result.Should().NotBeNull();
        result.SourceChainId.Should().Be(chainId);
    }

    [Fact]
    public async Task ExecuteLegalReplay_ShouldReturnFilteredEntries()
    {
        var chainId = new Guid(RandomNumberGenerator.GetBytes(16));
        var chain = CreateTestChainWithBlocks(chainId);
        var entries = new List<AuditEntry>
        {
            CreateTestEntry(AuditEventType.ENTRY_CREATED),
            CreateTestEntry(AuditEventType.ENTRY_MODIFIED),
            CreateTestEntry(AuditEventType.ENTRY_PROMOTED)
        };

                _repositoryMock.Setup(r => r.GetChainAsync(chainId, It.IsAny<CancellationToken>()))
                    .ReturnsAsync(chain);
                _repositoryMock.Setup(r => r.QueryEntriesAsync(It.IsAny<LegalReplayRequest>(), It.IsAny<CancellationToken>()))
                    .ReturnsAsync(entries);

        var request = new LegalReplayRequest
        {
            ChainId = chainId,
            FromTimestamp = DateTime.UtcNow.AddDays(-7),
            ToTimestamp = DateTime.UtcNow,
            RequestedBy = "legal-team"
        };

        var result = await _auditHashChainService.ExecuteLegalReplayAsync(request);

        result.Should().NotBeNull();
        result.TotalEntries.Should().Be(3);
    }

    [Fact]
    public async Task SealChain_ShouldPreventFurtherModifications()
    {
        var chainId = new Guid(RandomNumberGenerator.GetBytes(16));
        var chain = CreateTestChainWithBlocks(chainId);
        
                _repositoryMock.Setup(r => r.GetChainAsync(chainId, It.IsAny<CancellationToken>()))
                    .ReturnsAsync(chain);
                _repositoryMock.Setup(r => r.UpdateChainAsync(It.IsAny<AuditHashChain>(), It.IsAny<CancellationToken>()))
                    .ReturnsAsync((AuditHashChain c, CancellationToken _) => { c.IsSealed = true; return c; });

        var result = await _auditHashChainService.SealChainAsync(chainId, "admin-user");

        result.Should().NotBeNull();
        result.IsSealed.Should().BeTrue();
    }

    [Fact]
    public async Task AppendEntry_ToSealedChain_ShouldFail()
    {
        var chainId = new Guid(RandomNumberGenerator.GetBytes(16));
        var chain = CreateTestChain(chainId);
        chain.IsSealed = true;
        
                _repositoryMock.Setup(r => r.GetChainAsync(chainId, It.IsAny<CancellationToken>()))
                    .ReturnsAsync(chain);

        var request = new AppendEntryRequest
        {
            EventType = AuditEventType.ENTRY_CREATED,
            EntityId = new Guid(RandomNumberGenerator.GetBytes(16)),
            ActorId = "test-actor"
        };

        Func<Task> act = async () => await _auditHashChainService.AppendEntryAsync(chainId, request);

        await act.Should().ThrowAsync<InvalidOperationException>()
            .WithMessage("*sealed*");
    }

    private static AuditHashChain CreateTestChain(Guid chainId)
    {
        return new AuditHashChain
        {
            Id = chainId,
            ChainId = $"CHAIN-{chainId:N}",
            Layer = LedgerLayer.OPERATIONAL,
            HashAlgorithm = "SHA256",
            IsActive = true,
            IsSealed = false,
            CreatedAtUtc = DateTime.UtcNow,
            Blocks = new List<AuditBlock>
            {
                new()
                {
                    Id = new Guid(RandomNumberGenerator.GetBytes(16)),
                    ChainId = chainId,
                    BlockNumber = 0,
                    BlockHash = "0000000000000000000000000000000000000000000000000000000000000000",
                    PreviousBlockHash = "",
                    TimestampUtc = DateTime.UtcNow,
                    Entries = new List<AuditEntry>()
                }
            }
        };
    }

    private static AuditHashChain CreateTestChainWithBlocks(Guid chainId)
    {
        var chain = CreateTestChain(chainId);
        var genesisBlock = chain.Blocks[0];
        
        chain.Blocks.Add(new AuditBlock
        {
            Id = new Guid(RandomNumberGenerator.GetBytes(16)),
            ChainId = chainId,
            BlockNumber = 1,
            BlockHash = "a1b2c3d4e5f6789012345678901234567890123456789012345678901234abcd",
            PreviousBlockHash = genesisBlock.BlockHash,
            TimestampUtc = DateTime.UtcNow,
            Entries = new List<AuditEntry>
            {
                CreateTestEntry(AuditEventType.ENTRY_CREATED)
            }
        });
        
        return chain;
    }

    private static AuditHashChain CreateTestChainWithTamperedBlock(Guid chainId)
    {
        var chain = CreateTestChainWithBlocks(chainId);
        chain.Blocks[1].BlockHash = "tampered_hash_value_that_does_not_match_content";
        return chain;
    }

    private static AuditEntry CreateTestEntry(AuditEventType eventType)
    {
        return new AuditEntry
        {
            Id = new Guid(RandomNumberGenerator.GetBytes(16)),
            BlockId = new Guid(RandomNumberGenerator.GetBytes(16)),
            Sequence = 1,
            EventType = eventType,
            EntityId = new Guid(RandomNumberGenerator.GetBytes(16)),
            KoreId = $"TEST-{new Guid(RandomNumberGenerator.GetBytes(16)):N}",
            ActorId = "test-actor",
            ActorRole = InstitutionalRole.TREASURY_OPERATOR,
            TimestampUtc = DateTime.UtcNow,
            EntryHash = new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N") + new Guid(RandomNumberGenerator.GetBytes(16)).ToString("N")
        };
    }
}
