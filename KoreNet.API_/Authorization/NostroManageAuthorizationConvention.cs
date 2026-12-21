using KoreNet.API.Controllers;
using Microsoft.AspNetCore.Authorization;
using Microsoft.AspNetCore.Mvc.ApplicationModels;
using Microsoft.AspNetCore.Mvc.Authorization;

namespace KoreNet.API.Authorization;

public sealed class NostroManageAuthorizationConvention : IActionModelConvention
{
    public void Apply(ActionModel action)
    {
        if (RequiresNostroAccess(action.Controller.ControllerType))
        {
            action.Filters.Add(new AuthorizeFilter(NostroAuthorization.AccessPolicy));
        }

        if (RequiresManageScope(action.Controller.ControllerType, action.ActionMethod.Name))
        {
            action.Filters.Add(new AuthorizeFilter(NostroAuthorization.ManagePolicy));
        }
    }

    public static bool RequiresNostroAccess(Type controllerType)
    {
        return controllerType == typeof(NostroAccountController)
            || controllerType == typeof(NostroRailsController)
            || controllerType == typeof(NostroPaymentAuthorizationController);
    }

    public static bool RequiresManageScope(Type controllerType, string actionName)
    {
        return controllerType == typeof(NostroAccountController)
            && actionName is nameof(NostroAccountController.ValidateNostroAccount)
                or nameof(NostroAccountController.AssignNostroAccount);
    }
}