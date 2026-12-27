using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using global::Common.Fabric.Audit;
using KoreNet.API.Models;
using KoreNet.API.Services;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class PaymentInitiationApprovalTests
{
    private static ApprovalWorkflowService ApprovalService() =>
        new(Mock.Of<IAuditTrail>(),
            Mock.Of<global::Common.Fabric.Security.IEncryptionService>(),
            Mock.Of<global::Common.Fabric.Messaging.IMessageBus>(),
            new Microsoft.Extensions.Caching.Distributed.MemoryDistributedCache(
                Microsoft.Extensions.Options.Options.Create(
                    new Microsoft.Extensions.Caching.Memory.MemoryDistributedCacheOptions())),
            NullLogger<ApprovalWorkflowService>.Instance,
            new ConfigurationBuilder().AddInMemoryCollection(
                new Dictionary<string, string?> { ["Approvals:RecordIntegrityKey"] = "test-approval-integrity-key" }).Build());

    [Theory]
    [InlineData(0)]
    [InlineData(2)]
    public async Task InvalidQuorumCannotCreateAnApproval(int count)
    {
        var service = ApprovalService();
        await service.CreateApprovalRuleAsync(new ApprovalRule
        {
            PaymentType = "bank_transfer", Currency = "ZAR",
            RequiredApprovers = new[] { "checker", "CHECKER" }, RequiredApprovalCount = count
        });
        await Assert.ThrowsAsync<ApprovalRuleRequiredException>(() =>
            service.InitiatePaymentApprovalAsync(new PaymentInitiationRequest
            {
                ConsentId = "demo", DebtorAccountId = "a", CreditorAccountId = "b",
                Currency = "ZAR", Amount = 10m
            }, "maker"));
        Assert.Empty(await service.GetApprovalQueueAsync());
    }

    [Fact]
    public async Task EachInitiationHasAnIndependentPendingApproval()
    {
        var service = ApprovalService();
        var instruction = new PaymentInitiationRequest
        {
            ConsentId = "consent", DebtorAccountId = "source", CreditorAccountId = "beneficiary",
            Currency = "ZAR", Amount = 12.35m
        };
        await Assert.ThrowsAsync<ApprovalRuleRequiredException>(
            () => service.InitiatePaymentApprovalAsync(instruction, "maker"));
        await service.CreateApprovalRuleAsync(new ApprovalRule
        {
            PaymentType = "bank_transfer", Currency = "ZAR",
            RequiredApprovers = new[] { "checker" }, RequiredApprovalCount = 1
        });
        var first = await service.InitiatePaymentApprovalAsync(instruction, "maker");
        instruction.Amount = 15.12m;
        var second = await service.InitiatePaymentApprovalAsync(instruction, "maker");
        Assert.True(Guid.TryParse(first.RequestId, out _));
        Assert.True(Guid.TryParse(second.RequestId, out _));
        Assert.NotEqual(first.RequestId, second.RequestId);
        Assert.NotEqual(first.PaymentId, second.PaymentId);
        Assert.Equal(ApprovalStatus.Pending, first.Status);
        Assert.Equal(ApprovalStatus.Pending, second.Status);
        Assert.Equal(12.35m, (await service.GetApprovalRequestAsync(first.RequestId)).Amount);
        Assert.Equal(15.12m, (await service.GetApprovalRequestAsync(second.RequestId)).Amount);
    }
}
