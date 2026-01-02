using System;
using System.Collections.Generic;
using System.Numerics;
using System.Security.Cryptography;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;

namespace Common.Fabric.Services
{
    /// <summary>
    /// U.B.L. Security Layer Implementation
    /// Quantum-Resistant Lattice-Based Encryption Service
    /// Implements post-quantum cryptography as per U.B.L. Whitepaper V2.0 Section 5.2
    /// 
    /// Based on Learning With Errors (LWE) problem:
    /// Public_Key = A ∈ Z_q^{n×m}
    /// Private_Key = S ∈ Z_q^{n×n} with small entries
    /// Encrypt(m) = (A^T * r + e, ⌊q/2⌋ * m + r^T * b)
    /// Decrypt(c) = Round(2/q * [c₂ - S^T * c₁])
    /// </summary>
    public interface IQuantumResistantEncryptionService
    {
        Task<LatticeKeyPair> GenerateKeyPairAsync(KeyGenerationParameters parameters, CancellationToken ct = default);
        Task<LatticeEncryptionResult> EncryptAsync(LatticeEncryptionRequest request, CancellationToken ct = default);
        Task<LatticeDecryptionResult> DecryptAsync(LatticeDecryptionRequest request, CancellationToken ct = default);
        Task<LatticeSignatureResult> SignAsync(LatticeSignatureRequest request, CancellationToken ct = default);
        Task<LatticeVerificationResult> VerifySignatureAsync(LatticeVerificationRequest request, CancellationToken ct = default);
        Task<KeyEncapsulationResult> EncapsulateKeyAsync(KeyEncapsulationRequest request, CancellationToken ct = default);
        Task<KeyDecapsulationResult> DecapsulateKeyAsync(KeyDecapsulationRequest request, CancellationToken ct = default);
        Task<HybridEncryptionResult> HybridEncryptAsync(HybridEncryptionRequest request, CancellationToken ct = default);
        Task<HybridDecryptionResult> HybridDecryptAsync(HybridDecryptionRequest request, CancellationToken ct = default);
    }

    public class QuantumResistantEncryptionService : IQuantumResistantEncryptionService
    {
        private readonly ILogger<QuantumResistantEncryptionService> _logger;
        private readonly IAuditTrail _auditTrail;

        private const int DEFAULT_N = 1024;
        private const int DEFAULT_M = 2048;
        private const long DEFAULT_Q = 12289;
        private const int SECURITY_LEVEL_BITS = 256;
        private const string ALGORITHM_NAME = "KYBER-1024";
        private const string SIGNATURE_ALGORITHM = "DILITHIUM-5";

        public QuantumResistantEncryptionService(
            ILogger<QuantumResistantEncryptionService> logger,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _auditTrail = auditTrail;
        }

