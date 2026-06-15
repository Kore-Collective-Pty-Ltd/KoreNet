using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.ApplicationModels;

namespace KoreNet.API.Infrastructure;

/// <summary>
/// Bare <c>[HttpGet("health")]</c> on route-less controllers conflicts with
/// <c>MapHealthChecks("/health")</c> and throws AmbiguousMatchException.
/// </summary>
internal sealed class SuppressRootHealthActionConvention : IApplicationModelConvention
{
    public void Apply(ApplicationModel application)
    {
        foreach (var controller in application.Controllers)
        {
            var controllerRouteTemplate = controller.Selectors
                .Select(selector => selector.AttributeRouteModel?.Template)
                .FirstOrDefault(template => !string.IsNullOrWhiteSpace(template));

            if (!string.IsNullOrWhiteSpace(controllerRouteTemplate))
                continue;

            for (var i = controller.Actions.Count - 1; i >= 0; i--)
            {
                var action = controller.Actions[i];
                if (!action.Attributes.OfType<HttpGetAttribute>().Any())
                    continue;

                var isBareHealth = action.Selectors.Any(selector =>
                    string.Equals(selector.AttributeRouteModel?.Template, "health", StringComparison.OrdinalIgnoreCase));

                if (isBareHealth)
                    controller.Actions.RemoveAt(i);
            }
        }
    }
}
