using FluentAssertions;
using Grpc.Core;
using KoreNet.AzureSql.Entities.Settlement;
using KoreNet.AzureSql.Grpc;
using KoreNet.AzureSql.Services;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.AzureSql.Tests;

/// <summary>
/// Invokes the RPCs rather than inspecting their inputs.
/// </summary>
/// <remarks>
/// An earlier suite asserted the CONTENTS of
/// <see cref="SettlementState.RequireBankEvidence"/> and passed with the guard in
/// <c>UpdateSettlementStatus</c> disabled — mutation-verified. Checking the data a
/// guard reads is not the same as checking the guard runs.
/// </remarks>
public class SettlementStatusGuardTests
{
    private static KoreNetDataGrpcService Service()
    {
        var options = new DbContextOptionsBuilder<KoreNetSqlDbContext>()
            .UseInMemoryDatabase($"guard-{Guid.NewGuid()}")
            .ConfigureWarnings(w => w.Ignore(
                Microsoft.EntityFrameworkCore.Diagnostics.InMemoryEventId.TransactionIgnoredWarning))
            .Options;

        return new KoreNetDataGrpcService(
            new KoreNetSqlDbContext(options),
            NullLogger<KoreNetDataGrpcService>.Instance);
    }

    private static ServerCallContext Ctx() => TestServerCallContext.Create();

    [Theory]
    [InlineData("ACKNOWLEDGED")]
    [InlineData("FINAL")]
    public async Task Cannot_assert_bank_evidence_through_a_status_update(string state)
    {
        var act = async () => await Service().UpdateSettlementStatus(
            new UpdateSettlementStatusRequest { SettlementId = "any", Status = state }, Ctx());

        var ex = await act.Should().ThrowAsync<RpcException>();
        ex.Which.Status.StatusCode.Should().Be(StatusCode.PermissionDenied);
        ex.Which.Status.Detail.Should().Contain("not evidence");
    }

    [Fact]
    public async Task An_unknown_state_is_rejected()
    {
        var act = async () => await Service().UpdateSettlementStatus(
            new UpdateSettlementStatusRequest { SettlementId = "any", Status = "DEFINITELY_PAID" },
            Ctx());

        var ex = await act.Should().ThrowAsync<RpcException>();
        ex.Which.Status.StatusCode.Should().Be(StatusCode.InvalidArgument);
    }

    [Theory]
    [InlineData("SUBMITTED")]
    [InlineData("REJECTED")]
    [InlineData("RETURNED")]
    public async Task States_that_assert_no_bank_evidence_reach_the_lookup(string state)
    {
        // Passing the guard means the call proceeds to load the settlement, which
        // is absent here — NotFound proves the guard let it through.
        var act = async () => await Service().UpdateSettlementStatus(
            new UpdateSettlementStatusRequest { SettlementId = "missing", Status = state }, Ctx());

        var ex = await act.Should().ThrowAsync<RpcException>();
        ex.Which.Status.StatusCode.Should().Be(StatusCode.NotFound);
    }

    [Fact]
    public async Task Creating_a_transaction_without_an_idempotency_key_is_refused()
    {
        var act = async () => await Service().CreateTransaction(
            new TransactionRequest { Amount = "10.00", Currency = "ZAR" }, Ctx());

        var ex = await act.Should().ThrowAsync<RpcException>();
        ex.Which.Status.StatusCode.Should().Be(StatusCode.InvalidArgument);
        ex.Which.Status.Detail.Should().Contain("idempotency_key");
    }

    [Fact]
    public async Task A_settlement_covering_several_instructions_is_refused()
    {
        var request = new SettlementRequest { Currency = "ZAR", TotalAmount = "10.00" };
        request.TransactionIds.AddRange(["a", "b"]);

        var act = async () => await Service().CreateSettlement(request, Ctx());

        var ex = await act.Should().ThrowAsync<RpcException>();
        ex.Which.Status.StatusCode.Should().Be(StatusCode.InvalidArgument);
        ex.Which.Status.Detail.Should().Contain("single bank acknowledgement");
    }

    [Fact]
    public async Task A_created_settlement_starts_pending_regardless_of_what_was_asked()
    {
        var svc = Service();
        await svc.CreateTransaction(
            NewTransaction("key-1", "100.00"), Ctx());

        var request = new SettlementRequest { Currency = "ZAR", TotalAmount = "100.00" };
        request.TransactionIds.Add("key-1");
        request.Parameters.Add("settlement_reference", "SETL-1");

        var response = await svc.CreateSettlement(request, Ctx());

        response.Status.Should().Be(SettlementState.Pending);
        response.Message.Should().Contain("bank evidence required");
    }

    [Fact]
    public async Task Replaying_the_same_idempotency_key_returns_the_stored_instruction()
    {
        var svc = Service();
        var first = await svc.CreateTransaction(NewTransaction("key-2", "250.00"), Ctx());
        var second = await svc.CreateTransaction(NewTransaction("key-2", "999.00"), Ctx());

        first.Message.Should().Be("created");
        second.Message.Should().Be("already exists");
        // The replay carried a different amount; the stored one must win.
        second.Amount.Should().Be("250.00");
    }

    private static TransactionRequest NewTransaction(string key, string amount)
    {
        var r = new TransactionRequest { Amount = amount, Currency = "ZAR" };
        r.Metadata.Add("idempotency_key", key);
        return r;
    }
}
