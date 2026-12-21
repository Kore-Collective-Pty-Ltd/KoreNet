using System;
using System.Collections.Generic;
using System.Globalization;
using System.Linq;
using System.Numerics;
using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Azure.Identity;
using Azure.Security.KeyVault.Secrets;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using Org.BouncyCastle.Asn1.Sec;
using Org.BouncyCastle.Asn1.X9;
using Org.BouncyCastle.Crypto.Digests;
using Org.BouncyCastle.Crypto.Macs;
using Org.BouncyCastle.Crypto.Parameters;
using Org.BouncyCastle.Crypto.Signers;
using Org.BouncyCastle.Math;
using Org.BouncyCastle.Security;
using BCKeyPairGenerator = Org.BouncyCastle.Crypto.Generators.ECKeyPairGenerator;
using BcBigInteger = Org.BouncyCastle.Math.BigInteger;

namespace CryptoHostService.Module.Services.Custody;

/// <summary>
/// Custodial key + address primitives for the crypto host service.
///
/// Every address this module reports is derived from a real keypair whose
/// private material is written to Azure Key Vault under a custody-named
/// secret. When no Key Vault endpoint is configured the store throws —
/// a missing custody backend is a fail-closed condition, never a reason to
/// mint a plausible-looking address with no key behind it.
///
/// Supported schemes:
///   secp256k1  - EVM family (Keccak-256 address), TRON (base58check 0x41),
///                Bitcoin (bech32 P2WPKH + base58check P2PKH), BIP32 HD
///   ed25519    - Solana (base58 public key)
///   secp256r1  - .NET ECDsa named curve, DER/SPKI interop
///   RSA-2048   - PKCS#1 v1.5 SHA-256 signatures
/// </summary>
internal static class ChainCrypto
{
    private static readonly X9ECParameters Secp256k1 = SecNamedCurves.GetByName("secp256k1");
    internal static readonly ECDomainParameters K1Domain =
        new(Secp256k1.Curve, Secp256k1.G, Secp256k1.N, Secp256k1.H);

    private static readonly SecureRandom Random = new();

    public enum ChainScheme { Evm, Bitcoin, Tron, Solana }

    /// <summary>Normalise a caller-supplied chain id onto a signing/address scheme.</summary>
    public static ChainScheme SchemeFor(string chainId) =>
        (chainId ?? string.Empty).Trim().ToUpperInvariant() switch
        {
            "ETH" or "ETHEREUM" or "ERC20" or "EVM" or "BSC" or "BNB" or "POLYGON" or "MATIC"
                or "AVAX" or "AVALANCHE" or "ARBITRUM" or "ARB" or "OPTIMISM" or "OP"
                or "BASE" or "FANTOM" or "FTM" or "GNOSIS" or "LINEA" => ChainScheme.Evm,
            "BTC" or "BITCOIN" => ChainScheme.Bitcoin,
            "TRX" or "TRON" or "TRC20" => ChainScheme.Tron,
            "SOL" or "SOLANA" => ChainScheme.Solana,
            var other => throw new NotSupportedException(
                $"Chain '{other}' has no supported address scheme in CryptoHostService.Module. " +
                "Supported: EVM family (ETH/BSC/POLYGON/AVAX/ARBITRUM/OPTIMISM/BASE/FANTOM/GNOSIS/LINEA), " +
                "BTC, TRX, SOL. Refusing to fabricate an address format we cannot prove."),
        };

    // ---------------------------------------------------------------- keys

    public sealed record Secp256k1KeyPair(byte[] PrivateKey, byte[] PublicCompressed, byte[] PublicUncompressed);

    public static Secp256k1KeyPair GenerateSecp256k1()
    {
        var gen = new BCKeyPairGenerator();
        gen.Init(new ECKeyGenerationParameters(K1Domain, Random));
        var pair = gen.GenerateKeyPair();
        var priv = ((ECPrivateKeyParameters)pair.Private).D.ToByteArrayUnsigned();
        if (priv.Length < 32) priv = PadLeft(priv, 32);
        var q = ((ECPublicKeyParameters)pair.Public).Q.Normalize();
        return new Secp256k1KeyPair(priv, q.GetEncoded(true), q.GetEncoded(false));
    }

