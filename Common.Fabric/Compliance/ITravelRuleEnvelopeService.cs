using System;
using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.Compliance
{
    public interface ITravelRuleEnvelopeService
    {
        Task<byte[]> CreateEncryptedEnvelopeAsync(byte[] payload, CancellationToken ct = default);
        Task<byte[]> DecryptEnvelopeAsync(byte[] envelope, CancellationToken ct = default);
    }

    /// <summary>
    /// STUB CLASS - FOR DEVELOPMENT/TESTING ONLY
    /// This stub will throw in production environments to prevent accidental use.
    /// </summary>
    public class TravelRuleEnvelopeServiceStub : ITravelRuleEnvelopeService
    {
        private static void ThrowIfProduction()
        {
            var env = Environment.GetEnvironmentVariable("ASPNETCORE_ENVIRONMENT") ?? "Production";
            if (env.Equals("Production", StringComparison.OrdinalIgnoreCase))
            {
                throw new InvalidOperationException("PRODUCTION ERROR: TravelRuleEnvelopeServiceStub cannot be used in production. Configure a real ITravelRuleEnvelopeService implementation.");
            }
        }

        public Task<byte[]> CreateEncryptedEnvelopeAsync(byte[] payload, CancellationToken ct = default)
        {
            ThrowIfProduction();
            var copy = new byte[payload.Length];
            Array.Copy(payload, copy, payload.Length);
            return Task.FromResult(copy);
        }

        public Task<byte[]> DecryptEnvelopeAsync(byte[] envelope, CancellationToken ct = default)
        {
            ThrowIfProduction();
            var copy = new byte[envelope.Length];
            Array.Copy(envelope, copy, envelope.Length);
            return Task.FromResult(copy);
        }
    }
}
