using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging.Abstractions;
using Moq;
using Sentinel.Core.Services;
using Xunit;

namespace Sentinel.FailClosed.Tests;

/// <summary>
/// Verifies the HSM vault service refuses to fabricate a custom RBAC role at runtime:
/// role definitions must be provisioned via governed IaC, so the call fails closed.
/// </summary>
public class HsmVaultFailClosedTests
{
    private static HSMVaultService BuildService()
        => new(
            NullLogger<HSMVaultService>.Instance,
            Mock.Of<IConfiguration>(),
            Mock.Of<IAuditLogService>());

    [Fact]
    public async Task CreateCustomRBACRole_FailsClosed()
    {
        var svc = BuildService();
        await Assert.ThrowsAsync<InvalidOperationException>(
            () => svc.CreateCustomRBACRoleAsync("custom-role", new List<string> { "read", "write" }));
    }
}
