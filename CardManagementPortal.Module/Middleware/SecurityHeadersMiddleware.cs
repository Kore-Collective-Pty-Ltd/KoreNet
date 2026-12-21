namespace CardManagementPortal.Module.Middleware
{
    public class SecurityHeadersMiddleware
    {
        private readonly RequestDelegate _next;

        public SecurityHeadersMiddleware(RequestDelegate next)
        {
            _next = next;
        }

        public async Task InvokeAsync(HttpContext context)
        {
            context.Response.OnStarting(() =>
            {
                var headers = context.Response.Headers;
                headers["X-Content-Type-Options"] = "nosniff";
                headers["X-Frame-Options"] = "SAMEORIGIN";
                headers["X-XSS-Protection"] = "1; mode=block";
                headers["Referrer-Policy"] = "strict-origin-when-cross-origin";

                var ct = context.Response.ContentType;
                if (ct != null && ct.StartsWith("text/html", StringComparison.OrdinalIgnoreCase))
                {
                    headers["Cache-Control"] = "no-cache, no-store, must-revalidate";
                }

                return Task.CompletedTask;
            });

            await _next(context);
        }
    }
}