    public static byte[] Secp256k1PublicFromPrivate(byte[] privateKey, bool compressed)
    {
        var q = K1Domain.G.Multiply(new BcBigInteger(1, privateKey)).Normalize();
        return q.GetEncoded(compressed);
    }

    // ------------------------------------------------------------ addresses

    public static byte[] Keccak256(byte[] data)
    {
        var d = new KeccakDigest(256);
        d.BlockUpdate(data, 0, data.Length);
        var o = new byte[32];
        d.DoFinal(o, 0);
        return o;
    }

    public static byte[] Hash160(byte[] data)
    {
        var sha = SHA256.HashData(data);
        var r = new RipeMD160Digest();
        r.BlockUpdate(sha, 0, sha.Length);
        var o = new byte[20];
        r.DoFinal(o, 0);
        return o;
    }

    /// <summary>EIP-55 checksummed EVM address from an uncompressed secp256k1 public key.</summary>
    public static string EvmAddress(byte[] publicUncompressed)
    {
        // drop the 0x04 prefix; address = last 20 bytes of Keccak-256(pub)
        var hash = Keccak256(publicUncompressed.AsSpan(1).ToArray());
        var hex = Convert.ToHexString(hash[^20..]).ToLowerInvariant();
        var hashHex = Convert.ToHexString(Keccak256(Encoding.ASCII.GetBytes(hex))).ToLowerInvariant();
        var sb = new StringBuilder("0x", 42);
        for (var i = 0; i < 40; i++)
            sb.Append(hex[i] is >= 'a' and <= 'f' && hashHex[i] >= '8'
                ? char.ToUpperInvariant(hex[i])
                : hex[i]);
        return sb.ToString();
    }

    /// <summary>TRON address: base58check(0x41 || last20(Keccak(pub))).</summary>
    public static string TronAddress(byte[] publicUncompressed)
    {
        var hash = Keccak256(publicUncompressed.AsSpan(1).ToArray());
        var payload = new byte[21];
        payload[0] = 0x41;
        Array.Copy(hash, 12, payload, 1, 20);
        return Base58CheckEncode(payload);
    }

    /// <summary>Bitcoin P2PKH (mainnet 0x00) from a compressed public key.</summary>
    public static string BitcoinP2pkhAddress(byte[] publicCompressed)
    {
        var payload = new byte[21];
        payload[0] = 0x00;
        Array.Copy(Hash160(publicCompressed), 0, payload, 1, 20);
        return Base58CheckEncode(payload);
    }

    /// <summary>Bitcoin native SegWit v0 (bech32, BIP-0173) from a compressed public key.</summary>
    public static string BitcoinBech32Address(byte[] publicCompressed) =>
        Bech32Encode("bc", 0, Hash160(publicCompressed));

    /// <summary>Solana address: base58(ed25519 public key).</summary>
    public static string SolanaAddress(byte[] ed25519PublicKey) => Base58Encode(ed25519PublicKey);

    /// <summary>Generate a fresh custodial address for a chain, returning the key material.</summary>
    public static (string Address, string Algorithm, string PrivateKeyHex, string PublicKeyHex) GenerateChainKey(string chainId)
    {
        switch (SchemeFor(chainId))
        {
            case ChainScheme.Evm:
            {
                var k = GenerateSecp256k1();
                return (EvmAddress(k.PublicUncompressed), "secp256k1",
                    Hex(k.PrivateKey), Hex(k.PublicUncompressed));
            }
            case ChainScheme.Tron:
            {
                var k = GenerateSecp256k1();
                return (TronAddress(k.PublicUncompressed), "secp256k1",
                    Hex(k.PrivateKey), Hex(k.PublicUncompressed));
            }
            case ChainScheme.Bitcoin:
            {
                var k = GenerateSecp256k1();
                return (BitcoinBech32Address(k.PublicCompressed), "secp256k1",
                    Hex(k.PrivateKey), Hex(k.PublicCompressed));
            }
            case ChainScheme.Solana:
            {
                var priv = new Ed25519PrivateKeyParameters(Random);
                return (SolanaAddress(priv.GeneratePublicKey().GetEncoded()), "ed25519",
                    Hex(priv.GetEncoded()), Hex(priv.GeneratePublicKey().GetEncoded()));
            }
            default:
                throw new NotSupportedException($"Unsupported chain scheme for '{chainId}'.");
        }
    }

