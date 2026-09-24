using System.Threading;
using System.Threading.Tasks;
using Grpc.Core;
using Grpc.Core.Interceptors;
using Microsoft.Extensions.Configuration;
using System.Text.Json;

namespace Common.Fabric.Security
{
    public class LickSigningInterceptor : Interceptor
    {
        readonly ILickSigner _signer;

        public LickSigningInterceptor(ILickSigner signer)
        {
            _signer = signer;
        }

        static string CanonicalJson<T>(T obj)
        {
            return JsonSerializer.Serialize(obj, new JsonSerializerOptions { WriteIndented = false, DefaultIgnoreCondition = System.Text.Json.Serialization.JsonIgnoreCondition.WhenWritingNull });
        }

        public override AsyncUnaryCall<TResponse> AsyncUnaryCall<TRequest, TResponse>(
            TRequest request, ClientInterceptorContext<TRequest, TResponse> context, AsyncUnaryCallContinuation<TRequest, TResponse> continuation)
        {
            var headers = context.Options.Headers ?? new Metadata();
            var ts = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            var body = CanonicalJson(request);
            var sig = _signer.Sign(body, ts);
            headers.Add("x-lick-ts", ts.ToString());
            headers.Add("x-lick-sig", sig);
            headers.Add("x-sentinel-trace", "SENTINEL-TRACE-PENDING");
            var newCtx = new ClientInterceptorContext<TRequest, TResponse>(context.Method, context.Host, context.Options.WithHeaders(headers));
            return base.AsyncUnaryCall(request, newCtx, continuation);
        }
    }
}
