using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.Compliance
{
    public interface ITravelRuleEnvelopeService
    {
        Task<byte[]> CreateEncryptedEnvelopeAsync(byte[] payload, CancellationToken ct = default);
        Task<byte[]> DecryptEnvelopeAsync(byte[] envelope, CancellationToken ct = default);
    }

    public class TravelRuleEnvelopeServiceStub : ITravelRuleEnvelopeService
    {
        public Task<byte[]> CreateEncryptedEnvelopeAsync(byte[] payload, CancellationToken ct = default)
        {
            var copy = new byte[payload.Length];
            System.Array.Copy(payload, copy, payload.Length);
            return Task.FromResult(copy);
        }

        public Task<byte[]> DecryptEnvelopeAsync(byte[] envelope, CancellationToken ct = default)
        {
            var copy = new byte[envelope.Length];
            System.Array.Copy(envelope, copy, envelope.Length);
            return Task.FromResult(copy);
        }
    }
}