    // ------------------------------------------------------------ signatures

    /// <summary>Deterministic (RFC 6979) secp256k1 ECDSA over a 32-byte digest, low-s normalised. Returns r||s.</summary>
    public static byte[] Secp256k1Sign(byte[] privateKey, byte[] digest32)
    {
        var signer = new ECDsaSigner(new HMacDsaKCalculator(new Sha256Digest()));
        signer.Init(true, new ECPrivateKeyParameters(new BcBigInteger(1, privateKey), K1Domain));
        var sig = signer.GenerateSignature(digest32);
        var r = PadLeft(sig[0].ToByteArrayUnsigned(), 32);
        var sBig = sig[1];
        var halfN = K1Domain.N.ShiftRight(1);
        if (sBig.CompareTo(halfN) > 0) sBig = K1Domain.N.Subtract(sBig);
        return r.Concat(PadLeft(sBig.ToByteArrayUnsigned(), 32)).ToArray();
    }

    public static bool Secp256k1Verify(byte[] publicKey, byte[] digest32, byte[] signature64)
    {
        try
        {
            var point = Secp256k1.Curve.DecodePoint(publicKey);
            var pub = new ECPublicKeyParameters(point, K1Domain);
            var r = new BcBigInteger(1, signature64.AsSpan(0, 32).ToArray());
            var s = new BcBigInteger(1, signature64.AsSpan(32, 32).ToArray());
            var verifier = new ECDsaSigner();
            verifier.Init(false, pub);
            return verifier.VerifySignature(digest32, r, s);
        }
        catch
        {
            return false;
        }
    }

    /// <summary>Sign an arbitrary payload with a custodied key. Returns (signatureHex, publicKeyHex).</summary>
    public static (string SignatureHex, string PublicKeyHex) SignPayload(
        string algorithm, byte[] privateKey, byte[] payload, string? chainId)
    {
        switch (algorithm)
        {
            case "secp256k1":
            {
                var digest = chainId is not null && SchemeFor(chainId) == ChainScheme.Evm
                    ? Keccak256(payload)
                    : SHA256.HashData(payload);
                var sig = Secp256k1Sign(privateKey, digest);
                return (Hex(sig), Hex(Secp256k1PublicFromPrivate(privateKey, compressed: false)));
            }
            case "ed25519":
            {
                var priv = new Ed25519PrivateKeyParameters(privateKey, 0);
                var signer = new Ed25519Signer();
                signer.Init(true, priv);
                signer.BlockUpdate(payload, 0, payload.Length);
                return (Hex(signer.GenerateSignature()), Hex(priv.GeneratePublicKey().GetEncoded()));
            }
            case "secp256r1":
            {
                using var ecdsa = ECDsa.Create();
                ecdsa.ImportPkcs8PrivateKey(privateKey, out _);
                var sig = ecdsa.SignData(payload, HashAlgorithmName.SHA256);
                return (Hex(sig), Hex(ecdsa.ExportSubjectPublicKeyInfo()));
            }
            case "rsa":
            {
                using var rsa = RSA.Create();
                rsa.ImportPkcs8PrivateKey(privateKey, out _);
                var sig = rsa.SignData(payload, HashAlgorithmName.SHA256, RSASignaturePadding.Pkcs1);
                return (Hex(sig), Convert.ToBase64String(rsa.ExportSubjectPublicKeyInfo()));
            }
            default:
                throw new NotSupportedException($"Signing for algorithm '{algorithm}' is not supported.");
        }
    }

