using System;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using Fabric.Data.Repositories;
using KoreNet.API.Controllers;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KoreNet.API.Tests
{
    /// <summary>
    /// Integration coverage for the canonical settlement GL posting endpoint: the
    /// posting record must receive the tier-resolved account and provenance rather
    /// than blocking when no payment-specific mapping exists.
    /// </summary>
    public class TransferExecutionGlPostingTests : IDisposable
    {
        private readonly FabricDbContext _context;

        public TransferExecutionGlPostingTests()
        {
            var options = new DbContextOptionsBuilder<FabricDbContext>()
                .UseInMemoryDatabase(Guid.NewGuid().ToString("N"))
                .Options;
            _context = new FabricDbContext(options);
        }

        public void Dispose() => _context.Dispose();

        [Fact]
        public async Task PostToCustomerAndGl_BankAutoResolution_AssignsAccountAndPersistsProvenance()
        {
            var settlementId = Guid.NewGuid();
            _context.SettlementTransactions.Add(new SettlementTransactionEntity
            {
                Id = settlementId,
                PaymentId = "KORE-GL-TIER2-001",
                Status = "SETTLEMENT_PENDING_GL_POST",
                Amount = 1250.75m,
                Currency = "ZAR",
                BankName = "Standard Bank",
                BankSwift = "SBZAZAJJ",
                Uetr = "eb63b0d5-9a5f-4a4c-9d68-cbb8f2a71001",
                SettlementReference = "SET-GL-TIER2-001",
                CreatedAt = DateTime.UtcNow.AddMinutes(-5),
                SettledAt = DateTime.UtcNow.AddMinutes(-4)
            });
            _context.NostroAccounts.Add(new NostroAccountEntity
            {
                NostroAccountId = "NOSTRO-SB-ZAR-PRIMARY",
                VaultId = "V-SB-ZAR",
                BankName = "Standard Bank",
                SwiftCode = "SBZAZAJJ",
                AccountNumber = "1234567890",
                Currency = "ZAR",
                IsActive = true,
                EnableRealTimeSettlement = true,
                AccountRole = "Primary Settlement Nostro",
                CreatedAt = DateTime.UtcNow.AddDays(-2),
                UpdatedAt = DateTime.UtcNow
            });
            await _context.SaveChangesAsync();

            var controller = CreateController();
            using var document = JsonDocument.Parse($"{{\"settlementId\":\"{settlementId}\"}}");

            var actionResult = await controller.PostToCustomerAndGL(document.RootElement, CancellationToken.None);

            var ok = Assert.IsType<OkObjectResult>(actionResult);
            Assert.NotNull(ok.Value);

            var posted = await _context.SettlementTransactions.SingleAsync(t => t.Id == settlementId);
            Assert.True(posted.GlPosted);
            Assert.Equal("NOSTRO-SB-ZAR-PRIMARY", posted.GlAccount);
            Assert.NotNull(posted.Metadata);

            using var metadata = JsonDocument.Parse(posted.Metadata!);
            var resolution = metadata.RootElement.GetProperty("glResolution");
            Assert.Equal("TIER_2_BANK_AUTO_RESOLUTION", resolution.GetProperty("tier").GetString());
            Assert.Equal(2, resolution.GetProperty("tierNumber").GetInt32());
            Assert.Equal("nostro_accounts:NOSTRO-SB-ZAR-PRIMARY", resolution.GetProperty("source").GetString());
            Assert.Contains("KORE-GL-TIER2-001", resolution.GetProperty("originalAccountReference").GetString());
            Assert.True(resolution.GetProperty("provenance").GetArrayLength() >= 2);
        }

        private TransferExecutionController CreateController()
        {
            var confirmations = new Mock<IBankConfirmationLookup>();
            confirmations
                .Setup(c => c.HasConfirmationAsync(
                    It.IsAny<string?>(),
                    It.IsAny<decimal?>(),
                    It.IsAny<string?>(),
                    It.IsAny<CancellationToken>()))
                .ReturnsAsync(true);

            var audit = new Mock<global::Common.Fabric.Audit.IAuditTrail>();
            audit
                .Setup(a => a.LogAsync(It.IsAny<string>(), It.IsAny<object>()))
                .Returns(Task.CompletedTask);

            var resolver = new GlAccountResolutionService(
                _context,
                new ConfigurationBuilder().Build(),
                NullLogger<GlAccountResolutionService>.Instance);

            return new TransferExecutionController(
                _context,
                NullLogger<TransferExecutionController>.Instance,
                confirmations.Object,
                resolver,
                audit.Object);
        }
    }
}
