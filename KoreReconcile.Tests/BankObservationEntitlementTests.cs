using KoreReconcile.Services.Connectors;
using Microsoft.Extensions.Options;

namespace KoreReconcile.Tests
{
    public sealed class BankObservationEntitlementTests
    {
        private const string Uetr = "abcde123-4567-4890-abcd-123456789abc";

        [Fact]
        public void EmptyConfiguration_DeniesEveryOperation()
        {
            var resolver = Create(new BankObservationEntitlementOptions());
            foreach (var operation in Enum.GetValues<BankObservationOperation>())
                Assert.False(resolver.Allows(Request() with { Operation = operation }));
            Assert.False(resolver.Allows(null!));
        }

        [Fact]
        public void ExactTuple_AllowsOnlyExplicitGrants()
        {
            var configuration = Configuration();
            configuration.Entries[0].Operations = Enum.GetValues<BankObservationOperation>().ToList();
            var resolver = Create(configuration);
            foreach (var operation in Enum.GetValues<BankObservationOperation>())
                Assert.True(resolver.Allows(Request() with { Operation = operation }));
            Assert.True(resolver.Allows(Request() with { CorrelationId = "another-correlation", CausationId = "another-causation" }));
        }

        [Theory]
        [InlineData("tenant-2")]
        [InlineData("TENANT-1")]
        [InlineData("tenant")]
        [InlineData("tenant-1-extra")]
        [InlineData("*")]
        [InlineData(null)]
        public void TenantMismatch_Denies(string? tenantId)
        {
            Assert.False(Create(Configuration()).Allows(Request() with { TenantId = tenantId! }));
        }

        [Theory]
        [InlineData("entity-2")]
        [InlineData("ENTITY-1")]
        [InlineData("entity")]
        [InlineData("entity-1-extra")]
        [InlineData("*")]
        public void EntityMismatch_Denies(string entityId)
        {
            Assert.False(Create(Configuration()).Allows(Request() with { EntityId = entityId }));
        }

        [Theory]
        [InlineData("BANKB")]
        [InlineData("banka")]
        [InlineData("BANK")]
        [InlineData("BANKA-ALIAS")]
        [InlineData("*")]
        public void BankMismatch_Denies(string bankCode)
        {
            Assert.False(Create(Configuration()).Allows(Request() with { BankCode = bankCode }));
        }

        [Fact]
        public void UetrMismatch_DeniesIncludingDifferentDFormatCasing()
        {
            var resolver = Create(Configuration());
            Assert.False(resolver.Allows(Request() with { Uetr = "abcde123-4567-4890-abcd-123456789abd" }));
            Assert.False(resolver.Allows(Request() with { Uetr = Uetr.ToUpperInvariant() }));
            Assert.False(resolver.Allows(Request() with { Uetr = Guid.Parse(Uetr).ToString("N") }));
            var configuration = Configuration();
            configuration.Entries[0].Uetr = Uetr.ToUpperInvariant();
            var upperCaseResolver = Create(configuration);
            Assert.True(upperCaseResolver.Allows(Request() with { Uetr = Uetr.ToUpperInvariant() }));
            Assert.False(upperCaseResolver.Allows(Request()));
        }

        [Fact]
        public void AmountAndCurrency_AreBoundTogetherWithoutRounding()
        {
            var configuration = Configuration();
            configuration.Entries.Add(Entry());
            configuration.Entries[1].Amount = 2m;
            configuration.Entries[1].Currency = "USD";
            var resolver = Create(configuration);
            Assert.True(resolver.Allows(Request()));
            Assert.True(resolver.Allows(Request() with { Amount = 2m, Currency = "USD" }));
            Assert.False(resolver.Allows(Request() with { Amount = 2m }));
            Assert.False(resolver.Allows(Request() with { Currency = "USD" }));
            Assert.False(resolver.Allows(Request() with { Amount = 1.0000000000000000000000000001m }));
            Assert.False(resolver.Allows(Request() with { Amount = 0m }));
            Assert.False(resolver.Allows(Request() with { Amount = -1m }));
            Assert.False(resolver.Allows(Request() with { Currency = "zar" }));
        }

        [Fact]
        public void OperationBinding_DeniesUnlistedAndUnknownOperations()
        {
            var resolver = Create(Configuration());
            Assert.True(resolver.Allows(Request()));
            foreach (var operation in new[] { BankObservationOperation.Nostro, BankObservationOperation.Gpi,
                BankObservationOperation.Inbound, (BankObservationOperation)999, (BankObservationOperation)(-1) })
                Assert.False(resolver.Allows(Request() with { Operation = operation }));
        }

