using System.Collections.Concurrent;
using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.Crypto
{
    public class KeyManagerStub : IKeyManager
    {
        private readonly ConcurrentDictionary<string, (byte[] pub, byte[] priv)> _keys = new();
        private readonly IPQKeyProvider _provider;

        public KeyManagerStub(IPQKeyProvider provider)
        {
            _provider = provider;
        }

        public async Task<(byte[] publicKey, byte[] privateKey)> GenerateAsync(string purpose, CancellationToken ct = default)
        {
            var priv = await _provider.GenerateKeyAsync(ct);
            var pub = await _provider.GenerateKeyAsync(ct);
            _keys[purpose] = (pub, priv);
            return (pub, priv);
        }

        public Task<byte[]> GetPublicKeyAsync(string purpose, CancellationToken ct = default)
        {
            return Task.FromResult(_keys.TryGetValue(purpose, out var v) ? v.pub : System.Array.Empty<byte>());
        }

        public Task<byte[]> GetPrivateKeyAsync(string purpose, CancellationToken ct = default)
        {
            return Task.FromResult(_keys.TryGetValue(purpose, out var v) ? v.priv : System.Array.Empty<byte>());
        }
    }
}