    /// <summary>Verify a signature produced by <see cref="SignPayload"/> or an equivalent signer.</summary>
    public static bool VerifyPayload(
        string algorithm, byte[] publicKey, byte[] payload, byte[] signature)
    {
        try
        {
            switch (algorithm)
            {
                case "secp256k1":
                {
                    if (signature.Length != 64) return false;
                    // Accept both digests this module produces: Keccak-256 (EVM) and SHA-256.
                    if (Secp256k1Verify(publicKey, Keccak256(payload), signature)) return true;
                    return Secp256k1Verify(publicKey, SHA256.HashData(payload), signature);
                }
                case "ed25519":
                {
                    var verifier = new Ed25519Signer();
                    verifier.Init(false, new Ed25519PublicKeyParameters(publicKey, 0));
                    verifier.BlockUpdate(payload, 0, payload.Length);
                    return verifier.VerifySignature(signature);
                }
                case "secp256r1":
                {
                    using var ecdsa = ECDsa.Create();
                    ecdsa.ImportSubjectPublicKeyInfo(publicKey, out _);
                    return ecdsa.VerifyData(payload, signature, HashAlgorithmName.SHA256);
                }
                case "rsa":
                {
                    using var rsa = RSA.Create();
                    rsa.ImportSubjectPublicKeyInfo(publicKey, out _);
                    return rsa.VerifyData(payload, signature, HashAlgorithmName.SHA256, RSASignaturePadding.Pkcs1);
                }
                default:
                    return false;
            }
        }
        catch
        {
            return false;
        }
    }

    // ---------------------------------------------------------------- BIP32

    public sealed record HdNode(byte[] PrivateKey, byte[] ChainCode, byte Depth, byte[] ParentFingerprint, uint ChildNumber)
    {
        public byte[] PublicCompressed => Secp256k1PublicFromPrivate(PrivateKey, compressed: true);

        /// <summary>BIP-0173-style base58check serialised extended public key (xpub).</summary>
        public string ToXpub()
        {
            var buf = new List<byte>(78);
            buf.AddRange(new byte[] { 0x04, 0x88, 0xB2, 0x1E });          // xpub version
            buf.Add(Depth);
            buf.AddRange(ParentFingerprint);
            buf.AddRange(Ser32(ChildNumber));
            buf.AddRange(ChainCode);
            buf.AddRange(PublicCompressed);
            return Base58CheckEncode(buf.ToArray());
        }
    }

    public static HdNode Bip32Master(byte[] seed)
    {
        var i = Hmac512(Encoding.ASCII.GetBytes("Bitcoin seed"), seed);
        var priv = i[..32];
        var cc = i[32..];
        ValidateChildKey(priv);
        return new HdNode(priv, cc, 0, new byte[4], 0);
    }

    public static HdNode Bip32Derive(HdNode node, uint index, bool hardened)
    {
        var i32 = Ser32(index | (hardened ? 0x80000000u : 0u));
        byte[] data;
        if (hardened)
        {
            data = new byte[1 + 32 + 4];
            data[0] = 0x00;
            Array.Copy(node.PrivateKey, 0, data, 1, 32);
            Array.Copy(i32, 0, data, 33, 4);
        }
        else
        {
            data = new byte[33 + 4];
            Array.Copy(node.PublicCompressed, 0, data, 0, 33);
            Array.Copy(i32, 0, data, 33, 4);
        }

        var i = Hmac512(node.ChainCode, data);
        var il = new BcBigInteger(1, i[..32]);
        var ki = new BcBigInteger(1, node.PrivateKey);
        var child = il.Add(ki).Mod(K1Domain.N).ToByteArrayUnsigned();
        ValidateChildKey(child);
        if (child.Length < 32) child = PadLeft(child, 32);

        var fingerprint = Hash160(node.PublicCompressed)[..4];
        return new HdNode(child, i[32..], (byte)(node.Depth + 1), fingerprint, index | (hardened ? 0x80000000u : 0u));
    }

    /// <summary>Parse "m/44'/60'/0'/0/i" and derive the child node (secp256k1, BIP32).</summary>
    public static HdNode Bip32DerivePath(byte[] seed, string path)
    {
        var node = Bip32Master(seed);
        var segments = (path ?? string.Empty).Trim().TrimStart('m', 'M').Trim('/');
        if (segments.Length == 0) return node;
        foreach (var seg in segments.Split('/', StringSplitOptions.RemoveEmptyEntries))
        {
            var hardened = seg.EndsWith('\'') || seg.EndsWith('h') || seg.EndsWith('H');
            var num = uint.Parse(seg.TrimEnd('\'', 'h', 'H'), CultureInfo.InvariantCulture);
            node = Bip32Derive(node, num, hardened);
        }
        return node;
    }

