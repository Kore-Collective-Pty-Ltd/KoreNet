using System;
using System.Collections.Generic;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Fabric.Data.Data;
using Fabric.Data.Entities;
using Fabric.Data.Repositories;
using KoreNet.API.Controllers;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.API.Tests
{
    /// <summary>
    /// The credit and GL-post routes previously asserted SETTLED / SPENDABLE / glPosted
    /// from a UETR alone. These pin the refusal when no bank ever confirmed the payment.
    /// </summary>
    public class TransferExecutionControllerEvidenceTests
    {
        private sealed class StubLookup : IBankConfirmationLookup
        {
            private readonly bool _hasConfirmation;
            private readonly Exception? _failure;

            public StubLookup(bool hasConfirmation = false, Exception? failure = null)
            {
                _hasConfirmation = hasConfirmation;
                _failure = failure;
            }

            public string? LastUetr { get; private set; }

            public Task<bool> HasConfirmationAsync(string? uetr, CancellationToken ct = default)
            {
                LastUetr = uetr;
                if (_failure != null)
                    throw _failure;
                return Task.FromResult(_hasConfirmation);
            }
        }

        private static FabricDbContext NewContext() =>
            new FabricDbContext(
                new DbContextOptionsBuilder<FabricDbContext>()
                    .UseInMemoryDatabase(Guid.NewGuid().ToString("N"))
                    .Options);

        private static async Task<(FabricDbContext Context, SettlementTransactionEntity Txn)> SeedAsync()
        {
            var context = NewContext();
            var txn = new SettlementTransactionEntity
            {
                Id = Guid.NewGuid(),
                PaymentId = "KORE-TEST-1",
                Uetr = "33405611-69b2-4547-a3ca-c1ce0f91466a",
                Status = "PENDING",
                Amount = 50_000m,
                Currency = "ZAR",
            };
            context.SettlementTransactions.Add(txn);
            await context.SaveChangesAsync();
            return (context, txn);
        }

        private static JsonElement Request(string uetr) =>
            JsonDocument.Parse($"{{\"uetr\":\"{uetr}\"}}").RootElement;

        private static TransferExecutionController Controller(
            FabricDbContext context, IBankConfirmationLookup lookup) =>
            new TransferExecutionController(
                context, NullLogger<TransferExecutionController>.Instance, lookup);

        [Fact]
        public async Task Credit_refuses_when_no_bank_confirmation_exists()
        {
            var (context, txn) = await SeedAsync();
            var controller = Controller(context, new StubLookup(hasConfirmation: false));

            var result = await controller.CreditTransfer(Request(txn.Uetr!), CancellationToken.None);

            var status = Assert.IsType<ObjectResult>(result);
            Assert.Equal(409, status.StatusCode);
            Assert.Contains("BANK_CONFIRMATION_REQUIRED", JsonSerializer.Serialize(status.Value));

            var reloaded = await context.SettlementTransactions.FindAsync(txn.Id);
            Assert.Equal("PENDING", reloaded!.Status);
            Assert.False(reloaded.GlPosted);
            Assert.Null(reloaded.SettledAt);
        }

        [Fact]
        public async Task GlPost_refuses_when_no_bank_confirmation_exists()
        {
            var (context, txn) = await SeedAsync();
            var controller = Controller(context, new StubLookup(hasConfirmation: false));

            var result = await controller.PostToCustomerAndGL(Request(txn.Uetr!), CancellationToken.None);

            var status = Assert.IsType<ObjectResult>(result);
            Assert.Equal(409, status.StatusCode);

            var reloaded = await context.SettlementTransactions.FindAsync(txn.Id);
            Assert.False(reloaded!.GlPosted);
            Assert.Null(reloaded.PostedAt);
        }

        [Fact]
        public async Task GlPost_proceeds_when_a_bank_confirmation_exists()
        {
            var (context, txn) = await SeedAsync();
            var lookup = new StubLookup(hasConfirmation: true);
            var controller = Controller(context, lookup);

            var result = await controller.PostToCustomerAndGL(Request(txn.Uetr!), CancellationToken.None);

            Assert.IsType<OkObjectResult>(result);
            Assert.Equal(txn.Uetr, lookup.LastUetr);

            var reloaded = await context.SettlementTransactions.FindAsync(txn.Id);
            Assert.True(reloaded!.GlPosted);
        }

        [Fact]
        public async Task Unreachable_evidence_store_does_not_post()
        {
            var (context, txn) = await SeedAsync();
            var controller = Controller(
                context, new StubLookup(failure: new InvalidOperationException("evidence store down")));

            var result = await controller.PostToCustomerAndGL(Request(txn.Uetr!), CancellationToken.None);

            var status = Assert.IsType<ObjectResult>(result);
            Assert.Equal(500, status.StatusCode);

            var reloaded = await context.SettlementTransactions.FindAsync(txn.Id);
            Assert.False(reloaded!.GlPosted);
            Assert.Equal("PENDING", reloaded.Status);
        }
    }
}
