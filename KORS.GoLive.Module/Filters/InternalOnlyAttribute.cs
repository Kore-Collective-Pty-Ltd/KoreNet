using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.Filters;
using System.Net;

namespace KORS.GoLive.Module.Filters;

/// <summary>
/// Restricts access to endpoints that are only meant to be called internally
/// via localhost (the self-calling GoLiveEndpoints pattern).
/// 
/// These endpoints use [AllowAnonymous] to bypass JWT auth for internal
/// HttpClient calls from co-located Go-Live services. Without this filter,
/// they would also be reachable from the public internet through the nginx
/// ingress at kors-golive.korenet.cloud.
///
/// Allows: 127.0.0.1, ::1 (localhost self-calls from the same pod)
/// Blocks: All other remote IPs with 403 Forbidden
/// </summary>
[AttributeUsage(AttributeTargets.Class | AttributeTargets.Method, AllowMultiple = false)]
public class InternalOnlyAttribute : ActionFilterAttribute
{
    public override void OnActionExecuting(ActionExecutingContext context)
    {
        var remoteIp = context.HttpContext.Connection.RemoteIpAddress;

        if (remoteIp is null)
        {
            context.Result = new StatusCodeResult(403);
            return;
        }

        var isLocalhost = IPAddress.IsLoopback(remoteIp)
            || remoteIp.Equals(IPAddress.IPv6Loopback)
            || remoteIp.Equals(IPAddress.Loopback);

        if (!isLocalhost)
        {
            context.Result = new JsonResult(new
            {
                error = "This endpoint is restricted to internal pod-to-pod calls only.",
                status = 403
            })
            {
                StatusCode = 403
            };
            return;
        }

        base.OnActionExecuting(context);
    }
}
