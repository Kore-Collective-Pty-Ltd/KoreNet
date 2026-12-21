using Microsoft.AspNetCore.Mvc.ApplicationParts;
using Microsoft.AspNetCore.Mvc.Controllers;

namespace KoreNet.API.Infrastructure;

/// <summary>
/// KoreNet.API auto-registers every referenced Web SDK assembly (MvcApplicationPartsAssemblyInfo).
/// KORS.GoLive and KoreOrchestrator both define GoLiveSupportController on identical routes,
/// which causes AmbiguousMatchException (HTTP 500) on /api/v1/discovery/* and related go-live paths.
/// Keep the production KORS controller; drop the orchestrator stub when co-hosted in KoreNet.API.
/// </summary>
internal sealed class ExcludeOrchestratorGoLiveSupportControllerFeatureProvider
    : IApplicationFeatureProvider<ControllerFeature>
{
    public void PopulateFeature(IEnumerable<ApplicationPart> parts, ControllerFeature feature)
    {
        for (var i = feature.Controllers.Count - 1; i >= 0; i--)
        {
            var controller = feature.Controllers[i];
            if (controller.Assembly.GetName().Name == "KoreOrchestrator.Module"
                && controller.Name == "GoLiveSupportController")
            {
                feature.Controllers.RemoveAt(i);
            }
        }
    }
}
