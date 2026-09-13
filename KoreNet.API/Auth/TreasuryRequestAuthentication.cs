using System.Security.Claims;
using Microsoft.AspNetCore.Authentication;
using Microsoft.AspNetCore.Http;

namespace KoreNet.API.Auth;

public static class TreasuryRequestAuthentication
{
    public static async Task<bool> RequireBearerAsync(HttpContext context)
    {
        context.Items.Remove("InternalTreasuryAutoApproval");
        context.Items.Remove("LICKBypassed");
        context.Items.Remove("LICKAuthenticated");

        var result = await context.AuthenticateAsync("Bearer");
        if (!result.Succeeded || result.Principal?.Identity?.IsAuthenticated != true)
        {
            context.User = new ClaimsPrincipal(new ClaimsIdentity());
            await context.ChallengeAsync("Bearer");
            return false;
        }

        context.User = result.Principal;
        return true;
    }
}