using OmegaOmega.KoreNet.Core.Domain;
using OmegaOmega.KoreNet.Infrastructure.Services;
using Xunit;

namespace OmegaOmega.KoreNet.Tests;

public class VisibilityServiceTests
{
    [Fact]
    public async Task GetByStatusAsync_FiltersCorrectly()
    {
        var svc = new ApiVisibilityService();

        var all = await svc.GetAllAsync();
        Assert.NotEmpty(all);

        var visible = await svc.GetByStatusAsync(VisibilityStatus.VisibleToCustomer);
        Assert.All(visible, r => Assert.Equal(VisibilityStatus.VisibleToCustomer, r.Status));
    }
}
