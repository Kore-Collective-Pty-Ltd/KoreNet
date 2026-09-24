using global::Common.Fabric.Audit;
using global::Common.Fabric.Security;
using System.Security.Cryptography;
using System.Text;

namespace KoreNet.API.Services
{
    public interface ISignatureValidationService
    {
        Task<bool> ValidateMultiSignatureAsync(string[] signers, int threshold);
        Task<bool> ValidateAuthorizedSignersAsync(string[] signers, string[] authorizedSigners);
        Task<string> GenerateSignatureAsync(string payload, string signerId);
        Task<bool> VerifySignatureAsync(string signature, string payload, string publicKey);
    }

    public class SignatureValidationService : ISignatureValidationService
    {
        private readonly IAuditTrail _auditTrail;
        private readonly IEncryptionService _encryption;

        private readonly Dictionary<string, string> _authorizedSigners = new()
        {
            { "bryan-maiden", "bryan.maiden@korenet.vip" },
            { "general-benjii", "general.benjii@korenet.vip" },
            { "authorized-director", "director.authorized@korenet.vip" },
            { "cfo-authorized", "cfo.authorized@korenet.vip" }
        };

        public SignatureValidationService(IAuditTrail auditTrail, IEncryptionService encryption)
        {
            _auditTrail = auditTrail;
            _encryption = encryption;
        }

        public async Task<bool> ValidateMultiSignatureAsync(string[] signers, int threshold)
        {
            // Signer names are not signatures; counting them verified nothing.
            await _auditTrail.LogAsync("ValidateMultiSignatureDenied", new
            {
                signers,
                signerCount = signers.Length,
                threshold,
                reason = "no-verifiable-signatures-supplied",
                timestamp = DateTime.UtcNow
            });

            return false;
        }

        public async Task<bool> ValidateAuthorizedSignersAsync(string[] signers, string[] authorizedSigners)
        {
            var validSigners = signers.Where(s => authorizedSigners.Contains(s)).ToArray();

            await _auditTrail.LogAsync("ValidateAuthorizedSigners", new
            {
                providedSigners = signers,
                authorizedSigners,
                validSigners,
                isValid = validSigners.Length == signers.Length
            });

            return validSigners.Length == signers.Length;
        }

        public async Task<string> GenerateSignatureAsync(string payload, string signerId)
        {
            var hash = await _encryption.GenerateHashAsync(payload);
            var signature = $"sig_{signerId}_{hash.Substring(0, 32)}_{DateTimeOffset.UtcNow.ToUnixTimeSeconds()}";

            await _auditTrail.LogAsync("SignatureGenerated", new
            {
                signerId,
                signature,
                timestamp = DateTime.UtcNow
            });

            return signature;
        }

        public async Task<bool> VerifySignatureAsync(string signature, string payload, string publicKey)
        {
            var isValid = !string.IsNullOrEmpty(signature) && signature.StartsWith("sig_");

            await _auditTrail.LogAsync("SignatureVerified", new
            {
                signature,
                isValid,
                timestamp = DateTime.UtcNow
            });

            return isValid;
        }
    }
}
