using Microsoft.AspNetCore.Mvc.ApplicationModels;

namespace KoreNet.API.Infrastructure;

/// <summary>
/// Removes bare GET /health actions from controllers without a route prefix so they do not
/// collide with app.MapHealthChecks("/health").
/// </summary>
public sealed class SuppressRootHealthActionConvention : IActionModelConvention
{
    public void Apply(ActionModel action)
    {
        if (action.Controller.Selectors.All(s => s.AttributeRouteModel?.Template is null))
        {
            var isBareHealthGet = action.Attributes.OfType<Microsoft.AspNetCore.Mvc.HttpGetAttribute>()
                .Any(a => string.IsNullOrEmpty(a.Template) || a.Template is "health" or "health/live" or "health/ready");
            if (isBareHealthGet)
            {
                action.Selectors.Clear();
            }
        }
    }
}
