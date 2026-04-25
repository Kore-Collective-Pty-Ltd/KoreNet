using System.Reflection;
using FluentAssertions;
using KoreNet.Compliance.SA.Application.Services;
using KoreNet.Compliance.SA.Core.Enums;
using KoreNet.Compliance.SA.Host.Controllers;
using KoreNet.Compliance.SA.Infrastructure.Persistence;
using KoreNet.Compliance.SA.Infrastructure.Repositories;
using Microsoft.AspNetCore.Mvc;
using Microsoft.EntityFrameworkCore;
using Microsoft.Extensions.Logging.Abstractions;
using Xunit;

namespace KoreNet.Compliance.SA.Tests.Integration;

public sealed class ComplianceSaControllerIntegrationTests
{
    [Fact]
    public async Task ClassifyHold_PersistsHoldAndBasis_AndReturnsCompositePayload()
    {
        await using var db = CreateDbContext();
        var controller = CreateController(db);
        var tenantId = Guid.NewGuid();
        var transactionId = Guid.NewGuid();

        var result = await controller.ClassifyHold(new ComplianceSaController.ClassifyHoldRequest(
            tenantId,
            transactionId,
            "acct-hash-01",
            ComplianceFlagType.SanctionsHold,
            ComplianceSource.Regulator,
            "FICA s42",
            "aml.ops@korenet",
            30,
            "{\"case\":\"A1\"}",
            "tester"),
            CancellationToken.None);

        var ok = result.Should().BeOfType<OkObjectResult>().Subject;
        ReadProperty(ok.Value, "hold").Should().NotBeNull();
        ReadProperty(ok.Value, "basis").Should().NotBeNull();

        db.ComplianceFlags.Should().ContainSingle();
        db.ComplianceBases.Should().ContainSingle();

        var hold = await db.ComplianceFlags.SingleAsync();
        hold.TenantId.Should().Be(tenantId);
        hold.TransactionId.Should().Be(transactionId);
        hold.Status.Should().Be(ComplianceFlagStatus.Active);
    }

    [Fact]
    public async Task SearchHolds_ReturnsFilteredItemsAndTotal()
    {
        await using var db = CreateDbContext();
        var controller = CreateController(db);

        await controller.ClassifyHold(new ComplianceSaController.ClassifyHoldRequest(
            Guid.NewGuid(), Guid.NewGuid(), "acct-a", ComplianceFlagType.Edd, ComplianceSource.Internal,
            null, null, null, null, "tester"), CancellationToken.None);

        await controller.ClassifyHold(new ComplianceSaController.ClassifyHoldRequest(
            Guid.NewGuid(), Guid.NewGuid(), "acct-b", ComplianceFlagType.PepReview, ComplianceSource.Bank,
            null, null, null, null, "tester"), CancellationToken.None);

        var result = await controller.SearchHolds(ComplianceFlagType.Edd, ComplianceFlagStatus.Active, 50, CancellationToken.None);

        var ok = result.Should().BeOfType<OkObjectResult>().Subject;
        var items = ReadProperty(ok.Value, "items").Should().BeAssignableTo<IEnumerable<object>>().Subject.ToList();
        var total = ReadProperty(ok.Value, "total");

        items.Should().HaveCount(1);
        total.Should().Be(1);
        ReadProperty(items[0], "FlagType").Should().Be(ComplianceFlagType.Edd);
    }

    [Fact]
    public async Task ChangeStatus_UpdatesPersistedHold()
    {
        await using var db = CreateDbContext();
        var controller = CreateController(db);

        var create = await controller.ClassifyHold(new ComplianceSaController.ClassifyHoldRequest(
            Guid.NewGuid(), Guid.NewGuid(), "acct-c", ComplianceFlagType.InternalReview, ComplianceSource.Automated,
            null, null, null, null, "tester"), CancellationToken.None);

        var hold = ReadProperty(create.As<OkObjectResult>().Value, "hold");
        var holdId = (Guid)ReadProperty(hold, "Id");

        var result = await controller.ChangeStatus(
            holdId,
            new ComplianceSaController.ChangeComplianceStatusRequest(ComplianceFlagStatus.Escalated, "reviewer"),
            CancellationToken.None);

        result.Should().BeOfType<OkObjectResult>();
        var persisted = await db.ComplianceFlags.SingleAsync(x => x.Id == holdId);
        persisted.Status.Should().Be(ComplianceFlagStatus.Escalated);
        persisted.UpdatedBy.Should().Be("reviewer");
    }

    [Fact]
    public async Task GetActiveHoldByTransaction_ReturnsNotFound_WhenNoActiveHoldExists()
    {
        await using var db = CreateDbContext();
        var controller = CreateController(db);
        var transactionId = Guid.NewGuid();

        var result = await controller.GetActiveHoldByTransaction(transactionId, CancellationToken.None);

        var notFound = result.Should().BeOfType<NotFoundObjectResult>().Subject;
        ReadProperty(notFound.Value, "transactionId").Should().Be(transactionId);
    }

    private static ComplianceDbContext CreateDbContext()
    {
        var options = new DbContextOptionsBuilder<ComplianceDbContext>()
            .UseInMemoryDatabase(Guid.NewGuid().ToString("N"))
            .Options;

        return new ComplianceDbContext(options);
    }

    private static ComplianceSaController CreateController(ComplianceDbContext db)
    {
        var flagRepo = new ComplianceFlagRepository(db);
        var basisRepo = new ComplianceBasisRepository(db);
        var service = new ComplianceClassificationService(flagRepo, basisRepo, NullLogger<ComplianceClassificationService>.Instance);
        return new ComplianceSaController(service, NullLogger<ComplianceSaController>.Instance);
    }

    private static object ReadProperty(object? instance, string propertyName)
    {
        instance.Should().NotBeNull();
        var property = instance!.GetType().GetProperty(propertyName, BindingFlags.Instance | BindingFlags.Public | BindingFlags.IgnoreCase);
        property.Should().NotBeNull($"property {propertyName} should exist on {instance.GetType().Name}");
        return property!.GetValue(instance)!;
    }
}