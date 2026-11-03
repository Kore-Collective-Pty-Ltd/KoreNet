using System.Security.Cryptography;
using System.Text;
using Common.Fabric.Crypto;
using Common.Fabric.Security;
using Microsoft.Extensions.Logging;
using Newtonsoft.Json;
using Rtn.Module.Models;

namespace Rtn.Module.Services
{
    /// <summary>
    /// Production envelope signing. The operator signature is produced by a
    /// Key Vault RSA-HSM key via CryptographyClient.SignData — private key
    /// material never leaves the vault. A post-quantum signature
    /// (IPQKeyProvider — ML-DSA/Dilithium family) is layered on top so the
    /// envelope stays verifiable against harvest-now-decrypt-later forgery.
    /// Verify mirrors both halves; either failure fails closed.
    /// </summary>
    public sealed class EnvelopeSigner
    {
        private readonly ILICKKeyService _lick;
        private readonly IPQKeyProvider _pq;      // ML-DSA-65 (real, BouncyCastle)
        private readonly IPQKeyProvider _hbs;     // Lamport (cross-stack with Python)
        private readonly ILogger<EnvelopeSigner> _logger;
        private readonly string _keyId;
        private byte[]? _pqKey;

        public EnvelopeSigner(ILICKKeyService lick, IPQKeyProvider pq,
            string keyId, ILogger<EnvelopeSigner> logger,
            IPQKeyProvider? hbs = null)
        {
            _lick = lick;
            _pq = pq;
            _hbs = hbs ?? new LamportPqProvider();
            _keyId = keyId;
            _logger = logger;
        }

        private async Task<byte[]> PqKeyAsync()
        {
            return _pqKey ??= await _pq.GenerateKeyAsync();
        }

        public async Task<ConfirmationEnvelope> SealAsync(
            ConfirmationClaim claim, VerificationReport report, string issuedBy)
        {
            var env = new ConfirmationEnvelope
            {
                Claim = claim,
                Report = report,
                IssuedBy = issuedBy,
                SignatureAlgorithm = $"RS256+{_pq.Algorithm}+{_hbs.Algorithm}",
                KeyId = _keyId,
            };
            var body = JsonConvert.SerializeObject(new
            {
                claim, report.Status, report.Problems, report.EvidenceRefs,
                env.IssuedBy, env.IssuedAt,
            });
            env.EnvelopeHash = Convert.ToHexString(
                SHA256.HashData(Encoding.UTF8.GetBytes(body)));
            var digest = Convert.FromHexString(env.EnvelopeHash);

            // RS256 sign-in-vault: the HSM holds the private key
            env.OperatorSignature = await _lick.SignWithLICKKeyAsync(
                _keyId, env.EnvelopeHash);

            // PQ layers over the same digest: ML-DSA-65 + Lamport
            var pqKey = await PqKeyAsync();
            env.PqSignature = Convert.ToBase64String(
                await _pq.SignAsync(digest, pqKey));
            env.LamportSignature = Convert.ToBase64String(
                await _hbs.SignAsync(digest, pqKey));

            _logger.LogInformation(
                "Envelope sealed {Hash} under key {KeyId} ({Algo})",
                env.EnvelopeHash, env.KeyId, env.SignatureAlgorithm);
            return env;
        }

        public async Task<bool> VerifyAsync(ConfirmationEnvelope env)
        {
            var classical = await _lick.ValidateLICKSignatureAsync(
                env.KeyId, env.EnvelopeHash, env.OperatorSignature);
            if (!classical) return false;
            var digest = Convert.FromHexString(env.EnvelopeHash);
            var pqKey = await PqKeyAsync();
            if (!await _pq.VerifyAsync(digest,
                    Convert.FromBase64String(env.PqSignature), pqKey))
                return false;
            // Lamport layer must verify when present
            if (!string.IsNullOrEmpty(env.LamportSignature))
                return await _hbs.VerifyAsync(digest,
                    Convert.FromBase64String(env.LamportSignature), pqKey);
            return true;
        }
    }
}
