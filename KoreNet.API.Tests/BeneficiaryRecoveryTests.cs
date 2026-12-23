using System.Reflection;
using System.Security.Claims;
using Fabric.Data.Entities;
using KoreNet.API.Controllers;
using KoreNet.API.Services;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Xunit;

namespace KoreNet.API.Tests;

public class BeneficiaryRecoveryTests
{
    [Theory]
    [InlineData("Sql", "fabric.treasury_vault_entitlements")]
    [InlineData("BeneficiarySql", "fabric.treasury_vault_beneficiaries")]
    public void VaultQueriesUseOneNativeAzureSqlRowLimit(string field, string table)
    {
        var sql = Assert.IsType<string>(typeof(SqlVaultEntitlementStore)
            .GetField(field, BindingFlags.NonPublic | BindingFlags.Static)!.GetRawConstantValue());
        Assert.Contains("FROM " + table, sql);
        Assert.Equal(2, sql.Split("TOP 1").Length);
        Assert.DoesNotContain("LIMIT", sql);
        Assert.Contains("tenant_id = @tenant", sql);
        Assert.Contains("vault_id = @vault", sql);
        Assert.Contains("currency = @currency", sql);
        Assert.Contains("is_active = 1", sql);
        Assert.Contains("expires_at_utc > SYSUTCDATETIME()", sql);
        if (field == "BeneficiarySql") Assert.Contains("beneficiary_account = @beneficiary", sql);
        else
        {
            Assert.Contains("principal_id = @principal", sql);
            Assert.Contains("max_amount >= @amount", sql);
        }
    }

    [Theory]
    [InlineData(false, 0, false)]
    [InlineData(false, 1, false)]
    [InlineData(false, 2, true)]
    [InlineData(true, 2, false)]
    public void ReconciliationNeverPicksTheFirstOfSeveralRows(bool queue, int count, bool expected)
        => Assert.Equal(expected, BeneficiaryReleaseReadController.IsAmbiguous(queue, count));

    [Fact]
    public void OnlyExplicitUnpostedReleasesAreCandidates()
    {
        const string state = BeneficiaryReleaseReadController.Released;
        var valid = new SettlementTransactionEntity { Status = state };
        SettlementTransactionEntity[] rows = { valid, new() { Status = "SETTLED" }, new() { Status = "BANK_ACCEPTED" },
            new() { Status = state, GlPosted = true }, new() { Status = state, PostedAt = DateTime.UtcNow } };
        Assert.Same(valid, Assert.Single(BeneficiaryReleaseReadController.OutstandingReleases(rows.AsQueryable())));
    }

    [Fact]
    public async Task MissingGrantAndFailedLookupAreDifferentOutcomes()
    {
        var grants = new Mock<IVaultEntitlementStore>(MockBehavior.Strict);
        grants.SetupSequence(g => g.IsEntitledAsync("tenant", "caller", "vault", 10m, "USD", default))
            .ReturnsAsync(false).ThrowsAsync(new InvalidOperationException("offline"));
        var controller = new BeneficiaryReleaseReadController(null!, grants.Object,
            NullLogger<BeneficiaryReleaseReadController>.Instance)
        {
            ControllerContext = new ControllerContext { HttpContext = new DefaultHttpContext() }
        };
        Assert.IsType<ForbidResult>(await controller.Reconcile("vault", 10m, "USD"));
        controller.HttpContext.User = new ClaimsPrincipal(new ClaimsIdentity(new[]
        {
            new Claim(ClaimTypes.NameIdentifier, "caller"), new Claim("tenant", "tenant")
        }, "test"));
        Assert.IsType<BadRequestObjectResult>(await controller.Reconcile("vault", 0m, "USD"));
        Assert.IsType<ForbidResult>(await controller.Reconcile("vault", 10m, "USD"));
        var unavailable = Assert.IsType<ObjectResult>(await controller.Reconcile("vault", 10m, "USD"));
        Assert.Equal(503, unavailable.StatusCode);
    }

    [Theory]
    [InlineData("INITIATED_AWAITING_BANK_CONFIRMATION")]
    [InlineData("SETTLED_INTERNAL")]
    [InlineData("SETTLED")]
    [InlineData("FAILED")]
    [InlineData(null)]
    public void EscrowStatusAloneCannotProveDebit(string? status)
    {
        Assert.Null(EscrowStatusController.DebitEvidence(status));
        Assert.False(EscrowStatusController.DebitEvidence("VAULT_DEBIT_FAILED"));
    }

    [Fact]
    public void CompatibilityRoutesCannotIssueSyntheticEvidence()
    {
        var v1 = new V1CompatibilityController(NullLogger<V1CompatibilityController>.Instance,
            null!, null!, null!, null!);
        foreach (var result in new[] { v1.RegisterBeneficiary(default), v1.VerifyBeneficiary(default),
            v1.VerifyBankAccount(default), v1.CreateEscrowV1(default) })
            Assert.Equal(503, Assert.IsType<ObjectResult>(result).StatusCode);
    }
}
