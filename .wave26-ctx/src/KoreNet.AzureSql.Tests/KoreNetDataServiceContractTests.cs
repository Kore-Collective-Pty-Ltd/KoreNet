using System.Globalization;
using System.Reflection;
using FluentAssertions;
using Grpc.Core;
using KoreNet.AzureSql.Grpc;
using KoreNet.AzureSql.Services;
using Xunit;

namespace KoreNet.AzureSql.Tests;

/// <summary>
/// Guards the data boundary contract.
/// </summary>
/// <remarks>
/// The predecessor, <c>Fabric.Data/Services/DatabaseGrpcService.cs</c>, existed as
/// source for years but was excluded from its project's Compile allowlist by a
/// circular dependency, so no server was ever built behind a contract that
/// callers were already coded against. These tests assert the implementation is
/// actually compiled and complete.
/// </remarks>
public class KoreNetDataServiceContractTests
{
    private static readonly Type Impl = typeof(KoreNetDataGrpcService);

    /// <summary>Every RPC on the superseded korenet.database.DatabaseService.</summary>
    private static readonly string[] SupersededRpcs =
    [
        "CreateTransaction", "GetTransaction", "UpdateTransactionStatus", "ListTransactions",
        "CreateSettlement", "GetSettlement", "UpdateSettlementStatus",
        "CreateAuditEvent", "GetAuditTrail",
        "RunComplianceCheck", "GetComplianceReport",
        "TriggerKRPT", "GetKRPTStatus",
        "HealthCheck",
    ];

    private static readonly string[] BankStatementRpcs =
    [
        "IngestBankStatement", "GetBankStatement", "ListBankStatements",
        "ListStatementEntries", "FindEntryByUetr", "RecordCollectionAttempt",
    ];

    [Fact]
    public void Server_implementation_is_compiled_into_the_assembly()
    {
        var found = Impl.Assembly.GetTypes()
            .SingleOrDefault(t => t.Name == nameof(KoreNetDataGrpcService));

        found.Should().NotBeNull(
            "a contract with no compiled server lets callers bind to something that never answers");
    }

    [Fact]
    public void Server_derives_from_the_generated_base()
    {
        Impl.BaseType.Should().Be(typeof(KoreNetDataService.KoreNetDataServiceBase));
    }

    [Theory]
    [MemberData(nameof(AllRpcs))]
    public void Every_rpc_is_overridden(string rpc)
    {
        var method = Impl.GetMethod(rpc, BindingFlags.Public | BindingFlags.Instance);

        method.Should().NotBeNull($"{rpc} must be implemented, not inherited as a throwing stub");
        method!.DeclaringType.Should().Be(Impl,
            $"{rpc} is inherited from the generated base, so it would return UNIMPLEMENTED " +
            "with no explanation of why");
    }

    public static TheoryData<string> AllRpcs
    {
        get
        {
            var data = new TheoryData<string>();
            foreach (var r in SupersededRpcs.Concat(BankStatementRpcs))
            {
                data.Add(r);
            }

            return data;
        }
    }

    [Fact]
    public void Nothing_was_dropped_when_folding_the_superseded_service()
    {
        var implemented = Impl.GetMethods(BindingFlags.Public | BindingFlags.Instance)
            .Where(m => m.DeclaringType == Impl)
            .Select(m => m.Name)
            .ToHashSet(StringComparer.Ordinal);

        implemented.Should().Contain(SupersededRpcs);
    }

    [Fact]
    public void Pending_domains_name_the_table_they_await()
    {
        // Empty now that every domain has a table. If one is ever added back it
        // must name a schema-qualified table, so the gap stays actionable.
        foreach (var (domain, table) in KoreNetDataGrpcService.PendingMigration)
        {
            table.Should().Contain(".",
                $"'{domain}' should name a schema-qualified table so the gap is actionable");
        }
    }

    [Fact]
    public void No_rpc_returns_unimplemented()
    {
        KoreNetDataGrpcService.PendingMigration.Should().BeEmpty(
            "every RPC is now backed by a table on Azure SQL");
    }

    [Fact]
    public void Money_rejects_a_value_it_cannot_parse()
    {
        var act = () => KoreNetDataGrpcService.Money("not-a-number", "amount");

        act.Should().Throw<RpcException>()
            .Which.Status.StatusCode.Should().Be(StatusCode.InvalidArgument);
    }

    [Fact]
    public void Money_does_not_default_an_unparseable_value_to_zero()
    {
        // Silently defaulting money to zero is how a statement balances on paper
        // and not in fact.
        var act = () => KoreNetDataGrpcService.Money("", "amount");

        act.Should().Throw<RpcException>();
    }

    // Expected values stay strings: an InlineData decimal literal is compiled as a
    // double, which rounded 1234567890123456.78 to 1234567890123460 - the exact
    // defect the decimal(38,2) column type exists to prevent.
    [Theory]
    [InlineData("1234567890123456.78")]
    [InlineData("-0.01")]
    [InlineData("0.00")]
    [InlineData("99999999999999999999.99")]
    public void Money_parses_invariant_decimals_without_loss(string input)
    {
        KoreNetDataGrpcService.Money(input, "amount")
            .Should().Be(decimal.Parse(input, CultureInfo.InvariantCulture));
    }

    [Theory]
    [InlineData(0, 0, 1, 100)]
    [InlineData(-5, 50, 1, 50)]
    [InlineData(3, 10, 3, 10)]
    [InlineData(1, 100000, 1, 100)]
    public void Paging_is_clamped(int page, int limit, int expectedPage, int expectedLimit)
    {
        var (p, l) = KoreNetDataGrpcService.Paging(page, limit);

        p.Should().Be(expectedPage);
        l.Should().Be(expectedLimit);
    }
}
