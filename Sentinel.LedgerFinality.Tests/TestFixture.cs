using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Sentinel.LedgerFinality.Data;
using Sentinel.LedgerFinality.Services;
using System.Security.Cryptography;

namespace Sentinel.LedgerFinality.Tests;

public class TestFixture : IDisposable
{
    public LedgerFinalityDbContext DbContext { get; }
    public ILickSignatureService LickService { get; }
    public ILoggerFactory LoggerFactory { get; }
    public IConfiguration Configuration { get; }

    public TestFixture()
    {
        var options = new DbContextOptionsBuilder<LedgerFinalityDbContext>()
            .UseInMemoryDatabase(databaseName: $"LedgerFinality_Test_{new Guid(RandomNumberGenerator.GetBytes(16))}")
            .Options;

        DbContext = new LedgerFinalityDbContext(options);
        DbContext.Database.EnsureCreated();

        LoggerFactory = Microsoft.Extensions.Logging.LoggerFactory.Create(builder =>
        {
            builder.AddConsole();
            builder.SetMinimumLevel(LogLevel.Debug);
        });

        Configuration = new ConfigurationBuilder()
            .AddInMemoryCollection(new Dictionary<string, string?>
            {
                ["Lick:MasterSecret"] = "test-master-secret-for-unit-tests-only"
            })
            .Build();

        LickService = new LickSignatureService(
            Configuration,
            LoggerFactory.CreateLogger<LickSignatureService>());
    }

    public ILogger<T> CreateLogger<T>() => LoggerFactory.CreateLogger<T>();

    public void Dispose()
    {
        DbContext.Database.EnsureDeleted();
        DbContext.Dispose();
        LoggerFactory.Dispose();
    }
}
