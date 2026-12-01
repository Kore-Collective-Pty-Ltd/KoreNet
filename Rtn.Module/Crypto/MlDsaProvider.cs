using System;
using System.Threading;
using System.Threading.Tasks;
using Common.Fabric.Crypto;
using Org.BouncyCastle.Crypto;
using Org.BouncyCastle.Crypto.Generators;
using Org.BouncyCastle.Crypto.Parameters;
using Org.BouncyCastle.Crypto.Signers;
using Org.BouncyCastle.Security;

namespace Rtn.Module.Crypto
{
    /// <summary>
    /// Real FIPS 204 ML-DSA-65 signatures (BouncyCastle) — the standardized
    /// form of CRYSTALS-Dilithium. This replaces DilithiumProviderStub,
    /// which was only a SHA-512 digest placeholder.
    ///
    /// The private key is generated in-process; in deployment it should be
    /// wrapped by a Key Vault KEK before persisting. The IPQKeyProvider
    /// surface already treats key material as opaque bytes.
    /// </summary>
    public sealed class MlDsaProvider : IPQKeyProvider
    {
        public string Algorithm => "ML-DSA-65";  // FIPS 204 parameter set 2

        private readonly MLDsaPrivateKeyParameters _priv;
        private readonly MLDsaPublicKeyParameters _pub;

        public MlDsaProvider()
        {
            var gen = new MLDsaKeyPairGenerator();
            gen.Init(new MLDsaKeyGenerationParameters(
                new SecureRandom(), MLDsaParameters.ml_dsa_65));
            var pair = gen.GenerateKeyPair();
            _priv = (MLDsaPrivateKeyParameters)pair.Private;
            _pub = (MLDsaPublicKeyParameters)pair.Public;
        }

        /// <summary>Public key bytes — what verifiers need (safe to publish).</summary>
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

        /// <summary>Verify against an external public key (raw FIPS encoding,
        /// same bytes liboqs produces) — enables cross-stack verification
        /// with rtn.oqs_dsa on the Python side.</summary>
        public static bool VerifyExternal(byte[] message, byte[] signature,
            byte[] publicKey)
        {
            var pub = MLDsaPublicKeyParameters.FromEncoding(
                MLDsaParameters.ml_dsa_65, publicKey);
            var verifier = new MLDsaSigner(MLDsaParameters.ml_dsa_65, true);
            verifier.Init(false, pub);
            verifier.BlockUpdate(message, 0, message.Length);
            return verifier.VerifySignature(signature);
        }

        // Key-encapsulation is a different primitive (ML-KEM); a signature
        // provider does not encrypt. Surface that explicitly instead of
        // silently passing data through like the stub did.
        public Task<byte[]> EncryptAsync(byte[] plaintext, byte[] publicKey,
            CancellationToken ct = default)
            => throw new NotSupportedException(
                "ML-DSA is a signature scheme; use an ML-KEM provider for encryption");

        public Task<byte[]> DecryptAsync(byte[] ciphertext, byte[] privateKey,
            CancellationToken ct = default)
            => throw new NotSupportedException(
                "ML-DSA is a signature scheme; use an ML-KEM provider for decryption");
    }
}
