using Common.Fabric.Compliance;
using Common.Fabric.Crypto;
using Common.Fabric.Payments;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;

namespace Common.Fabric
{
    public static class DependencyInjectionExtensionsULL
    {
        public static IServiceCollection AddULLPrereqs(this IServiceCollection services, IConfiguration configuration)
        {
            services.AddSingleton<IPQKeyProvider, KyberProviderStub>();
            services.AddSingleton<IKeyRotationPolicy, DefaultKeyRotationPolicy>();
            services.AddSingleton<IKeyManager, KeyManagerStub>();

            services.AddSingleton<IWatchlistService, WatchlistServiceStub>();
            services.AddSingleton<IRwaCalculator, RwaCalculatorStub>();
            services.AddSingleton<ITravelRuleEnvelopeService, TravelRuleEnvelopeServiceStub>();

            services.AddSingleton<ISwiftMapper, SwiftMapperStub>();
            services.AddSingleton<IIso20022Mapper, Iso20022MapperStub>();

            return services;
        }
    }

    internal class DefaultRotationPolicy : Crypto.IKeyRotationPolicy
    {
        public System.TimeSpan RootKeyRotation => System.TimeSpan.FromDays(90);
        public System.TimeSpan TransactionKeyRotation => System.TimeSpan.FromHours(24);
        public System.TimeSpan BackupKeyRotation => System.TimeSpan.FromDays(180);
        public System.DateTimeOffset NextRotation(System.DateTimeOffset lastRotated, string keyType)
        {
            return keyType switch
            {
                "root" => lastRotated.Add(RootKeyRotation),
                "tx" => lastRotated.Add(TransactionKeyRotation),
                "backup" => lastRotated.Add(BackupKeyRotation),
                _ => lastRotated.AddDays(30)
            };
        }
    }

    internal class KeyManagerStub : Crypto.IKeyManager
    {
        private readonly System.Collections.Concurrent.ConcurrentDictionary<string, (byte[] pub, byte[] priv)> _keys = new();
        private readonly Crypto.IPQKeyProvider _provider;

        public KeyManagerStub(Crypto.IPQKeyProvider provider)
        {
            _provider = provider;
        }

        public async System.Threading.Tasks.Task<(byte[] publicKey, byte[] privateKey)> GenerateAsync(string purpose, System.Threading.CancellationToken ct = default)
        {
            var priv = await _provider.GenerateKeyAsync(ct);
            var pub = await _provider.GenerateKeyAsync(ct);
            _keys[purpose] = (pub, priv);
            return (pub, priv);
        }

        public System.Threading.Tasks.Task<byte[]> GetPublicKeyAsync(string purpose, System.Threading.CancellationToken ct = default)
        {
            return System.Threading.Tasks.Task.FromResult(_keys.TryGetValue(purpose, out var v) ? v.pub : System.Array.Empty<byte>());
        }

        public System.Threading.Tasks.Task<byte[]> GetPrivateKeyAsync(string purpose, System.Threading.CancellationToken ct = default)
        {
            return System.Threading.Tasks.Task.FromResult(_keys.TryGetValue(purpose, out var v) ? v.priv : System.Array.Empty<byte>());
        }
    }
}
