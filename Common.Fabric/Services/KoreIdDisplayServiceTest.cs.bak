using System;
using System.Threading.Tasks;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging;
using Xunit;
using Fabric.Data.Data;
using Common.Fabric.Services;

namespace Common.Fabric.Services.Tests
{
    public class KoreIdDisplayServiceTest
    {
        private FabricDbContext CreateInMemoryContext()
        {
            var options = new DbContextOptionsBuilder<FabricDbContext>()
                .UseInMemoryDatabase(databaseName: Guid.NewGuid().ToString())
                .Options;
            return new FabricDbContext(options);
        }

        private ILogger<KoreIdDisplayService> CreateLogger()
        {
            var loggerFactory = LoggerFactory.Create(builder => builder.AddConsole());
            return loggerFactory.CreateLogger<KoreIdDisplayService>();
        }

        [Fact]
        public async Task GenerateKoreIdDisplayAsync_ShouldReturn34CharacterFormat()
        {
            using var context = CreateInMemoryContext();
            var logger = CreateLogger();
            var service = new KoreIdDisplayService(context, logger);
            
            await service.InitializeLookupsAsync();

            var displayId = await service.GenerateKoreIdDisplayAsync("01", null, "EUR");

            Assert.NotNull(displayId);
            Assert.Equal(34, displayId.Length);
            
            var parts = displayId.Split('/');
            Assert.Equal(2, parts.Length);
            
            var s1 = parts[0];
            var remaining = parts[1].Split('-');
            
            Assert.Equal(8, s1.Length); // S1: 6-digit date + 2-hex type
            Assert.Equal(5, remaining.Length); // S2, S3, S4, S5, S6
            Assert.Equal(8, remaining[0].Length); // S2
            Assert.Equal(4, remaining[1].Length); // S3
            Assert.Equal(4, remaining[2].Length); // S4
            Assert.Equal(4, remaining[3].Length); // S5
            Assert.Equal(12, remaining[4].Length); // S6
        }

        [Fact]
        public async Task GenerateKoreIdDisplayAsync_ShouldHaveValidDatePrefix()
        {
            using var context = CreateInMemoryContext();
            var logger = CreateLogger();
            var service = new KoreIdDisplayService(context, logger);
            
            await service.InitializeLookupsAsync();

            var displayId = await service.GenerateKoreIdDisplayAsync("01");
            
            var s1 = displayId.Split('/')[0];
            var datePrefix = s1.Substring(0, 6);
            
            Assert.True(DateTime.TryParseExact(datePrefix, "ddMMyy", null, 
                System.Globalization.DateTimeStyles.None, out var parsedDate));
            
            var today = DateTime.UtcNow;
            Assert.Equal(today.Day, parsedDate.Day);
            Assert.Equal(today.Month, parsedDate.Month);
            Assert.Equal(today.Year % 100, parsedDate.Year % 100);
        }

        [Fact]
        public async Task ValidateKoreIdDisplayAsync_ShouldValidateCorrectFormat()
        {
            using var context = CreateInMemoryContext();
            var logger = CreateLogger();
            var service = new KoreIdDisplayService(context, logger);
            
            await service.InitializeLookupsAsync();

            var displayId = await service.GenerateKoreIdDisplayAsync("01");
            var isValid = await service.ValidateKoreIdDisplayAsync(displayId);

            Assert.True(isValid);
        }

        [Fact]
        public async Task ValidateKoreIdDisplayAsync_ShouldRejectInvalidFormat()
        {
            using var context = CreateInMemoryContext();
            var logger = CreateLogger();
            var service = new KoreIdDisplayService(context, logger);

            Assert.False(await service.ValidateKoreIdDisplayAsync(""));
            Assert.False(await service.ValidateKoreIdDisplayAsync("invalid"));
            Assert.False(await service.ValidateKoreIdDisplayAsync("12345678/12345678-1234-1234-1234-123456789012345")); // Too long
            Assert.False(await service.ValidateKoreIdDisplayAsync("1234567/12345678-1234-1234-1234-123456789012")); // Wrong S1 length
        }

        [Fact]
        public async Task GetFullGuidAsync_ShouldReturnMappedGuid()
        {
            using var context = CreateInMemoryContext();
            var logger = CreateLogger();
            var service = new KoreIdDisplayService(context, logger);
            
            await service.InitializeLookupsAsync();

            var displayId = await service.GenerateKoreIdDisplayAsync("01");
            var fullGuid = await service.GetFullGuidAsync(displayId);

            Assert.NotNull(fullGuid);
            Assert.NotEqual(Guid.Empty, fullGuid.Value);
        }

        [Fact]
        public async Task InitializeLookupsAsync_ShouldCreateDefaultData()
        {
            using var context = CreateInMemoryContext();
            var logger = CreateLogger();
            var service = new KoreIdDisplayService(context, logger);

            await service.InitializeLookupsAsync();

            Assert.True(await context.KoreIdTypes.AnyAsync());
            Assert.True(await context.KoreTreasuries.AnyAsync());
            Assert.True(await context.KoreNetworks.AnyAsync());
            Assert.True(await context.KoreNetworkCurrents.AnyAsync());
            Assert.True(await context.KoreCurrencies.AnyAsync());
        }
    }
}