    private static void ValidateChildKey(byte[] key)
    {
        var k = new BcBigInteger(1, key);
        if (k.SignValue == 0 || k.CompareTo(K1Domain.N) >= 0)
            throw new InvalidOperationException("BIP32 produced an invalid child key; derivation must be retried with the next index.");
    }

    private static byte[] Hmac512(byte[] key, byte[] data)
    {
        var h = new HMac(new Sha512Digest());
        h.Init(new KeyParameter(key));
        h.BlockUpdate(data, 0, data.Length);
        var o = new byte[64];
        h.DoFinal(o, 0);
        return o;
    }

    private static byte[] Ser32(uint v) =>
        new[] { (byte)(v >> 24), (byte)(v >> 16), (byte)(v >> 8), (byte)v };

    // ---------------------------------------------------------------- TOTP

    /// <summary>RFC-6238 TOTP over a base32 secret; verifies the current step +/- <paramref name="window"/>.</summary>
    public static bool VerifyTotp(string base32Secret, string code, int window = 1, int stepSeconds = 30, int digits = 6)
    {
        if (string.IsNullOrWhiteSpace(code) || code.Any(c => !char.IsDigit(c))) return false;
        byte[] key;
        try { key = Base32Decode(base32Secret); }
        catch { return false; }

        var now = DateTimeOffset.UtcNow.ToUnixTimeSeconds() / stepSeconds;
        for (var w = -window; w <= window; w++)
        {
            if (TotpAt(key, now + w, digits) == code) return true;
        }
        return false;
    }

    public static string TotpAt(byte[] key, long counter, int digits)
    {
        var buf = BitConverter.GetBytes(counter);
        if (BitConverter.IsLittleEndian) Array.Reverse(buf);
        using var h = new HMACSHA1(key);
        var hash = h.ComputeHash(buf);
        var offset = hash[^1] & 0x0F;
        var bin = ((hash[offset] & 0x7F) << 24) | (hash[offset + 1] << 16) | (hash[offset + 2] << 8) | hash[offset + 3];
        var mod = (int)System.Math.Pow(10, digits);
        return (bin % mod).ToString($"D{digits}", CultureInfo.InvariantCulture);
    }

    // ------------------------------------------------------------ primitives

    private const string Base58Alphabet = "123456789ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnopqrstuvwxyz";

    public static string Base58Encode(byte[] data)
    {
        var zeros = 0;
        while (zeros < data.Length && data[zeros] == 0) zeros++;
        var value = new System.Numerics.BigInteger(data.Reverse().Concat(new byte[] { 0 }).ToArray());
        var sb = new StringBuilder();
        while (value > 0)
        {
            value = System.Numerics.BigInteger.DivRem(value, 58, out var rem);
            sb.Insert(0, Base58Alphabet[(int)rem]);
        }
        return new string('1', zeros) + sb;
    }

    public static string Base58CheckEncode(byte[] payload)
    {
        var checksum = SHA256.HashData(SHA256.HashData(payload))[..4];
        return Base58Encode(payload.Concat(checksum).ToArray());
    }

    public static byte[]? Base58CheckDecode(string encoded)
    {
        try
        {
            var raw = Base58Decode(encoded);
            if (raw.Length < 5) return null;
            var payload = raw[..^4];
            var checksum = SHA256.HashData(SHA256.HashData(payload))[..4];
            return checksum.SequenceEqual(raw[^4..]) ? payload : null;
        }
        catch { return null; }
    }

    public static byte[] Base58Decode(string s)
    {
        var value = System.Numerics.BigInteger.Zero;
        foreach (var c in s)
        {
            var idx = Base58Alphabet.IndexOf(c);
            if (idx < 0) throw new FormatException($"Invalid base58 character '{c}'.");
            value = value * 58 + idx;
        }
        var bytes = value.ToByteArray(isUnsigned: true, isBigEndian: true);
        var zeros = 0;
        while (zeros < s.Length && s[zeros] == '1') zeros++;
        return new byte[zeros].Concat(bytes).ToArray();
    }

