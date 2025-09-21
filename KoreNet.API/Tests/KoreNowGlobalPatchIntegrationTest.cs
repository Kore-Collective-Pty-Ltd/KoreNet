using Microsoft.Extensions.Logging;
using Xunit;
using KoreNet.API.Services;
using KoreNet.API.Models;

namespace KoreNet.API.Tests
{
    public class KoreNowGlobalPatchIntegrationTest
    {
        private readonly ILogger<KoreNowGlobalPatchService> _logger;
        private readonly KoreNowGlobalPatchService _service;

        public KoreNowGlobalPatchIntegrationTest()
        {
            var loggerFactory = LoggerFactory.Create(builder => builder.AddConsole());
            _logger = loggerFactory.CreateLogger<KoreNowGlobalPatchService>();
            _service = new KoreNowGlobalPatchService(_logger);
        }

        [Fact]
        public async Task InitializeKoreNowPatch7777_ShouldReturnTrue()
        {
            var result = await _service.InitializeKoreNowPatch7777Async();
            Assert.True(result);
        }

        [Fact]
        public async Task GetBankOfCommonwealthConfig_ShouldReturnValidConfig()
        {
            var config = await _service.GetBankOfCommonwealthConfigAsync();
            Assert.NotNull(config);
            Assert.Equal("Bank of Commonwealth", config.BankName);
            Assert.NotEmpty(config.CorrespondentAccounts);
        }

        [Fact]
        public async Task ValidateCorrespondentAccount_WithValidSwift_ShouldReturnTrue()
        {
            var result = await _service.ValidateCorrespondentAccountAsync("CHASUS33", "USD");
            Assert.True(result);
        }

        [Fact]
        public async Task GetActivatedSystems_ShouldReturnSystemsList()
        {
            var systems = await _service.GetActivatedSystemsAsync();
            Assert.NotNull(systems);
            Assert.NotEmpty(systems);
        }
    }
}