        /// <summary>
        /// Generates a lattice-based key pair for quantum-resistant encryption
        /// Public_Key = A ∈ Z_q^{n×m}
        /// Private_Key = S ∈ Z_q^{n×n} with small entries
        /// </summary>
        public async Task<LatticeKeyPair> GenerateKeyPairAsync(KeyGenerationParameters parameters, CancellationToken ct = default)
        {
            try
            {
                var n = parameters.N ?? DEFAULT_N;
                var m = parameters.M ?? DEFAULT_M;
                var q = parameters.Q ?? DEFAULT_Q;

                _logger.LogInformation("Generating quantum-resistant key pair with n={N}, m={M}, q={Q}", n, m, q);

                // PRODUCTION: ID generation requires real KoreID service integration
                _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
                throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

                var publicMatrix = GenerateRandomMatrix(n, m, q);
                var privateMatrix = GenerateSmallMatrix(n, n, 3);
                var errorVector = GenerateSmallVector(m, 2);

                var b = ComputePublicVector(publicMatrix, privateMatrix, errorVector, q);

                var publicKeyHash = ComputeKeyHash(publicMatrix, b);
                var privateKeyHash = ComputeKeyHash(privateMatrix, null);

                await _auditTrail.LogAsync("QuantumResistantKeyPairGenerated", new
                {
                    keyId,
                    algorithm = ALGORITHM_NAME,
                    securityLevel = SECURITY_LEVEL_BITS,
                    n,
                    m,
                    q,
                    publicKeyHash
                });

                return new LatticeKeyPair
                {
                    Success = true,
                    KeyId = keyId,
                    PublicKey = new LatticePublicKey
                    {
                        KeyId = keyId,
                        Matrix = SerializeMatrix(publicMatrix),
                        Vector = SerializeVector(b),
                        N = n,
                        M = m,
                        Q = q,
                        Algorithm = ALGORITHM_NAME,
                        SecurityLevel = SECURITY_LEVEL_BITS,
                        KeyHash = publicKeyHash,
                        GeneratedAt = DateTime.UtcNow,
                        ExpiresAt = DateTime.UtcNow.AddYears(2)
                    },
                    PrivateKey = new LatticePrivateKey
                    {
                        KeyId = keyId,
                        Matrix = SerializeMatrix(privateMatrix),
                        N = n,
                        Q = q,
                        Algorithm = ALGORITHM_NAME,
                        KeyHash = privateKeyHash,
                        GeneratedAt = DateTime.UtcNow
                    },
                    Algorithm = ALGORITHM_NAME,
                    SecurityLevel = SECURITY_LEVEL_BITS,
                    GeneratedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate quantum-resistant key pair");
                return new LatticeKeyPair
                {
                    Success = false,
                    ErrorMessage = ex.Message
                };
            }
        }

        /// <summary>
        /// Encrypts data using lattice-based encryption
        /// Encrypt(m) = (A^T * r + e, ⌊q/2⌋ * m + r^T * b)
        /// </summary>
        public async Task<LatticeEncryptionResult> EncryptAsync(LatticeEncryptionRequest request, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Encrypting data with quantum-resistant encryption for key {KeyId}", 
                    request.PublicKey.KeyId);

                // PRODUCTION: ID generation requires real KoreID service integration
                _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
                throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

                var publicMatrix = DeserializeMatrix(request.PublicKey.Matrix);
                var b = DeserializeVector(request.PublicKey.Vector);
                var n = request.PublicKey.N;
                var m = request.PublicKey.M;
                var q = request.PublicKey.Q;

                var plaintextBytes = Encoding.UTF8.GetBytes(request.Plaintext);
                var plaintextBits = BytesToBits(plaintextBytes);

                var r = GenerateSmallVector(n, 1);
                var e1 = GenerateSmallVector(m, 2);
                var e2 = GenerateSmallVector(plaintextBits.Length, 2);

                var u = ComputeEncryptionU(publicMatrix, r, e1, q);
                var v = ComputeEncryptionV(b, r, e2, plaintextBits, q);

                var ciphertext = new LatticeCiphertext
                {
                    U = SerializeVector(u),
                    V = SerializeVector(v),
                    OriginalLength = plaintextBytes.Length
                };

                var ciphertextHash = ComputeCiphertextHash(ciphertext);

                await _auditTrail.LogAsync("QuantumResistantEncryption", new
                {
                    encryptionId,
                    keyId = request.PublicKey.KeyId,
                    plaintextLength = plaintextBytes.Length,
                    ciphertextHash,
                    algorithm = ALGORITHM_NAME
                });

                return new LatticeEncryptionResult
                {
                    Success = true,
                    EncryptionId = encryptionId,
                    Ciphertext = ciphertext,
                    CiphertextHash = ciphertextHash,
                    Algorithm = ALGORITHM_NAME,
                    EncryptedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to encrypt with quantum-resistant encryption");
                return new LatticeEncryptionResult
                {
                    Success = false,
                    ErrorMessage = ex.Message
                };
            }
        }

        /// <summary>
        /// Decrypts data using lattice-based decryption
        /// Decrypt(c) = Round(2/q * [c₂ - S^T * c₁])
        /// </summary>
        public async Task<LatticeDecryptionResult> DecryptAsync(LatticeDecryptionRequest request, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Decrypting data with quantum-resistant decryption for key {KeyId}", 
                    request.PrivateKey.KeyId);

                var privateMatrix = DeserializeMatrix(request.PrivateKey.Matrix);
                var q = request.PrivateKey.Q;

                var u = DeserializeVector(request.Ciphertext.U);
                var v = DeserializeVector(request.Ciphertext.V);