        [Fact]
        public void InvalidConfiguration_ThrowsSanitizedOptionsValidationException()
        {
            var invalidChanges = new Action<BankObservationEntitlementOptions>[]
            {
                configuration => configuration.Entries = null!,
                configuration => configuration.Entries.Add(null!),
                configuration => configuration.Entries[0].TenantId = null!,
                configuration => configuration.Entries[0].TenantId = string.Empty,
                configuration => configuration.Entries[0].TenantId = new string('a', 129),
                configuration => configuration.Entries[0].EntityId = new string('a', 129),
                configuration => configuration.Entries[0].BankCode = new string('a', 33),
                configuration => configuration.Entries[0].EntityId = "entity/*",
                configuration => configuration.Entries[0].EntityId = "entity\u00e9",
                configuration => configuration.Entries[0].BankCode = "BANK A",
                configuration => configuration.Entries[0].BankCode = "BANKA\n",
                configuration => configuration.Entries[0].TenantId = "-_.:",
                configuration => configuration.Entries[0].TenantId = "*",
                configuration => configuration.Entries[0].Amount = 0m,
                configuration => configuration.Entries[0].Amount = -1m,
                configuration => configuration.Entries[0].Uetr = null!,
                configuration => configuration.Entries[0].Uetr = "not-a-uuid",
                configuration => configuration.Entries[0].Uetr = Guid.Empty.ToString("D"),
                configuration => configuration.Entries[0].Uetr = Guid.Parse(Uetr).ToString("N"),
                configuration => configuration.Entries[0].Uetr = Guid.Parse(Uetr).ToString("B"),
                configuration => configuration.Entries[0].Uetr = " " + Uetr,
                configuration => configuration.Entries[0].Currency = null!,
                configuration => configuration.Entries[0].Currency = "zar",
                configuration => configuration.Entries[0].Currency = "ZA",
                configuration => configuration.Entries[0].Currency = "ZARR",
                configuration => configuration.Entries[0].Currency = "ZA1",
                configuration => configuration.Entries[0].Operations = null!,
                configuration => configuration.Entries[0].Operations.Clear(),
                configuration => configuration.Entries[0].Operations.Add((BankObservationOperation)999),
                configuration => configuration.Entries[0].Operations.Add((BankObservationOperation)(-1)),
                configuration => configuration.Entries.Add(Entry()),
                configuration => configuration.Entries.Add(new BankObservationEntitlement
                {
                    TenantId = "tenant-1", EntityId = "entity-1", BankCode = "BANKA", Uetr = Uetr,
                    Amount = 1m, Currency = "ZAR", Operations = new() { BankObservationOperation.Gpi }
                })
            };

            foreach (var change in invalidChanges)
            {
                var configuration = Configuration();
                change(configuration);
                var error = Assert.Throws<OptionsValidationException>(() => Create(configuration));
                Assert.Equal(typeof(BankObservationEntitlementOptions), error.OptionsType);
                Assert.Equal(Options.DefaultName, error.OptionsName);
                Assert.Equal("Bank observation entitlement configuration is invalid.", error.Message);
                Assert.Equal(error.Message, Assert.Single(error.Failures));
                Assert.Null(error.InnerException);
                Assert.DoesNotContain(Uetr, error.ToString());
                Assert.DoesNotContain("tenant-1", error.ToString());
            }

            Assert.Throws<OptionsValidationException>(() =>
                new ConfiguredBankObservationEntitlements(Options.Create<BankObservationEntitlementOptions>(null!)));
        }

        [Fact]
        public void MutationIsolation_SnapshotsEntriesFieldsAndOperationLists()
        {
            var configuration = Configuration();
            var originalEntries = configuration.Entries;
            var originalEntry = originalEntries[0];
            var originalOperations = originalEntry.Operations;
            var resolver = Create(configuration);

            originalEntry.TenantId = "tenant-2";
            originalEntry.EntityId = "entity-2";
            originalEntry.BankCode = "BANKB";
            originalEntry.Uetr = "abcde123-4567-4890-abcd-123456789abd";
            originalEntry.Currency = "USD";
            originalEntry.Amount = 2m;
            originalOperations.Clear();
            originalOperations.Add(BankObservationOperation.Gpi);
            originalEntry.Operations = new() { BankObservationOperation.Inbound };
            originalEntries.Clear();
            originalEntries.Add(originalEntry);
            configuration.Entries = new() { originalEntry };

            Assert.True(resolver.Allows(Request()));
            Assert.False(resolver.Allows(Request() with { Operation = BankObservationOperation.Gpi }));
            Assert.False(resolver.Allows(Request() with { Operation = BankObservationOperation.Inbound }));
            Assert.False(resolver.Allows(Request() with
            {
                TenantId = originalEntry.TenantId, EntityId = originalEntry.EntityId,
                BankCode = originalEntry.BankCode, Uetr = originalEntry.Uetr,
                Currency = originalEntry.Currency, Amount = originalEntry.Amount,
                Operation = BankObservationOperation.Inbound
            }));
            configuration.Entries = null!;
            Assert.True(resolver.Allows(Request()));
        }

        private static ConfiguredBankObservationEntitlements Create(BankObservationEntitlementOptions configuration) =>
            new(Options.Create(configuration));

        private static BankObservationEntitlementOptions Configuration() => new() { Entries = new() { Entry() } };

        private static BankObservationEntitlement Entry() => new()
        {
            TenantId = "tenant-1", EntityId = "entity-1", BankCode = "BANKA", Uetr = Uetr,
            Amount = 1m, Currency = "ZAR", Operations = new() { BankObservationOperation.Ack }
        };

        private static BankObservationRequest Request() =>
            new("tenant-1", "entity-1", "correlation-1", "causation-1", "BANKA", Uetr, 1m, "ZAR", BankObservationOperation.Ack);
    }
}