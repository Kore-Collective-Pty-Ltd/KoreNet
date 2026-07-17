using FluentAssertions;
using KoreNet.Workspace.Core.FailGate;
using Xunit;

namespace KoreNet.Workspace.Host.Tests;

public sealed class WorkspaceFailGateCatalogTests
{
    [Fact]
    public void ValidateOrThrow_Passes_ForCurrentCatalog()
    {
        var act = () => WorkspaceFailGateCatalog.ValidateOrThrow("corr-catalog-001");

        act.Should().NotThrow();
    }

    [Fact]
    public void GetAllCodes_AreUnique()
    {
        var all = WorkspaceFailGateCatalog.GetAllCodes();

        all.Should().OnlyHaveUniqueItems();
        all.Should().NotBeEmpty();
    }
}