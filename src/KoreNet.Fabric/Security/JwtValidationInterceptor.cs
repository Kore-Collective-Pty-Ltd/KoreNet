using System.Linq;
using System.Threading.Tasks;
using Grpc.Core;
using Grpc.Core.Interceptors;
using Microsoft.Extensions.Logging;
using KoreNet.Common.Security.Jwt;

namespace KoreNet.Fabric.Security
{
    public sealed class JwtValidationInterceptor : Interceptor
    {
        private readonly ITokenValidator _validator;
        private readonly ILogger<JwtValidationInterceptor> _logger;

        public JwtValidationInterceptor(ITokenValidator validator, ILogger<JwtValidationInterceptor> logger)
        {
            _validator = validator;
            _logger = logger;
        }

        public override async Task<TResponse> UnaryServerHandler<TRequest, TResponse>(
            TRequest request,
            ServerCallContext context,
            UnaryServerMethod<TRequest, TResponse> continuation)
        {
            var auth = context.RequestHeaders?.FirstOrDefault(h => h.Key == "authorization");
            if (auth == null || string.IsNullOrWhiteSpace(auth.Value) || !auth.Value.StartsWith("Bearer "))
                throw new RpcException(new Status(StatusCode.Unauthenticated, "Missing bearer token"));

            var token = auth.Value.Substring("Bearer ".Length);
            var res = await _validator.ValidateAsync(token, context.CancellationToken);
            if (!res.IsValid)
                throw new RpcException(new Status(StatusCode.Unauthenticated, "Invalid token"));

            return await continuation(request, context);
        }
    }
}
