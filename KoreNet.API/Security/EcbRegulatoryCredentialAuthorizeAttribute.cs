using System.Security.Cryptography;
using System.Text;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.Filters;

namespace KoreNet.API.Security;

[AttributeUsage(AttributeTargets.Method)]
public sealed class EcbRegulatoryCredentialAuthorizeAttribute : Attribute, IAsyncAuthorizationFilter
{
    public Task OnAuthorizationAsync(AuthorizationFilterContext context)
    {
        if (context.HttpContext.User.IsInRole("superadmin"))
        {
            return Task.CompletedTask;
        }

        var configuration = context.HttpContext.RequestServices.GetRequiredService<IConfiguration>();
        var expected = configuration["EcbRegulatory:CredentialsUploadToken"]
            ?? Environment.GetEnvironmentVariable("ECB_REGULATORY_CREDENTIALS_UPLOAD_TOKEN");
        if (string.IsNullOrWhiteSpace(expected))
        {
            context.Result = new ObjectResult(new
            {
                success = false,
                error = "ECB regulatory credential upload is not configured.",
            })
            {
                StatusCode = StatusCodes.Status503ServiceUnavailable,
            };
            return Task.CompletedTask;
        }

        var presented = context.HttpContext.Request.Headers["X-Ecb-Regulatory-Credential-Token"].FirstOrDefault();
        if (Matches(expected, presented))
        {
            return Task.CompletedTask;
        }

        context.Result = new UnauthorizedObjectResult(new
        {
            success = false,
            error = "Unauthorized. Provide X-Ecb-Regulatory-Credential-Token or a superadmin JWT.",
        });
        return Task.CompletedTask;
    }

    private static bool Matches(string expected, string? presented)
    {
        if (string.IsNullOrWhiteSpace(presented)) return false;
        var expectedBytes = Encoding.UTF8.GetBytes(expected);
        var presentedBytes = Encoding.UTF8.GetBytes(presented.Trim());
        return expectedBytes.Length == presentedBytes.Length
            && CryptographicOperations.FixedTimeEquals(expectedBytes, presentedBytes);
    }
}
