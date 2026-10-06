using System;
using System.Security.Cryptography;
using System.Threading;
using System.Threading.Tasks;

namespace Common.Fabric.Crypto
{
    /// <summary>
    /// Real hash-based (Lamport-family) post-quantum signatures —
    /// byte-compatible with rtn.pqcrypto.PQSigner on the Python side, so an
    /// envelope sealed by the .NET agent can be verified by the Python desk
    /// and vice versa.
    ///
    /// Format (per 32-byte digest d):
    ///   salt   = SHA256("rtn-pq-msg" || d)
    ///   priv_i = SHA256(seed || salt || i16be), i in 0..511
    ///   pub_i  = SHA256(priv_i); pubkey = 512*32B
    ///   sig    = priv_(2i+bit_i) for each bit i of d -> 256*32B
    ///   verify = SHA256(revealed) == pub element
    ///
    /// Stateless: the per-digest salt makes each derived key one-time.
    /// Security reduces to SHA-256 preimage resistance (~128-bit PQ margin).
    /// </summary>
    public sealed class LamportPqProvider : IPQKeyProvider
    {
        public string Algorithm => "HBS-LAMPORT-SHA256-PQ";

        private const int Bits = 256;
        private const int Elems = Bits * 2;

        private readonly byte[] _seed;

        public LamportPqProvider(byte[]? seed = null)
        {
            _seed = seed ?? RandomNumberGenerator.GetBytes(32);
        }

        private static byte[] Sha(byte[] a, byte[]? b = null, byte[]? c = null)
        {
            using var sha = SHA256.Create();
            sha.TransformBlock(a, 0, a.Length, null, 0);
            if (b is not null) sha.TransformBlock(b, 0, b.Length, null, 0);
            if (c is not null) sha.TransformBlock(c, 0, c.Length, null, 0);
            sha.TransformFinalBlock(Array.Empty<byte>(), 0, 0);
            return sha.Hash!;
        }

        private byte[] Priv(byte[] salt, int i)
            => Sha(_seed, salt, new[] { (byte)(i >> 8), (byte)i });

        private byte[] Pub(byte[] salt)
        {
            var pub = new byte[Elems * 32];
            for (var i = 0; i < Elems; i++)
                Buffer.BlockCopy(Sha(Priv(salt, i)), 0, pub, i * 32, 32);
            return pub;
        }

        public Task<byte[]> GenerateKeyAsync(CancellationToken ct = default)
            => Task.FromResult(Sha(_seed));   // seed commitment, not key material

        /// <summary>Signs a 32-byte digest -> [sig(8KiB) || pubkey(16KiB)].</summary>
        public Task<byte[]> SignAsync(byte[] message, byte[] privateKeyIgnored,
            CancellationToken ct = default)
        {
            if (message.Length != 32)
                throw new ArgumentException("Lamport signs a 32-byte digest");
            var salt = Sha("rtn-pq-msg"u8.ToArray(), message);
            var sig = new byte[Bits * 32];
            for (var i = 0; i < Bits; i++)
            {
                var bit = (message[i >> 3] >> (7 - (i & 7))) & 1;
                Buffer.BlockCopy(Priv(salt, 2 * i + bit), 0, sig, i * 32, 32);
            }
            var pub = Pub(salt);
            var combined = new byte[sig.Length + pub.Length];
            Buffer.BlockCopy(sig, 0, combined, 0, sig.Length);
            Buffer.BlockCopy(pub, 0, combined, sig.Length, pub.Length);
            return Task.FromResult(combined);
        }

        /// <summary>publicKey arg carries the embedded pubkey when empty.</summary>
        public Task<bool> VerifyAsync(byte[] message, byte[] signature,
            byte[] publicKey, CancellationToken ct = default)
        {
            if (message.Length != 32) return Task.FromResult(false);
            byte[] sig, pub;
            if (signature.Length == Bits * 32 + Elems * 32)
            {
                sig = signature[..(Bits * 32)];
                pub = signature[(Bits * 32)..];
            }
            else
            {
                sig = signature;
                pub = publicKey;
            }
            if (sig.Length != Bits * 32 || pub.Length != Elems * 32)
                return Task.FromResult(false);
            for (var i = 0; i < Bits; i++)
            {
                var bit = (message[i >> 3] >> (7 - (i & 7))) & 1;
                var revealed = sig.AsSpan(i * 32, 32);
                var expected = pub.AsSpan((2 * i + bit) * 32, 32);
                if (!CryptographicOperations.FixedTimeEquals(
                        Sha(revealed.ToArray()), expected))
                    return Task.FromResult(false);
            }
            return Task.FromResult(true);
        }

        public Task<byte[]> EncryptAsync(byte[] plaintext, byte[] publicKey,
            CancellationToken ct = default)
            => throw new NotSupportedException(
                "Lamport is a signature scheme; use MlKemProvider for encryption");

        public Task<byte[]> DecryptAsync(byte[] ciphertext, byte[] privateKey,
            CancellationToken ct = default)
            => throw new NotSupportedException(
                "Lamport is a signature scheme; use MlKemProvider for decryption");
    }
}
