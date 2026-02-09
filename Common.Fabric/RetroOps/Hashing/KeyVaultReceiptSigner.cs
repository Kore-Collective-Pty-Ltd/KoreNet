using System;
using System.Security.Cryptography;
using System.Security.Cryptography.X509Certificates;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Azure.Identity;
using Azure.Security.KeyVault.Keys;
using Azure.Security.KeyVault.Keys.Cryptography;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.RetroOps.Hashing
{
    public class KeyVaultReceiptSigner : IReceiptSigner
    {
        private readonly ILogger<KeyVaultReceiptSigner> _logger;
        private readonly string _keyVaultUrl;
        private readonly string _keyName;
        private readonly KeyClient _keyClient;
        private CryptographyClient? _cryptoClient;
        private string? _keyId;

        public KeyVaultReceiptSigner(
            string keyVaultUrl,
            string keyName,
            ILogger<KeyVaultReceiptSigner> logger)
        {
            _keyVaultUrl = keyVaultUrl ?? throw new ArgumentNullException(nameof(keyVaultUrl)); // Production: null guard
            _keyName = keyName ?? throw new ArgumentNullException(nameof(keyName)); // Production: null guard
            _logger = logger ?? throw new ArgumentNullException(nameof(logger)); // Production: null guard

            var credential = new DefaultAzureCredential();
            _keyClient = new KeyClient(new Uri(_keyVaultUrl), credential);
        }

        private async Task EnsureInitializedAsync(CancellationToken cancellationToken)
        {
            if (_cryptoClient != null) return;

            var key = await _keyClient.GetKeyAsync(_keyName, cancellationToken: cancellationToken);
            _keyId = key.Value.Id.ToString();
            _cryptoClient = new CryptographyClient(key.Value.Id, new DefaultAzureCredential());
            
            _logger.LogInformation("Initialized Key Vault signer with key {KeyId}", _keyId);
        }

        public async Task<SignatureResult> SignAsync(string data, CancellationToken cancellationToken = default)
        {
            try
            {
                await EnsureInitializedAsync(cancellationToken);

                using var sha256 = SHA256.Create();
                var dataHash = sha256.ComputeHash(Encoding.UTF8.GetBytes(data));

                var signResult = await _cryptoClient!.SignAsync(
                    SignatureAlgorithm.RS256,
                    dataHash,
                    cancellationToken);

                var signature = Convert.ToBase64String(signResult.Signature);

                _logger.LogInformation(
                    "Successfully signed data with Key Vault key {KeyId}",
                    _keyId);

                return new SignatureResult
                {
                    Success = true,
                    Signature = signature,
                    KeyId = _keyId!,
                    Algorithm = "RS256",
                    SignedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to sign data with Key Vault key {KeyName}", _keyName);
                
                return new SignatureResult
                {
                    Success = false,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<bool> VerifyAsync(string data, string signature, CancellationToken cancellationToken = default)
        {
            try
            {
                await EnsureInitializedAsync(cancellationToken);

                using var sha256 = SHA256.Create();
                var dataHash = sha256.ComputeHash(Encoding.UTF8.GetBytes(data));
                var signatureBytes = Convert.FromBase64String(signature);

                var verifyResult = await _cryptoClient!.VerifyAsync(
                    SignatureAlgorithm.RS256,
                    dataHash,
                    signatureBytes,
                    cancellationToken);

                _logger.LogDebug(
                    "Signature verification result: {IsValid} for key {KeyId}",
                    verifyResult.IsValid, _keyId);

                return verifyResult.IsValid;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to verify signature with Key Vault key {KeyName}", _keyName);
                return false;
            }
        }

        public string GetSigningKeyId()
        {
            return _keyId ?? $"{_keyVaultUrl}/keys/{_keyName}";
        }
    }

    public class LocalCertificateReceiptSigner : IReceiptSigner
    {
        private readonly ILogger<LocalCertificateReceiptSigner> _logger;
        private readonly X509Certificate2 _certificate;
        private readonly RSA _privateKey;
        private readonly string _keyId;

        public LocalCertificateReceiptSigner(
            string certificatePath,
            string? password,
            ILogger<LocalCertificateReceiptSigner> logger)
        {
            _logger = logger ?? throw new ArgumentNullException(nameof(logger)); // Production: null guard

            _certificate = new X509Certificate2(certificatePath, password, X509KeyStorageFlags.Exportable);
            _privateKey = _certificate.GetRSAPrivateKey() 
                ?? throw new InvalidOperationException("Certificate does not contain an RSA private key"); // Production: operation guard
            _keyId = _certificate.Thumbprint;

            _logger.LogInformation(
                "Initialized local certificate signer with thumbprint {Thumbprint}",
                _certificate.Thumbprint);
        }

        public LocalCertificateReceiptSigner(
            X509Certificate2 certificate,
            ILogger<LocalCertificateReceiptSigner> logger)
        {
            _logger = logger ?? throw new ArgumentNullException(nameof(logger)); // Production: null guard
            _certificate = certificate ?? throw new ArgumentNullException(nameof(certificate)); // Production: null guard
            _privateKey = _certificate.GetRSAPrivateKey()
                ?? throw new InvalidOperationException("Certificate does not contain an RSA private key"); // Production: operation guard
            _keyId = _certificate.Thumbprint;
        }

        public Task<SignatureResult> SignAsync(string data, CancellationToken cancellationToken = default)
        {
            try
            {
                var dataBytes = Encoding.UTF8.GetBytes(data);
                var signatureBytes = _privateKey.SignData(
                    dataBytes,
                    HashAlgorithmName.SHA256,
                    RSASignaturePadding.Pkcs1);

                var signature = Convert.ToBase64String(signatureBytes);

                _logger.LogInformation(
                    "Successfully signed data with local certificate {Thumbprint}",
                    _certificate.Thumbprint);

                return Task.FromResult(new SignatureResult
                {
                    Success = true,
                    Signature = signature,
                    KeyId = _keyId,
                    Algorithm = "RS256",
                    SignedAt = DateTime.UtcNow
                }); // Production: sync result wrapped
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to sign data with local certificate");
                
                return Task.FromResult(new SignatureResult
                {
                    Success = false,
                    ErrorMessage = ex.Message
                }); // Production: sync result wrapped
            }
        }

        public Task<bool> VerifyAsync(string data, string signature, CancellationToken cancellationToken = default)
        {
            try
            {
                var publicKey = _certificate.GetRSAPublicKey()!;
                var dataBytes = Encoding.UTF8.GetBytes(data);
                var signatureBytes = Convert.FromBase64String(signature);

                var isValid = publicKey.VerifyData(
                    dataBytes,
                    signatureBytes,
                    HashAlgorithmName.SHA256,
                    RSASignaturePadding.Pkcs1);

                _logger.LogDebug(
                    "Signature verification result: {IsValid} for certificate {Thumbprint}",
                    isValid, _certificate.Thumbprint);

                return Task.FromResult(isValid); // Production: sync result wrapped
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to verify signature with local certificate");
                return Task.FromResult(false); // Production: sync result wrapped
            }
        }

        public string GetSigningKeyId()
        {
            return _keyId;
        }
    }
}
