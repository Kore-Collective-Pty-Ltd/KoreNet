using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.ApplicationModels;

namespace KoreNet.API.Infrastructure;

/// <summary>
/// Bare <c>[HttpGet("health")]</c> / <c>[HttpGet("readiness")]</c> on route-less
/// controllers conflict with each other (multiple controllers claim the same
/// template) and throw AmbiguousMatchException. Route-less controllers keep
/// only their attribute-routed actions.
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

                var isBareRootProbe = action.Selectors.Any(selector =>
                {
                    var template = selector.AttributeRouteModel?.Template;
                    return string.Equals(template, "health", StringComparison.OrdinalIgnoreCase)
                        || string.Equals(template, "readiness", StringComparison.OrdinalIgnoreCase);
                });

                if (isBareRootProbe)
                    controller.Actions.RemoveAt(i);
            }
        }
    }
}
