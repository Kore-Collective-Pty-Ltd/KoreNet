using System.Security.Cryptography;
using System.Text;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.Filters;

namespace KoreNet.API.Security;

/// <summary>
/// Allows FNB portal credential upload via upload token, superadmin JWT, or elite-bank internal service token.
/// </summary>
[AttributeUsage(AttributeTargets.Class | AttributeTargets.Method)]
public sealed class FnbPortalCredentialAuthorizeAttribute : Attribute, IAsyncAuthorizationFilter
{
    public Task OnAuthorizationAsync(AuthorizationFilterContext context)
    {
        var configuration = context.HttpContext.RequestServices
            .GetRequiredService<IConfiguration>();

        if (FnbPortalAuthorization.HasPortalUploadAuthority(context.HttpContext.User, configuration))
        {
            return Task.CompletedTask;
        }

        var expected = configuration["FnbPortal:CredentialsUploadToken"]
            ?? Environment.GetEnvironmentVariable("FNB_PORTAL_CREDENTIALS_UPLOAD_TOKEN");

        if (string.IsNullOrWhiteSpace(expected))
        {
            context.Result = new ObjectResult(new
            {
                success = false,
                error = "FNB portal credential upload is not configured (missing FNB_PORTAL_CREDENTIALS_UPLOAD_TOKEN).",
            })
            {
                StatusCode = StatusCodes.Status503ServiceUnavailable,
            };
            return Task.CompletedTask;
        }

        var presented = ExtractUploadToken(context.HttpContext);
        if (TokenMatches(expected, presented))
        {
            return Task.CompletedTask;
        }

        var eliteToken = configuration["Authentication:Banking:InternalToken"]
            ?? Environment.GetEnvironmentVariable("ELITE_INTERNAL_TOKEN");
        var authHeader = context.HttpContext.Request.Headers.Authorization.FirstOrDefault();
        var source = context.HttpContext.Request.Headers["X-Source"].FirstOrDefault();
        if (!string.IsNullOrWhiteSpace(eliteToken)
            && source.Equals("elite-bank", StringComparison.OrdinalIgnoreCase)
            && authHeader?.StartsWith("Bearer ", StringComparison.OrdinalIgnoreCase) == true)
        {
            var bearer = authHeader["Bearer ".Length..].Trim();
            if (TokenMatches(eliteToken, bearer))
            {
                return Task.CompletedTask;
            }
        }

        context.Result = new UnauthorizedObjectResult(new
        {
            success = false,
            error = "Unauthorized. Provide X-Fnb-Portal-Credential-Token, Bearer upload token, superadmin JWT, or elite-bank internal token.",
        });
        return Task.CompletedTask;
    }

    private static string? ExtractUploadToken(HttpContext httpContext)
    {
        var header = httpContext.Request.Headers["X-Fnb-Portal-Credential-Token"].FirstOrDefault();
        if (!string.IsNullOrWhiteSpace(header))
        {
            return header.Trim();
        }

        var auth = httpContext.Request.Headers.Authorization.FirstOrDefault();
        if (auth?.StartsWith("Bearer ", StringComparison.OrdinalIgnoreCase) == true)
        {
            return auth["Bearer ".Length..].Trim();
        }

        return null;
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
