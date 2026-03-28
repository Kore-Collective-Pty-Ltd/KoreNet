using System.Diagnostics;

namespace KoreNet.API.Middleware
{
    public class RequestTimingMiddleware
    {
        private readonly RequestDelegate _next;
        private readonly ILogger<RequestTimingMiddleware> _logger;

        public RequestTimingMiddleware(RequestDelegate next, ILogger<RequestTimingMiddleware> logger)
        {
            _next = next;
            _logger = logger;
        }

        public async Task InvokeAsync(HttpContext context)
        {
            var sw = Stopwatch.StartNew();

            context.Response.OnStarting(() =>
            {
                context.Response.Headers["X-Response-Time-Ms"] = sw.ElapsedMilliseconds.ToString();
                context.Response.Headers["X-Api-Version"] = "77777.7.7";
                return Task.CompletedTask;
            });

            try
            {
                await _next(context);
            }
            finally
            {
                sw.Stop();

                if (sw.ElapsedMilliseconds > 5000)
                {
                    _logger.LogWarning(
                        "Slow request: {Method} {Path} took {ElapsedMs}ms",
                        context.Request.Method, context.Request.Path, sw.ElapsedMilliseconds);
                }
            }
        }
    }
}