    /// <summary>BIP-0173 bech32 (v0 witness program only — bech32, not bech32m).</summary>
    public static string Bech32Encode(string hrp, int witnessVersion, byte[] program)
    {
        if (witnessVersion != 0) throw new NotSupportedException("Only bech32 v0 programs are supported.");
        var data = new List<int> { witnessVersion };
        data.AddRange(ConvertBits(program, 8, 5, pad: true));
        var checksum = Bech32Checksum(hrp, data);
        var sb = new StringBuilder(hrp).Append('1');
        const string charset = "qpzry9x8gf2tvdw0s3jn54khce6mua7l";
        foreach (var d in data.Concat(checksum)) sb.Append(charset[d]);
        return sb.ToString();
    }

    private static int[] Bech32Checksum(string hrp, List<int> data)
    {
        var values = HrpExpand(hrp).Concat(data).Concat(new int[6]).ToList();
        var polymod = Bech32Polymod(values) ^ 1;
        var ret = new int[6];
        for (var i = 0; i < 6; i++) ret[i] = (polymod >> (5 * (5 - i))) & 31;
        return ret;
    }

    private static IEnumerable<int> HrpExpand(string hrp) =>
        hrp.Select(c => c >> 5).Concat(new[] { 0 }).Concat(hrp.Select(c => c & 31));

    private static int Bech32Polymod(IEnumerable<int> values)
    {
        var chk = 1;
        int[] gen = { 0x3b6a57b2, 0x26508e6d, 0x1ea119fa, 0x3d4233dd, 0x2a1462b3 };
        foreach (var v in values)
        {
            var top = chk >> 25;
            chk = ((chk & 0x1ffffff) << 5) ^ v;
            for (var i = 0; i < 5; i++)
                if (((top >> i) & 1) == 1) chk ^= gen[i];
        }
        return chk;
    }

    private static int[] ConvertBits(byte[] data, int fromBits, int toBits, bool pad)
    {
        var acc = 0; var bits = 0;
        var ret = new List<int>();
        var maxv = (1 << toBits) - 1;
        foreach (var b in data)
        {
            acc = (acc << fromBits) | b;
            bits += fromBits;
            while (bits >= toBits)
            {
                bits -= toBits;
                ret.Add((acc >> bits) & maxv);
            }
        }
        if (pad && bits > 0) ret.Add((acc << (toBits - bits)) & maxv);
        return ret.ToArray();
    }

    public static byte[] Base32Decode(string base32)
    {
        const string alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";
        var bits = 0; var acc = 0;
        var outBytes = new List<byte>();
        foreach (var c in base32.Trim().TrimEnd('=').ToUpperInvariant())
        {
            var idx = alphabet.IndexOf(c);
            if (idx < 0) throw new FormatException($"Invalid base32 character '{c}'.");
            acc = (acc << 5) | idx;
            bits += 5;
            if (bits >= 8)
            {
                bits -= 8;
                outBytes.Add((byte)(acc >> bits));
            }
        }
        return outBytes.ToArray();
    }

    public static string GenerateTotpSecret()
    {
        var bytes = RandomNumberGenerator.GetBytes(20);
        const string alphabet = "ABCDEFGHIJKLMNOPQRSTUVWXYZ234567";
        var sb = new StringBuilder(32);
        var acc = 0; var bits = 0;
        foreach (var b in bytes)
        {
            acc = (acc << 8) | b;
            bits += 8;
            while (bits >= 5)
            {
                bits -= 5;
                sb.Append(alphabet[(acc >> bits) & 31]);
            }
        }
        if (bits > 0) sb.Append(alphabet[(acc << (5 - bits)) & 31]);
        return sb.ToString();
    }

    public static byte[] PadLeft(byte[] data, int size) =>
        data.Length >= size ? data[^size..] : new byte[size - data.Length].Concat(data).ToArray();

    public static string Hex(byte[] data) => Convert.ToHexString(data).ToLowerInvariant();

    public static byte[] UnHex(string hex)
    {
        var h = (hex ?? string.Empty).Trim();
        if (h.StartsWith("0x", StringComparison.OrdinalIgnoreCase)) h = h[2..];
        return Convert.FromHexString(h);
    }
}