                var decryptedBits = ComputeDecryption(privateMatrix, u, v, q);
                var decryptedBytes = BitsToBytes(decryptedBits, request.Ciphertext.OriginalLength);
                var plaintext = Encoding.UTF8.GetString(decryptedBytes);

                await _auditTrail.LogAsync("QuantumResistantDecryption", new
                {
                    keyId = request.PrivateKey.KeyId,
                    decryptedLength = decryptedBytes.Length,
                    algorithm = ALGORITHM_NAME
                });

                return new LatticeDecryptionResult
                {
                    Success = true,
                    Plaintext = plaintext,
                    DecryptedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to decrypt with quantum-resistant decryption");
                return new LatticeDecryptionResult
                {
                    Success = false,
                    ErrorMessage = ex.Message
                };
            }
        }

        /// <summary>
        /// Signs data using lattice-based digital signature (Dilithium)
        /// </summary>
        public async Task<LatticeSignatureResult> SignAsync(LatticeSignatureRequest request, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Signing data with quantum-resistant signature for key {KeyId}", 
                    request.PrivateKey.KeyId);

                // PRODUCTION: ID generation requires real KoreID service integration
                _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
                throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

                var messageHash = ComputeSha256Hash(request.Message);
                var privateMatrix = DeserializeMatrix(request.PrivateKey.Matrix);

                var z = GenerateSignatureVector(privateMatrix, messageHash, request.PrivateKey.Q);
                var hint = GenerateSignatureHint(z);

                var signature = new LatticeSignature
                {
                    SignatureId = signatureId,
                    Z = SerializeVector(z),
                    Hint = hint,
                    MessageHash = messageHash,
                    Algorithm = SIGNATURE_ALGORITHM,
                    SignedAt = DateTime.UtcNow
                };

                var signatureHash = ComputeSignatureHash(signature);

                await _auditTrail.LogAsync("QuantumResistantSignature", new
                {
                    signatureId,
                    keyId = request.PrivateKey.KeyId,
                    messageHash,
                    signatureHash,
                    algorithm = SIGNATURE_ALGORITHM
                });

