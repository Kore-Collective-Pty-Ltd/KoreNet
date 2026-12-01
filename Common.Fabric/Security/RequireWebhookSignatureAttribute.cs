using System;
using System.IO;
using System.Text;
using System.Threading.Tasks;
using Microsoft.AspNetCore.Http;
using Microsoft.AspNetCore.Mvc;
using Microsoft.AspNetCore.Mvc.Filters;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Security
{
    /// <summary>
    /// Fail-closed enforcement of the fleet webhook signature contract
    /// (X-Webhook-Signature: sha256=&lt;hex(hmac-sha256(secret, raw-body))&gt;).
    ///
    /// Apply to controller actions that receive Logic App / automation calls.
    /// The secret is read from configuration key GENESIS_WEBHOOK_SECRET (env var
    /// or app setting). Behaviour:
    ///   secret unset      -> 401 SIGNATURE_NOT_CONFIGURED (never silently open)
    ///   header missing    -> 401 MISSING_SIGNATURE
    ///   signature invalid -> 401 INVALID_SIGNATURE
    ///   signature valid   -> action executes
    ///
    /// Implemented as a resource filter so the signature check runs BEFORE
    /// model binding — action filters execute after binding has consumed the
    /// request body, which would leave the HMAC computed over an empty stream.
    ///
    /// GET endpoints share the contract by signing the empty body; callers can
    /// also leave the header off and the request will still be rejected, so only
    /// apply this to machine-facing endpoints that are actually signed.
    /// </summary>
    [AttributeUsage(AttributeTargets.Method | AttributeTargets.Class)]
    public sealed class RequireWebhookSignatureAttribute : Attribute, IAsyncResourceFilter
    {
        private const string SecretKey = "GENESIS_WEBHOOK_SECRET";

        public async Task OnResourceExecutionAsync(
            ResourceExecutingContext context, ResourceExecutionDelegate next)
        {
            var request = context.HttpContext.Request;
            var logger = context.HttpContext.RequestServices
                .GetService<ILoggerFactory>()?.CreateLogger("WebhookSignature");
            var config = context.HttpContext.RequestServices.GetService<IConfiguration>();
            var secret = config?[SecretKey];

            if (string.IsNullOrEmpty(secret))
            {
                logger?.LogWarning(
                    "Webhook signature enforced but {Key} is not configured; refusing {Path}",
                    SecretKey, request.Path);
                context.Result = Reject("SIGNATURE_NOT_CONFIGURED");
                return;
            }

            var signature = request.Headers[WebhookSignature.HeaderName].ToString();
            if (string.IsNullOrEmpty(signature))
            {
                context.Result = Reject("MISSING_SIGNATURE");
                return;
            }

            request.EnableBuffering();
            string body;
            using (var reader = new StreamReader(
                request.Body, Encoding.UTF8, detectEncodingFromByteOrderMarks: false,
                leaveOpen: true))
            {
                body = await reader.ReadToEndAsync();
            }
            request.Body.Position = 0;

            if (!WebhookSignature.Verify(body, signature, secret))
            {
                logger?.LogWarning(
                    "Invalid webhook signature on {Path} from {Remote}",
                    request.Path, context.HttpContext.Connection.RemoteIpAddress);
                context.Result = Reject("INVALID_SIGNATURE");
                return;
            }

            await next();
        }

        private static IActionResult Reject(string code) =>
            new ObjectResult(new { error = "Webhook signature validation failed", code })
            {
                StatusCode = 401,
            };
    }
}
