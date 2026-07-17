using System.Net.Http.Headers;

namespace OmegaPortal.Module.Handlers
{
    public class AuthorizationHeaderHandler : DelegatingHandler
    {
        private readonly IHttpContextAccessor _httpContextAccessor;
        private readonly ILogger<AuthorizationHeaderHandler> _logger;

        public AuthorizationHeaderHandler(
            IHttpContextAccessor httpContextAccessor,
            ILogger<AuthorizationHeaderHandler> logger)
        {
            _httpContextAccessor = httpContextAccessor;
            _logger = logger;
        }

        protected override async Task<HttpResponseMessage> SendAsync(
            HttpRequestMessage request,
            CancellationToken cancellationToken)
        {
            var httpContext = _httpContextAccessor.HttpContext;

            if (httpContext != null)
            {
                var authHeader = httpContext.Request.Headers["Authorization"].FirstOrDefault();

                if (!string.IsNullOrEmpty(authHeader) && authHeader.StartsWith("Bearer "))
                {
                    request.Headers.Authorization = AuthenticationHeaderValue.Parse(authHeader);
                    _logger.LogDebug("Forwarded Authorization header to downstream Omega Escrow request");
                }
                else if (httpContext.Request.Cookies.TryGetValue("korenet_auth", out var sessionToken))
                {
                    request.Headers.Authorization = new AuthenticationHeaderValue("Bearer", sessionToken);
                    _logger.LogDebug("Forwarded korenet_auth cookie as Bearer token to downstream Omega Escrow request");
                }
            }

            return await base.SendAsync(request, cancellationToken);
        }
    }
}