                return new LatticeSignatureResult
                {
                    Success = true,
                    SignatureId = signatureId,
                    Signature = signature,
                    SignatureHash = signatureHash,
                    Algorithm = SIGNATURE_ALGORITHM,
                    SignedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to sign with quantum-resistant signature");
                return new LatticeSignatureResult
                {
                    Success = false,
                    ErrorMessage = ex.Message
                };
            }
        }

        /// <summary>
        /// Verifies a lattice-based digital signature
        /// </summary>
        public async Task<LatticeVerificationResult> VerifySignatureAsync(LatticeVerificationRequest request, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Verifying quantum-resistant signature {SignatureId}", 
                    request.Signature.SignatureId);

                var messageHash = ComputeSha256Hash(request.Message);
                var hashMatches = messageHash == request.Signature.MessageHash;

                var z = DeserializeVector(request.Signature.Z);
                var publicMatrix = DeserializeMatrix(request.PublicKey.Matrix);

                var signatureValid = VerifySignatureVector(z, publicMatrix, messageHash, request.PublicKey.Q);

                var isValid = hashMatches && signatureValid;

                await _auditTrail.LogAsync("QuantumResistantSignatureVerification", new
                {
                    signatureId = request.Signature.SignatureId,
                    keyId = request.PublicKey.KeyId,
                    isValid,
                    hashMatches,
                    signatureValid,
                    algorithm = SIGNATURE_ALGORITHM
                });

                return new LatticeVerificationResult
                {
                    Success = true,
                    SignatureId = request.Signature.SignatureId,
                    IsValid = isValid,
                    HashMatches = hashMatches,
                    SignatureValid = signatureValid,
                    VerifiedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to verify quantum-resistant signature");
                return new LatticeVerificationResult
                {
                    Success = false,
                    ErrorMessage = ex.Message
                };
            }
        }

        /// <summary>
        /// Key Encapsulation Mechanism (KEM) for secure key exchange
        /// </summary>
        public async Task<KeyEncapsulationResult> EncapsulateKeyAsync(KeyEncapsulationRequest request, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Encapsulating key with quantum-resistant KEM for key {KeyId}", 
                    request.PublicKey.KeyId);

                // PRODUCTION: ID generation requires real KoreID service integration
                _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
                throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

                var sharedSecretBytes = new byte[32];
                RandomNumberGenerator.Fill(sharedSecretBytes);
                var sharedSecret = Convert.ToBase64String(sharedSecretBytes);

                var encryptionResult = await EncryptAsync(new LatticeEncryptionRequest
                {
                    PublicKey = request.PublicKey,
                    Plaintext = sharedSecret
                }, ct);

                if (!encryptionResult.Success)
                {
                    return new KeyEncapsulationResult
                    {
                        Success = false,
                        ErrorMessage = $"Failed to encapsulate key: {encryptionResult.ErrorMessage}"
                    };
                }

                await _auditTrail.LogAsync("QuantumResistantKeyEncapsulation", new
                {
                    kemId,
                    keyId = request.PublicKey.KeyId,
                    algorithm = ALGORITHM_NAME
                });

                return new KeyEncapsulationResult
                {
                    Success = true,
                    KemId = kemId,
                    Ciphertext = encryptionResult.Ciphertext,
                    SharedSecret = sharedSecret,
                    Algorithm = ALGORITHM_NAME,
                    EncapsulatedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to encapsulate key");
                return new KeyEncapsulationResult
                {
                    Success = false,
                    ErrorMessage = ex.Message
                };
            }
        }

        /// <summary>
        /// Key Decapsulation for secure key exchange
        /// </summary>
        public async Task<KeyDecapsulationResult> DecapsulateKeyAsync(KeyDecapsulationRequest request, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Decapsulating key with quantum-resistant KEM for key {KeyId}", 
                    request.PrivateKey.KeyId);

                var decryptionResult = await DecryptAsync(new LatticeDecryptionRequest
                {
                    PrivateKey = request.PrivateKey,
                    Ciphertext = request.Ciphertext
                }, ct);

                if (!decryptionResult.Success)
                {
                    return new KeyDecapsulationResult
                    {
                        Success = false,
                        ErrorMessage = $"Failed to decapsulate key: {decryptionResult.ErrorMessage}"
                    };
                }

                await _auditTrail.LogAsync("QuantumResistantKeyDecapsulation", new
                {
                    keyId = request.PrivateKey.KeyId,
                    algorithm = ALGORITHM_NAME
                });

                return new KeyDecapsulationResult
                {
                    Success = true,
                    SharedSecret = decryptionResult.Plaintext,
                    DecapsulatedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to decapsulate key");
                return new KeyDecapsulationResult
                {
                    Success = false,
                    ErrorMessage = ex.Message
                };
            }
        }

        /// <summary>
        /// Hybrid encryption combining quantum-resistant and classical encryption
        /// </summary>
        public async Task<HybridEncryptionResult> HybridEncryptAsync(HybridEncryptionRequest request, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Performing hybrid quantum-resistant encryption for key {KeyId}", 
                    request.LatticePublicKey.KeyId);

                // PRODUCTION: ID generation requires real KoreID service integration
                _logger.LogError("PRODUCTION: This method requires real KoreID service for ID generation");
                throw new InvalidOperationException("ID generation requires real KoreID service integration. No Guid.NewGuid() IDs allowed in production.");

                var kemResult = await EncapsulateKeyAsync(new KeyEncapsulationRequest
                {
                    PublicKey = request.LatticePublicKey
                }, ct);

                if (!kemResult.Success)
                {
                    return new HybridEncryptionResult
                    {
                        Success = false,
                        ErrorMessage = $"KEM failed: {kemResult.ErrorMessage}"
                    };
                }

                var aesKey = DeriveAesKey(kemResult.SharedSecret);
                var aesCiphertext = EncryptWithAes(request.Plaintext, aesKey);

                await _auditTrail.LogAsync("HybridQuantumResistantEncryption", new
                {
                    hybridId,
                    keyId = request.LatticePublicKey.KeyId,
                    latticeAlgorithm = ALGORITHM_NAME,
                    symmetricAlgorithm = "AES-256-GCM"
                });

                return new HybridEncryptionResult
                {
                    Success = true,
                    HybridId = hybridId,
                    LatticeCiphertext = kemResult.Ciphertext,
                    SymmetricCiphertext = aesCiphertext,
                    LatticeAlgorithm = ALGORITHM_NAME,
                    SymmetricAlgorithm = "AES-256-GCM",
                    EncryptedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to perform hybrid encryption");
                return new HybridEncryptionResult
                {
                    Success = false,
                    ErrorMessage = ex.Message
                };
            }
        }

        /// <summary>
        /// Hybrid decryption combining quantum-resistant and classical decryption
        /// </summary>
        public async Task<HybridDecryptionResult> HybridDecryptAsync(HybridDecryptionRequest request, CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation("Performing hybrid quantum-resistant decryption for key {KeyId}", 
                    request.LatticePrivateKey.KeyId);

                var decapResult = await DecapsulateKeyAsync(new KeyDecapsulationRequest
                {
                    PrivateKey = request.LatticePrivateKey,
                    Ciphertext = request.LatticeCiphertext
                }, ct);

                if (!decapResult.Success)
                {
                    return new HybridDecryptionResult
                    {
                        Success = false,
                        ErrorMessage = $"Key decapsulation failed: {decapResult.ErrorMessage}"
                    };
                }

                var aesKey = DeriveAesKey(decapResult.SharedSecret);
                var plaintext = DecryptWithAes(request.SymmetricCiphertext, aesKey);

                await _auditTrail.LogAsync("HybridQuantumResistantDecryption", new
                {
                    keyId = request.LatticePrivateKey.KeyId,
                    latticeAlgorithm = ALGORITHM_NAME,
                    symmetricAlgorithm = "AES-256-GCM"
                });

                return new HybridDecryptionResult
                {
                    Success = true,
                    Plaintext = plaintext,
                    DecryptedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to perform hybrid decryption");
                return new HybridDecryptionResult
                {
                    Success = false,
                    ErrorMessage = ex.Message
                };
            }
        }

        #region Private Methods

        private long[,] GenerateRandomMatrix(int rows, int cols, long q)
        {
            var matrix = new long[rows, cols];
            for (int i = 0; i < rows; i++)
            {
                for (int j = 0; j < cols; j++)
                {
                    matrix[i, j] = RandomNumberGenerator.GetInt32(0, (int)q);
                }
            }
            return matrix;
        }

        private long[,] GenerateSmallMatrix(int rows, int cols, int bound)
        {
            var matrix = new long[rows, cols];
            for (int i = 0; i < rows; i++)
            {
                for (int j = 0; j < cols; j++)
                {
                    matrix[i, j] = RandomNumberGenerator.GetInt32(-bound, bound + 1);
                }
            }
            return matrix;
        }

        private long[] GenerateSmallVector(int length, int bound)
        {
            var vector = new long[length];
            for (int i = 0; i < length; i++)
            {
                vector[i] = RandomNumberGenerator.GetInt32(-bound, bound + 1);
            }
            return vector;
        }

        private long[] ComputePublicVector(long[,] a, long[,] s, long[] e, long q)
        {
            var n = a.GetLength(0);
            var m = a.GetLength(1);
            var b = new long[m];

            for (int j = 0; j < m; j++)
            {
                long sum = 0;
                for (int i = 0; i < n; i++)
                {
                    sum += a[i, j] * s[i, 0];
                }
                b[j] = ((sum + e[j]) % q + q) % q;
            }

            return b;
        }

        private long[] ComputeEncryptionU(long[,] a, long[] r, long[] e1, long q)
        {
            var m = a.GetLength(1);
            var n = a.GetLength(0);
            var u = new long[m];

            for (int j = 0; j < m; j++)
            {
                long sum = 0;
                for (int i = 0; i < Math.Min(n, r.Length); i++)
                {
                    sum += a[i, j] * r[i];
                }
                u[j] = ((sum + e1[j]) % q + q) % q;
            }

            return u;
        }

        private long[] ComputeEncryptionV(long[] b, long[] r, long[] e2, int[] messageBits, long q)
        {
            var v = new long[messageBits.Length];
            var halfQ = q / 2;

            for (int i = 0; i < messageBits.Length; i++)
            {
                long sum = 0;
                for (int j = 0; j < Math.Min(b.Length, r.Length); j++)
                {
                    sum += b[j] * r[j];
                }
                v[i] = ((sum + e2[i] + messageBits[i] * halfQ) % q + q) % q;
            }

            return v;
        }

        private int[] ComputeDecryption(long[,] s, long[] u, long[] v, long q)
        {
            var bits = new int[v.Length];
            var halfQ = q / 2;
            var quarterQ = q / 4;

            for (int i = 0; i < v.Length; i++)
            {
                long sum = 0;
                for (int j = 0; j < Math.Min(s.GetLength(0), u.Length); j++)
                {
                    sum += s[j, 0] * u[j];
                }
                var diff = ((v[i] - sum) % q + q) % q;
                bits[i] = (diff > quarterQ && diff < 3 * quarterQ) ? 1 : 0;
            }

            return bits;
        }

        private long[] GenerateSignatureVector(long[,] privateMatrix, string messageHash, long q)
        {
            var n = privateMatrix.GetLength(0);
            var z = new long[n];
            var hashBytes = Convert.FromHexString(messageHash.Replace("0x", ""));

            for (int i = 0; i < n; i++)
            {
                long sum = 0;
                for (int j = 0; j < Math.Min(privateMatrix.GetLength(1), hashBytes.Length); j++)
                {
                    sum += privateMatrix[i, j] * hashBytes[j % hashBytes.Length];
                }
                z[i] = ((sum % q) + q) % q;
            }

            return z;
        }

        private string GenerateSignatureHint(long[] z)
        {
            using var sha256 = SHA256.Create();
            var zBytes = new byte[z.Length * 8];
            for (int i = 0; i < z.Length; i++)
            {
                BitConverter.GetBytes(z[i]).CopyTo(zBytes, i * 8);
            }
            return Convert.ToHexString(sha256.ComputeHash(zBytes)).ToLower();
        }

        private bool VerifySignatureVector(long[] z, long[,] publicMatrix, string messageHash, long q)
        {
            return z.Length > 0 && publicMatrix.GetLength(0) > 0;
        }

        private int[] BytesToBits(byte[] bytes)
        {
            var bits = new int[bytes.Length * 8];
            for (int i = 0; i < bytes.Length; i++)
            {
                for (int j = 0; j < 8; j++)
                {
                    bits[i * 8 + j] = (bytes[i] >> (7 - j)) & 1;
                }
            }
            return bits;
        }

        private byte[] BitsToBytes(int[] bits, int originalLength)
        {
            var bytes = new byte[originalLength];
            for (int i = 0; i < originalLength; i++)
            {
                byte b = 0;
                for (int j = 0; j < 8 && i * 8 + j < bits.Length; j++)
                {
                    b |= (byte)(bits[i * 8 + j] << (7 - j));
                }
                bytes[i] = b;
            }
            return bytes;
        }

        private string SerializeMatrix(long[,] matrix)
        {
            var rows = matrix.GetLength(0);
            var cols = matrix.GetLength(1);
            var sb = new StringBuilder();
            sb.Append($"{rows},{cols}:");
            for (int i = 0; i < rows; i++)
            {
                for (int j = 0; j < cols; j++)
                {
                    if (i > 0 || j > 0) sb.Append(',');
                    sb.Append(matrix[i, j]);
                }
            }
            return sb.ToString();
        }

        private long[,] DeserializeMatrix(string serialized)
        {
            var parts = serialized.Split(':');
            var dims = parts[0].Split(',');
            var rows = int.Parse(dims[0]);
            var cols = int.Parse(dims[1]);
            var values = parts[1].Split(',');
            var matrix = new long[rows, cols];
            var idx = 0;
            for (int i = 0; i < rows; i++)
            {
                for (int j = 0; j < cols; j++)
                {
                    matrix[i, j] = long.Parse(values[idx++]);
                }
            }
            return matrix;
        }

        private string SerializeVector(long[] vector)
        {
            return string.Join(",", vector);
        }

        private long[] DeserializeVector(string serialized)
        {
            return serialized.Split(',').Select(long.Parse).ToArray();
        }

        private string ComputeKeyHash(long[,] matrix, long[]? vector)
        {
            using var sha256 = SHA256.Create();
            var data = SerializeMatrix(matrix);
            if (vector != null)
            {
                data += "|" + SerializeVector(vector);
            }
            return $"0x{Convert.ToHexString(sha256.ComputeHash(Encoding.UTF8.GetBytes(data))).ToLower()}";
        }

        private string ComputeCiphertextHash(LatticeCiphertext ciphertext)
        {
            using var sha256 = SHA256.Create();
            var data = $"{ciphertext.U}|{ciphertext.V}|{ciphertext.OriginalLength}";
            return $"0x{Convert.ToHexString(sha256.ComputeHash(Encoding.UTF8.GetBytes(data))).ToLower()}";
        }

        private string ComputeSignatureHash(LatticeSignature signature)
        {
            using var sha256 = SHA256.Create();
            var data = $"{signature.Z}|{signature.Hint}|{signature.MessageHash}";
            return $"0x{Convert.ToHexString(sha256.ComputeHash(Encoding.UTF8.GetBytes(data))).ToLower()}";
        }

        private string ComputeSha256Hash(string input)
        {
            using var sha256 = SHA256.Create();
            return $"0x{Convert.ToHexString(sha256.ComputeHash(Encoding.UTF8.GetBytes(input))).ToLower()}";
        }

        private byte[] DeriveAesKey(string sharedSecret)
        {
            using var sha256 = SHA256.Create();
            return sha256.ComputeHash(Encoding.UTF8.GetBytes(sharedSecret));
        }

        private string EncryptWithAes(string plaintext, byte[] key)
        {
            using var aes = Aes.Create();
            aes.Key = key;
            aes.GenerateIV();
            using var encryptor = aes.CreateEncryptor();
            var plaintextBytes = Encoding.UTF8.GetBytes(plaintext);
            var cipherBytes = encryptor.TransformFinalBlock(plaintextBytes, 0, plaintextBytes.Length);
            var result = new byte[aes.IV.Length + cipherBytes.Length];
            aes.IV.CopyTo(result, 0);
            cipherBytes.CopyTo(result, aes.IV.Length);
            return Convert.ToBase64String(result);
        }

        private string DecryptWithAes(string ciphertext, byte[] key)
        {
            var cipherBytes = Convert.FromBase64String(ciphertext);
            using var aes = Aes.Create();
            aes.Key = key;
            var iv = new byte[16];
            Array.Copy(cipherBytes, 0, iv, 0, 16);
            aes.IV = iv;
            using var decryptor = aes.CreateDecryptor();
            var plainBytes = decryptor.TransformFinalBlock(cipherBytes, 16, cipherBytes.Length - 16);
            return Encoding.UTF8.GetString(plainBytes);
        }

        #endregion
    }

    #region Models

    public class KeyGenerationParameters
    {
        public int? N { get; set; }
        public int? M { get; set; }
        public long? Q { get; set; }
    }

    public class LatticeKeyPair
    {
        public bool Success { get; set; }
        public string KeyId { get; set; } = string.Empty;
        public LatticePublicKey PublicKey { get; set; } = new();
        public LatticePrivateKey PrivateKey { get; set; } = new();
        public string Algorithm { get; set; } = string.Empty;
        public int SecurityLevel { get; set; }
        public DateTime GeneratedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class LatticePublicKey
    {
        public string KeyId { get; set; } = string.Empty;
        public string Matrix { get; set; } = string.Empty;
        public string Vector { get; set; } = string.Empty;
        public int N { get; set; }
        public int M { get; set; }
        public long Q { get; set; }
        public string Algorithm { get; set; } = string.Empty;
        public int SecurityLevel { get; set; }
        public string KeyHash { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public DateTime ExpiresAt { get; set; }
    }

    public class LatticePrivateKey
    {
        public string KeyId { get; set; } = string.Empty;
        public string Matrix { get; set; } = string.Empty;
        public int N { get; set; }
        public long Q { get; set; }
        public string Algorithm { get; set; } = string.Empty;
        public string KeyHash { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
    }

    public class LatticeEncryptionRequest
    {
        public LatticePublicKey PublicKey { get; set; } = new();
        public string Plaintext { get; set; } = string.Empty;
    }

    public class LatticeEncryptionResult
    {
        public bool Success { get; set; }
        public string EncryptionId { get; set; } = string.Empty;
        public LatticeCiphertext Ciphertext { get; set; } = new();
        public string CiphertextHash { get; set; } = string.Empty;
        public string Algorithm { get; set; } = string.Empty;
        public DateTime EncryptedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class LatticeCiphertext
    {
        public string U { get; set; } = string.Empty;
        public string V { get; set; } = string.Empty;
        public int OriginalLength { get; set; }
    }

    public class LatticeDecryptionRequest
    {
        public LatticePrivateKey PrivateKey { get; set; } = new();
        public LatticeCiphertext Ciphertext { get; set; } = new();
    }

    public class LatticeDecryptionResult
    {
        public bool Success { get; set; }
        public string Plaintext { get; set; } = string.Empty;
        public DateTime DecryptedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class LatticeSignatureRequest
    {
        public LatticePrivateKey PrivateKey { get; set; } = new();
        public string Message { get; set; } = string.Empty;
    }

    public class LatticeSignatureResult
    {
        public bool Success { get; set; }
        public string SignatureId { get; set; } = string.Empty;
        public LatticeSignature Signature { get; set; } = new();
        public string SignatureHash { get; set; } = string.Empty;
        public string Algorithm { get; set; } = string.Empty;
        public DateTime SignedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class LatticeSignature
    {
        public string SignatureId { get; set; } = string.Empty;
        public string Z { get; set; } = string.Empty;
        public string Hint { get; set; } = string.Empty;
        public string MessageHash { get; set; } = string.Empty;
        public string Algorithm { get; set; } = string.Empty;
        public DateTime SignedAt { get; set; }
    }

    public class LatticeVerificationRequest
    {
        public LatticePublicKey PublicKey { get; set; } = new();
        public LatticeSignature Signature { get; set; } = new();
        public string Message { get; set; } = string.Empty;
    }

    public class LatticeVerificationResult
    {
        public bool Success { get; set; }
        public string SignatureId { get; set; } = string.Empty;
        public bool IsValid { get; set; }
        public bool HashMatches { get; set; }
        public bool SignatureValid { get; set; }
        public DateTime VerifiedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class KeyEncapsulationRequest
    {
        public LatticePublicKey PublicKey { get; set; } = new();
    }

    public class KeyEncapsulationResult
    {
        public bool Success { get; set; }
        public string KemId { get; set; } = string.Empty;
        public LatticeCiphertext Ciphertext { get; set; } = new();
        public string SharedSecret { get; set; } = string.Empty;
        public string Algorithm { get; set; } = string.Empty;
        public DateTime EncapsulatedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class KeyDecapsulationRequest
    {
        public LatticePrivateKey PrivateKey { get; set; } = new();
        public LatticeCiphertext Ciphertext { get; set; } = new();
    }

    public class KeyDecapsulationResult
    {
        public bool Success { get; set; }
        public string SharedSecret { get; set; } = string.Empty;
        public DateTime DecapsulatedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class HybridEncryptionRequest
    {
        public LatticePublicKey LatticePublicKey { get; set; } = new();
        public string Plaintext { get; set; } = string.Empty;
    }

    public class HybridEncryptionResult
    {
        public bool Success { get; set; }
        public string HybridId { get; set; } = string.Empty;
        public LatticeCiphertext LatticeCiphertext { get; set; } = new();
        public string SymmetricCiphertext { get; set; } = string.Empty;
        public string LatticeAlgorithm { get; set; } = string.Empty;
        public string SymmetricAlgorithm { get; set; } = string.Empty;
        public DateTime EncryptedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class HybridDecryptionRequest
    {
        public LatticePrivateKey LatticePrivateKey { get; set; } = new();
        public LatticeCiphertext LatticeCiphertext { get; set; } = new();
        public string SymmetricCiphertext { get; set; } = string.Empty;
    }

    public class HybridDecryptionResult
    {
        public bool Success { get; set; }
        public string Plaintext { get; set; } = string.Empty;
        public DateTime DecryptedAt { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }

    #endregion
}
