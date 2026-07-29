using System.Security.Cryptography;
using System.Text;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.Filters;

namespace KoreNet.API.Security;

[AttributeUsage(AttributeTargets.Class | AttributeTargets.Method)]
public sealed class AbnAmroPortalCredentialAuthorizeAttribute : Attribute, IAsyncAuthorizationFilter
{
    public Task OnAuthorizationAsync(AuthorizationFilterContext context)
    {
        if (context.HttpContext.User.IsInRole("superadmin"))
        {
            return Task.CompletedTask;
        }

        var configuration = context.HttpContext.RequestServices
            .GetRequiredService<IConfiguration>();

        var expected = configuration["AbnAmroPortal:CredentialsUploadToken"]
            ?? Environment.GetEnvironmentVariable("ABN_AMRO_PORTAL_CREDENTIALS_UPLOAD_TOKEN");

        if (string.IsNullOrWhiteSpace(expected))
        {
            context.Result = new ObjectResult(new
            {
                success = false,
                error = "ABN AMRO portal credential upload is not configured (missing ABN_AMRO_PORTAL_CREDENTIALS_UPLOAD_TOKEN).",
            })
            {
                StatusCode = StatusCodes.Status503ServiceUnavailable,
            };
            return Task.CompletedTask;
        }

        if (TokenMatches(expected, ExtractUploadToken(context.HttpContext)))
        {
            return Task.CompletedTask;
        }

        var eliteToken = configuration["Authentication:Banking:InternalToken"]
            ?? Environment.GetEnvironmentVariable("ELITE_INTERNAL_TOKEN");
        var source = context.HttpContext.Request.Headers["X-Source"].FirstOrDefault();
        var authHeader = context.HttpContext.Request.Headers.Authorization.FirstOrDefault();

        // string.Equals, not source.Equals: X-Source is absent on most calls and would throw.
        if (!string.IsNullOrWhiteSpace(eliteToken)
            && string.Equals(source, "elite-bank", StringComparison.OrdinalIgnoreCase)
            && authHeader?.StartsWith("Bearer ", StringComparison.OrdinalIgnoreCase) == true
            && TokenMatches(eliteToken, authHeader["Bearer ".Length..].Trim()))
        {
            return Task.CompletedTask;
        }

        context.Result = new UnauthorizedObjectResult(new
        {
            success = false,
            error = "Unauthorized. Provide X-AbnAmro-Portal-Credential-Token, Bearer upload token, superadmin JWT, or elite-bank internal token.",
        });
        return Task.CompletedTask;
    }

    private static string? ExtractUploadToken(HttpContext httpContext)
    {
        var header = httpContext.Request.Headers["X-AbnAmro-Portal-Credential-Token"].FirstOrDefault();
        if (!string.IsNullOrWhiteSpace(header))
        {
            return header.Trim();
        }

        var auth = httpContext.Request.Headers.Authorization.FirstOrDefault();
        return auth?.StartsWith("Bearer ", StringComparison.OrdinalIgnoreCase) == true
            ? auth["Bearer ".Length..].Trim()
            : null;
    }

    private static bool TokenMatches(string expected, string? presented)
    {
        if (string.IsNullOrWhiteSpace(presented))
        {
            return false;
        }

        var expectedBytes = Encoding.UTF8.GetBytes(expected);
        var presentedBytes = Encoding.UTF8.GetBytes(presented);
        return expectedBytes.Length == presentedBytes.Length
            && CryptographicOperations.FixedTimeEquals(expectedBytes, presentedBytes);
    }
}
