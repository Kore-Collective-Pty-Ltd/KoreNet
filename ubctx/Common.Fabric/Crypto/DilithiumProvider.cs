using System;
using System.Threading;
using System.Threading.Tasks;
using Org.BouncyCastle.Crypto;
using Org.BouncyCastle.Crypto.Generators;
using Org.BouncyCastle.Crypto.Parameters;
using Org.BouncyCastle.Crypto.Signers;
using Org.BouncyCastle.Security;

namespace Common.Fabric.Crypto
{
    /// <summary>
    /// Real FIPS 204 ML-DSA-65 signatures (BouncyCastle) — replaces
    /// DilithiumProviderStub. The class keeps the Dilithium name because the
    /// standardized ML-DSA is CRYSTALS-Dilithium; MLDsa is the FIPS name for
    /// the same primitive.
    /// </summary>
    public class DilithiumProvider : IPQKeyProvider
    {
        public string Algorithm => "ML-DSA-65";

        private readonly MLDsaPrivateKeyParameters _priv;
        private readonly MLDsaPublicKeyParameters _pub;

        public DilithiumProvider()
        {
            var gen = new MLDsaKeyPairGenerator();
            gen.Init(new MLDsaKeyGenerationParameters(
                new SecureRandom(), MLDsaParameters.ml_dsa_65));
            var pair = gen.GenerateKeyPair();
            _priv = (MLDsaPrivateKeyParameters)pair.Private;
            _pub = (MLDsaPublicKeyParameters)pair.Public;
        }

        public byte[] PublicKey => _pub.GetEncoded();

        public Task<byte[]> GenerateKeyAsync(CancellationToken ct = default)
            => Task.FromResult(PublicKey);

        public Task<byte[]> SignAsync(byte[] message, byte[] privateKeyIgnored,
            CancellationToken ct = default)
        {
            var signer = new MLDsaSigner(MLDsaParameters.ml_dsa_65, true);
            signer.Init(true, _priv);
            signer.BlockUpdate(message, 0, message.Length);
            return Task.FromResult(signer.GenerateSignature());
        }

        public Task<bool> VerifyAsync(byte[] message, byte[] signature,
            byte[] publicKeyIgnored, CancellationToken ct = default)
        {
            var verifier = new MLDsaSigner(MLDsaParameters.ml_dsa_65, true);
            verifier.Init(false, _pub);
            verifier.BlockUpdate(message, 0, message.Length);
            return Task.FromResult(verifier.VerifySignature(signature));
        }

        public Task<byte[]> EncryptAsync(byte[] plaintext, byte[] publicKey,
            CancellationToken ct = default)
            => throw new NotSupportedException(
                "ML-DSA is a signature scheme; use MlKemProvider for encryption");

        public Task<byte[]> DecryptAsync(byte[] ciphertext, byte[] privateKey,
            CancellationToken ct = default)
            => throw new NotSupportedException(
                "ML-DSA is a signature scheme; use MlKemProvider for decryption");
    }
}
