using System.Reflection;
using FluentAssertions;
using KoreNet.AzureSql.Entities.Settlement;
using KoreNet.AzureSql.Services;
using Xunit;

namespace KoreNet.AzureSql.Tests;

/// <summary>
/// Guards the rules that stop a status field standing in for bank evidence.
/// </summary>
public class SettlementEvidenceBoundaryTests
{
    private static readonly Type Impl = typeof(KoreNetDataGrpcService);

    private static MethodInfo Rpc(string name) =>
        Impl.GetMethod(name, BindingFlags.Public | BindingFlags.Instance)
        ?? throw new InvalidOperationException($"{name} not found");

    [Theory]
    [InlineData("CreateTransaction")]
    [InlineData("GetTransaction")]
    [InlineData("UpdateTransactionStatus")]
    [InlineData("ListTransactions")]
    [InlineData("CreateSettlement")]
    [InlineData("GetSettlement")]
    [InlineData("UpdateSettlementStatus")]
    public void Rpc_is_backed_by_a_real_table_not_a_stub(string name)
    {
        // These seven were UNIMPLEMENTED until payments.payment_instructions and
        // settlement.settlements existed on Azure SQL.
        Rpc(name).DeclaringType.Should().Be(Impl);
        KoreNetDataGrpcService.PendingMigration.Keys
            .Should().NotContain(["transactions", "settlement"]);
    }

    [Fact]
    public void Only_genuinely_absent_domains_remain_pending()
    {
        // Emptied as tables landed: transactions and settlement with
        // PaymentsSettlementReconciliation, audit with EvidenceAuditStore,
        // compliance and krpt with KrptAndComplianceStore.
        KoreNetDataGrpcService.PendingMigration.Should().BeEmpty();
    }

    [Fact]
    public void States_asserting_bank_evidence_are_named_and_separate()
    {
        SettlementState.RequireBankEvidence
            .Should().BeEquivalentTo([SettlementState.Acknowledged, SettlementState.Final]);

        // PENDING and SUBMITTED assert only what KoreNet did, so they need no evidence.
        SettlementState.RequireBankEvidence
            .Should().NotContain([SettlementState.Pending, SettlementState.Submitted]);
    }

    [Fact]
    public void Every_evidence_bearing_state_is_a_real_state()
    {
        SettlementState.RequireBankEvidence
            .Should().BeSubsetOf(SettlementState.All);
    }

    [Fact]
    public void Rejected_and_returned_do_not_require_bank_evidence_to_record()
    {
        // A rejection is itself the bank's answer; refusing to record one without
        // separate evidence would strand the unhappy path.
        SettlementState.RequireBankEvidence
            .Should().NotContain([SettlementState.Rejected, SettlementState.Returned]);
    }

    [Fact]
    public void Sql_list_helpers_cover_the_same_states_as_the_model()
    {
        foreach (var s in SettlementState.All)
        {
            SettlementState.SqlInList().Should().Contain($"'{s}'");
        }

        foreach (var s in SettlementState.RequireBankEvidence)
        {
            SettlementState.SqlEvidenceRequiredList().Should().Contain($"'{s}'");
        }
    }
}
