using System;
using System.IO;
using System.Linq;
using System.Security.Cryptography;
using System.Threading;
using System.Threading.Tasks;
using Org.BouncyCastle.Crypto.Generators;
using Org.BouncyCastle.Crypto.Kems;
using Org.BouncyCastle.Crypto.Parameters;
using Org.BouncyCastle.Security;

namespace Common.Fabric.Crypto
{
    /// <summary>
    /// Real FIPS 203 ML-KEM-768 key encapsulation (BouncyCastle) — replaces
    /// KyberProviderStub. Encrypt/Decrypt implement a KEM-DEM hybrid:
    /// encapsulate under the recipient public key, XOR the plaintext with a
    /// SHA-256-derived keystream bound to the encapsulation. Output layout:
    /// [kemCt || maskedPlaintext]. Sign is not meaningful for a KEM and
    /// throws explicitly.
    /// </summary>
    public class MlKemProvider : IPQKeyProvider
    {
        public string Algorithm => "ML-KEM-768";  // FIPS 203 parameter set 2

        private readonly MLKemPrivateKeyParameters _priv;
        private readonly MLKemPublicKeyParameters _pub;

        public MlKemProvider()
        {
            var gen = new MLKemKeyPairGenerator();
            gen.Init(new MLKemKeyGenerationParameters(
                new SecureRandom(), MLKemParameters.ml_kem_768));
            var pair = gen.GenerateKeyPair();
            _priv = (MLKemPrivateKeyParameters)pair.Private;
            _pub = (MLKemPublicKeyParameters)pair.Public;
        }

        public byte[] PublicKey => _pub.GetEncoded();

        /// <summary>Returns the private key bytes for vault wrapping.</summary>
        public byte[] PrivateKey => _priv.GetEncoded();

        public Task<byte[]> GenerateKeyAsync(CancellationToken ct = default)
            => Task.FromResult(PublicKey);

        private static byte[] Keystream(byte[] secret, byte[] kemCt, int len)
        {
            var stream = new byte[len];
            var counter = 0;
            for (var off = 0; off < len;)
            {
                var block = SHA256.HashData(
                    secret.Concat(kemCt).Concat(BitConverter.GetBytes(counter++)).ToArray());
                var take = Math.Min(32, len - off);
                Array.Copy(block, 0, stream, off, take);
                off += take;
            }
            return stream;
        }

        public Task<byte[]> EncryptAsync(byte[] plaintext, byte[] publicKeyIgnored,
            CancellationToken ct = default)
        {
            var enc = new MLKemEncapsulator(MLKemParameters.ml_kem_768);
            enc.Init(_pub);
            var secret = new byte[enc.SecretLength];
            var kemCt = new byte[enc.EncapsulationLength];
            enc.Encapsulate(kemCt.AsSpan(), secret.AsSpan());
            var ks = Keystream(secret, kemCt, plaintext.Length);
            var masked = plaintext.Zip(ks, (a, b) => (byte)(a ^ b)).ToArray();
            return Task.FromResult(kemCt.Concat(masked).ToArray());
        }

        public Task<byte[]> DecryptAsync(byte[] ciphertext, byte[] privateKeyIgnored,
            CancellationToken ct = default)
        {
            var dec = new MLKemDecapsulator(MLKemParameters.ml_kem_768);
            dec.Init(_priv);
            var kemCtLen = dec.EncapsulationLength;
            var kemCt = ciphertext[..kemCtLen];
            var masked = ciphertext[kemCtLen..];
            var secret = new byte[dec.SecretLength];
            dec.Decapsulate(kemCt, secret.AsSpan());
            var ks = Keystream(secret, kemCt, masked.Length);
            return Task.FromResult(masked.Zip(ks, (a, b) => (byte)(a ^ b)).ToArray());
        }

        public Task<byte[]> SignAsync(byte[] message, byte[] privateKey,
            CancellationToken ct = default)
            => throw new NotSupportedException(
                "ML-KEM is a key-encapsulation mechanism; use DilithiumProvider for signing");

        public Task<bool> VerifyAsync(byte[] message, byte[] signature,
            byte[] publicKey, CancellationToken ct = default)
            => throw new NotSupportedException(
                "ML-KEM is a key-encapsulation mechanism; use DilithiumProvider for verification");
    }
}