/// <summary>
/// Azure Key Vault-backed private-key store. This is the custody gate: with no
/// vault configured the module refuses to mint keys or addresses rather than
/// holding key material in-process or in the database.
/// </summary>
internal sealed class KeyVaultKeyStore
{
    private readonly ILogger _logger;
    private readonly string? _vaultUri;

    public KeyVaultKeyStore(IConfiguration configuration, ILogger logger)
    {
        _logger = logger;
        _vaultUri =
            Environment.GetEnvironmentVariable("CRYPTO_HOST_KEY_VAULT_URI")
            ?? Environment.GetEnvironmentVariable("AZURE_KEY_VAULT_URI")
            ?? configuration["CryptoHost:KeyVaultUri"]
            ?? configuration["Azure:KeyVault:Uri"]
            ?? configuration["KeyVault:Uri"]
            ?? ComposeFromName(
                Environment.GetEnvironmentVariable("CRYPTO_HOST_KEY_VAULT_NAME")
                ?? Environment.GetEnvironmentVariable("AZURE_KEY_VAULT_NAME")
                ?? configuration["Azure:KeyVault:Name"]
                ?? configuration["KeyVault:Name"]);
    }

    private static string? ComposeFromName(string? name) =>
        string.IsNullOrWhiteSpace(name) ? null : $"https://{name.Trim().TrimEnd('/')}.vault.azure.net";

    public bool IsConfigured => !string.IsNullOrWhiteSpace(_vaultUri);

    private SecretClient Client()
    {
        if (!IsConfigured)
        {
            // Custody gate — Machine Law: fail closed on missing config/credentials.
            throw new InvalidOperationException(
                "PRODUCTION ERROR: no key-custody backend is configured for CryptoHostService.Module. " +
                "Set CRYPTO_HOST_KEY_VAULT_URI / AZURE_KEY_VAULT_URI (or Azure:KeyVault:Name) so generated " +
                "key material is vaulted. Refusing to mint addresses or signatures with no custody behind them.");
        }
        return new SecretClient(new Uri(_vaultUri!), new DefaultAzureCredential());
    }

    public static string CustodyName(string prefix, params string[] parts)
    {
        var name = prefix + "-" + string.Join("-", parts.Select(Sanitize));
        return name.Trim('-');
    }

    private static string Sanitize(string value) =>
        string.Concat((value ?? string.Empty).Select(c => char.IsLetterOrDigit(c) ? char.ToLowerInvariant(c) : '-'));

    /// <summary>Persist key material as a JSON secret. Returns the custody name used.</summary>
    public async Task<string> PutAsync(string name, object payload, IDictionary<string, string>? tags, CancellationToken ct)
    {
        var client = Client();
        var secret = await client.SetSecretAsync(name, JsonSerializer.Serialize(payload), ct).ConfigureAwait(false);
        if (tags is { Count: > 0 })
        {
            foreach (var t in tags) secret.Value.Properties.Tags[t.Key] = t.Value;
            await client.UpdateSecretPropertiesAsync(secret.Value.Properties, ct).ConfigureAwait(false);
        }
        return name;
    }

    public async Task<JsonDocument?> GetAsync(string name, CancellationToken ct)
    {
        var client = Client();
        try
        {
            var secret = await client.GetSecretAsync(name, cancellationToken: ct).ConfigureAwait(false);
            return JsonDocument.Parse(secret.Value.Value);
        }
        catch (Azure.RequestFailedException ex) when (ex.Status == 404)
        {
            return null;
        }
    }

    /// <summary>Enumerate custody secrets under a prefix (server-side name list, tags included).</summary>
    public async Task<IReadOnlyList<(string Name, IReadOnlyDictionary<string, string> Tags)>> ListAsync(string prefix, CancellationToken ct)
    {
        var client = Client();
        var results = new List<(string, IReadOnlyDictionary<string, string>)>();
        await foreach (var props in client.GetPropertiesOfSecretsAsync(ct).ConfigureAwait(false))
        {
            if (props.Name.StartsWith(prefix, StringComparison.Ordinal) && props.Enabled == true)
                results.Add((props.Name, (IReadOnlyDictionary<string, string>)new Dictionary<string, string>(props.Tags)));
        }
        return results;
    }
}
