using FluentAssertions;
using KoreNet.Bankserv.SA.Core.Entities;
using KoreNet.Bankserv.SA.Core.Enums;
using KoreNet.Cases.Core.Entities;
using KoreNet.Cases.Core.Enums;
using Xunit;

namespace KoreNet.SA.IntegrationTests;

public class TenantIsolationTests
{
    [Fact]
    public void BankservFile_EnforcesTenantId()
    {
        var tenantId = Guid.NewGuid();
        var file = BankservFile.Create(tenantId, "test.eft", "abc123", BankservFileType.EftBatch, 1024, "{}", "test");
        file.TenantId.Should().Be(tenantId);
        file.TenantId.Should().NotBe(Guid.Empty);
    }

    [Fact]
    public void Case_EnforcesTenantId()
    {
        var tenantId = Guid.NewGuid();
        var c = Case.Create(tenantId, CaseType.PostingDelayBank, CaseSeverity.High, "ops", null, "{}", Guid.NewGuid(), "test");
        c.TenantId.Should().Be(tenantId);
        c.TenantId.Should().NotBe(Guid.Empty);
    }

    [Fact]
    public void DifferentTenants_ProduceDifferentEntities()
    {
        var tenant1 = Guid.NewGuid();
        var tenant2 = Guid.NewGuid();

        var file1 = BankservFile.Create(tenant1, "f1.eft", "hash1", BankservFileType.EftBatch, 100, "{}", "test");
        var file2 = BankservFile.Create(tenant2, "f2.eft", "hash2", BankservFileType.EftBatch, 200, "{}", "test");

        file1.TenantId.Should().NotBe(file2.TenantId);
        file1.Id.Should().NotBe(file2.Id);
    }
}
