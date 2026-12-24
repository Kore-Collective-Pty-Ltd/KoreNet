using FluentAssertions;
using Xunit;
using KoreNet.Persistence.SqlServer.Tests.TestSupport;

namespace KoreNet.Persistence.SqlServer.Tests;

/// <summary>
/// Regression guard for the Interceptors-namespace shadowing bug:
/// Abstractions.IAuditableEntity/IAppendOnlyEntity are what BaseEntity and
/// AppendOnlyEntity implement; AuditInterceptor must bind these (not the
/// same-named setter contracts in the Interceptors namespace) or audit
/// stamping and immutability silently never fire.
/// </summary>
public class ContractBindingTests
{
    [Fact]
    public void Entities_implement_abstractions_contracts_not_interceptor_setter_contracts()
    {
        var w = new TestWidget();
        (w is KoreNet.Persistence.SqlServer.Abstractions.IAuditableEntity).Should().BeTrue("widget should be Abstractions.IAuditableEntity");
        (w is KoreNet.Persistence.SqlServer.Abstractions.ITenantEntity).Should().BeTrue();
        var e = new TestLedgerEntry();
        (e is KoreNet.Persistence.SqlServer.Abstractions.IAppendOnlyEntity).Should().BeTrue();
    }
}
