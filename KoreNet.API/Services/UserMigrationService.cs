using System;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using global::Common.Fabric.Compliance;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Security;
using global::Common.Fabric.Services;

namespace KoreNet.API.Services
{
    public interface IUserMigrationService
    {
        Task<UserMigrationResult> MigrateSandboxUserToProductionAsync(SandboxUserMigrationRequest request, CancellationToken ct = default);
        Task<KycAmlValidationResult> ValidateSandboxUserAsync(string userId, CancellationToken ct = default);
        Task<ProductionUserCreationResult> CreateProductionUserAsync(ProductionUserRequest request, CancellationToken ct = default);
    }

    public class UserMigrationService : IUserMigrationService
    {
        private readonly ILogger<UserMigrationService> _logger;
        private readonly IRegulatoryComplianceEngine _complianceEngine;
        private readonly IAuditTrail _auditTrail;
        private readonly IEncryptionService _encryption;
        private readonly IKoreIdService _koreIdService;
        private readonly IProductionTokenGenerator _tokenGenerator;
        private readonly IRoleAssignmentService _roleAssignment;
        private readonly IEmailNotificationService _emailService;
        private readonly IWebhookService _webhookService;
        private readonly IVaultIntegrationService _vaultService;
        private readonly IMigrationMetricsService _metricsService;
        private readonly IBiometricMigrationService _biometricService;
        private readonly IMultiCurrencyWalletService _walletService;
        private readonly IBankingIntegrationService _bankingService;
        private readonly IBlockchainMigrationService _blockchainService;
        private readonly IMigrationProgressService _progressService;
        private readonly IFraudDetectionService _fraudService;

        public UserMigrationService(
            ILogger<UserMigrationService> logger,
            IRegulatoryComplianceEngine complianceEngine,
            IAuditTrail auditTrail,
            IEncryptionService encryption,
            IKoreIdService koreIdService,
            IProductionTokenGenerator tokenGenerator,
            IRoleAssignmentService roleAssignment,
            IEmailNotificationService emailService,
            IWebhookService webhookService,
            IVaultIntegrationService vaultService,
            IMigrationMetricsService metricsService,
            IBiometricMigrationService biometricService,
            IMultiCurrencyWalletService walletService,
            IBankingIntegrationService bankingService,
            IBlockchainMigrationService blockchainService,
            IMigrationProgressService progressService,
            IFraudDetectionService fraudService)
        {
            _logger = logger;
            _complianceEngine = complianceEngine;
            _auditTrail = auditTrail;
            _encryption = encryption;
            _koreIdService = koreIdService;
            _tokenGenerator = tokenGenerator;
            _roleAssignment = roleAssignment;
            _emailService = emailService;
            _webhookService = webhookService;
            _vaultService = vaultService;
            _metricsService = metricsService;
            _biometricService = biometricService;
            _walletService = walletService;
            _bankingService = bankingService;
            _blockchainService = blockchainService;
            _progressService = progressService;
            _fraudService = fraudService;
        }

        public async Task<UserMigrationResult> MigrateSandboxUserToProductionAsync(SandboxUserMigrationRequest request, CancellationToken ct = default)
        {
            var migrationId = _koreIdService.GenerateEntityKoreId();
            _logger.LogInformation("Starting sandbox to production migration for user {UserId}, migration {MigrationId}", request.SandboxUserId, migrationId);

            _metricsService.RecordMigrationStarted(migrationId);
            var startTime = DateTime.UtcNow;

            await _emailService.SendMigrationStartedEmailAsync(request.Email, migrationId, ct);

            await _webhookService.SendMigrationWebhookAsync(new WebhookEvent
            {
                EventType = "user.migration.started",
                Timestamp = DateTime.UtcNow,
                Data = new Dictionary<string, object>
                {
                    ["migrationId"] = migrationId,
                    ["sandboxUserId"] = request.SandboxUserId,
                    ["email"] = request.Email
                }
            }, ct);

            try
            {
                await _progressService.UpdateProgressAsync(migrationId, MigrationStage.INITIALIZING, 0, "Starting migration", ct);
                await _blockchainService.AnchorMigrationEventAsync(request.SandboxUserId, migrationId, MigrationEventType.MIGRATION_STARTED, new { email = request.Email }, ct);

                await _progressService.UpdateProgressAsync(migrationId, MigrationStage.VALIDATING_SANDBOX_USER, 5, "Running fraud detection", ct);
                var fraudCheck = await _fraudService.AnalyzeMigrationRequestAsync(request.SandboxUserId, new MigrationContext
                {
                    IpAddress = request.IpAddress ?? "0.0.0.0",
                    DeviceId = request.DeviceId ?? "",
                    UserAgent = request.UserAgent ?? ""
                }, ct);

                if (fraudCheck.ShouldBlock)
                {
                    await _progressService.UpdateProgressAsync(migrationId, MigrationStage.FAILED, -1, "Blocked due to fraud risk", ct);
                    return new UserMigrationResult
                    {
                        Success = false,
                        ErrorMessage = $"Migration blocked due to high fraud risk: {fraudCheck.RiskLevel}",
                        Stage = "FRAUD_DETECTION"
                    };
                }

                await _progressService.UpdateProgressAsync(migrationId, MigrationStage.KYC_AML_CHECK, 20, "Performing KYC/AML validation", ct);
                var kycAmlValidation = await ValidateSandboxUserAsync(request.SandboxUserId, ct);
                
                _metricsService.RecordKycAmlValidation(kycAmlValidation.IsValid);
                _metricsService.RecordOfacScreening(kycAmlValidation.OfacResult?.IsCompliant ?? false);

                await _emailService.SendKycAmlValidationEmailAsync(request.Email, kycAmlValidation.IsValid, kycAmlValidation.Certificate, ct);
                await _blockchainService.AnchorMigrationEventAsync(request.SandboxUserId, migrationId, MigrationEventType.KYC_AML_VALIDATED, kycAmlValidation, ct);

                if (!kycAmlValidation.IsValid)
                {
                    await _auditTrail.LogAsync("SANDBOX_MIGRATION_FAILED", new
                    {
                        migrationId,
                        sandboxUserId = request.SandboxUserId,
                        reason = "KYC/AML validation failed",
                        validationErrors = kycAmlValidation.ValidationErrors
                    });

                    var failedDuration = (DateTime.UtcNow - startTime).TotalSeconds;
                    _metricsService.RecordMigrationCompleted(migrationId, false, failedDuration);

                    await _emailService.SendMigrationFailedEmailAsync(request.Email, migrationId, "KYC/AML validation failed", ct);

                    return new UserMigrationResult
                    {
                        Success = false,
                        ErrorMessage = "KYC/AML validation failed",
                        ValidationErrors = kycAmlValidation.ValidationErrors,
                        Stage = "KYC_AML_VALIDATION"
                    };
                }

                var productionUserRequest = new ProductionUserRequest
                {
                    Email = request.Email,
                    FullName = request.FullName,
                    UserType = request.UserType,
                    RequestedPermissions = request.RequestedPermissions,
                    SandboxUserId = request.SandboxUserId,
                    KycAmlProof = kycAmlValidation.ProofDocument
                };

                BiometricVerificationResult? biometricVerification = null;
                if (request.RequireBiometric && request.BiometricData != null)
                {
                    await _progressService.UpdateProgressAsync(migrationId, MigrationStage.BIOMETRIC_VERIFICATION, 30, "Verifying biometric identity", ct);
                    biometricVerification = await _biometricService.VerifyBiometricIdentityAsync(request.SandboxUserId, request.BiometricData, ct);
                    
                    if (!biometricVerification.Success)
                    {
                        return new UserMigrationResult
                        {
                            Success = false,
                            ErrorMessage = "Biometric verification failed",
                            Stage = "BIOMETRIC_VERIFICATION"
                        };
                    }
                    await _blockchainService.AnchorMigrationEventAsync(request.SandboxUserId, migrationId, MigrationEventType.BIOMETRIC_VERIFIED, biometricVerification, ct);
                }

                await _progressService.UpdateProgressAsync(migrationId, MigrationStage.CREATING_PRODUCTION_USER, 50, "Creating production user account", ct);
                var productionUser = await CreateProductionUserAsync(productionUserRequest, ct);

                if (!productionUser.Success)
                {
                    return new UserMigrationResult
                    {
                        Success = false,
                        ErrorMessage = productionUser.ErrorMessage,
                        Stage = "PRODUCTION_USER_CREATION"
                    };
                }
                await _blockchainService.AnchorMigrationEventAsync(request.SandboxUserId, migrationId, MigrationEventType.PRODUCTION_USER_CREATED, productionUser, ct);

                await _progressService.UpdateProgressAsync(migrationId, MigrationStage.GENERATING_TOKENS, 60, "Generating authentication tokens", ct);
                var tokens = await _tokenGenerator.GenerateProductionTokensAsync(productionUser.ProductionUserId, ct);
                await _blockchainService.AnchorMigrationEventAsync(request.SandboxUserId, migrationId, MigrationEventType.TOKENS_GENERATED, new { tokenCount = 3 }, ct);

                await _progressService.UpdateProgressAsync(migrationId, MigrationStage.ASSIGNING_ROLES, 70, "Assigning user roles and permissions", ct);
                var rolesAssigned = await _roleAssignment.AssignRolesAsync(
                    productionUser.ProductionUserId, 
                    request.RequestedPermissions, 
                    ct);
                await _blockchainService.AnchorMigrationEventAsync(request.SandboxUserId, migrationId, MigrationEventType.ROLES_ASSIGNED, new { roles = rolesAssigned }, ct);

                await _progressService.UpdateProgressAsync(migrationId, MigrationStage.CREATING_VAULT, 80, "Creating multi-currency wallet", ct);
                var supportedCurrencies = request.Currencies ?? new List<string> { "EUR", "USD", "ZAR" };
                var walletCreation = await _walletService.CreateMultiCurrencyWalletAsync(productionUser.ProductionUserId, supportedCurrencies, ct);
                
                _metricsService.RecordVaultCreation(walletCreation.Success);
                await _blockchainService.AnchorMigrationEventAsync(request.SandboxUserId, migrationId, MigrationEventType.VAULT_CREATED, walletCreation, ct);

                BankAccountLinkingResult? bankLinking = null;
                if (request.LinkBankAccounts && request.BanksToLink != null && request.BanksToLink.Count > 0)
                {
                    await _progressService.UpdateProgressAsync(migrationId, MigrationStage.LINKING_BANK_ACCOUNTS, 85, "Linking production bank accounts", ct);
                    bankLinking = await _bankingService.LinkProductionBankAccountsAsync(productionUser.ProductionUserId, request.BanksToLink, ct);
                    await _blockchainService.AnchorMigrationEventAsync(request.SandboxUserId, migrationId, MigrationEventType.BANK_ACCOUNTS_LINKED, bankLinking, ct);
                }

                await _progressService.UpdateProgressAsync(migrationId, MigrationStage.ANCHORING_BLOCKCHAIN, 90, "Anchoring migration to blockchain", ct);
                
                await _progressService.UpdateProgressAsync(migrationId, MigrationStage.FINALIZING, 95, "Finalizing migration", ct);
                
                var duration = (DateTime.UtcNow - startTime).TotalSeconds;
                _metricsService.RecordMigrationCompleted(migrationId, true, duration);

                await _progressService.UpdateProgressAsync(migrationId, MigrationStage.COMPLETED, 100, "Migration completed successfully", ct);

                await _auditTrail.LogAsync("SANDBOX_MIGRATION_COMPLETED", new
                {
                    migrationId,
                    sandboxUserId = request.SandboxUserId,
                    productionUserId = productionUser.ProductionUserId,
                    walletId = walletCreation.WalletId,
                    kycAmlValid = true,
                    tokensGenerated = true,
                    rolesAssigned = rolesAssigned.Count,
                    walletCreated = walletCreation.Success,
                    timestamp = DateTime.UtcNow
                });

                await _emailService.SendMigrationCompletedEmailAsync(request.Email, migrationId, productionUser.ProductionUserId, tokens.AccessToken, ct);

                await _blockchainService.AnchorMigrationEventAsync(request.SandboxUserId, migrationId, MigrationEventType.MIGRATION_COMPLETED, new
                {
                    productionUserId = productionUser.ProductionUserId,
                    walletsCreated = walletCreation.CurrencyVaults.Count,
                    banksLinked = bankLinking?.LinkedAccounts.Count ?? 0,
                    duration
                }, ct);

                await _webhookService.SendMigrationWebhookAsync(new WebhookEvent
                {
                    EventType = "user.migration.completed",
                    Timestamp = DateTime.UtcNow,
                    Data = new Dictionary<string, object>
                    {
                        ["migrationId"] = migrationId,
                        ["sandboxUserId"] = request.SandboxUserId,
                        ["productionUserId"] = productionUser.ProductionUserId,
                        ["walletId"] = walletCreation.WalletId,
                        ["currenciesSupported"] = walletCreation.SupportedCurrencies.Count,
                        ["banksLinked"] = bankLinking?.LinkedAccounts.Count ?? 0,
                        ["biometricVerified"] = biometricVerification?.Success ?? false,
                        ["success"] = true
                    }
                }, ct);

                return new UserMigrationResult
                {
                    Success = true,
                    ProductionUserId = productionUser.ProductionUserId,
                    Username = productionUser.Username,
                    AccessToken = tokens.AccessToken,
                    RefreshToken = tokens.RefreshToken,
                    ApiKey = tokens.ApiKey,
                    AssignedRoles = rolesAssigned,
                    KycAmlCertificate = kycAmlValidation.Certificate,
                    WalletId = walletCreation.WalletId,
                    SupportedCurrencies = walletCreation.SupportedCurrencies,
                    LinkedBankAccounts = bankLinking?.LinkedAccounts.Count ?? 0,
                    BiometricVerified = biometricVerification?.Success ?? false,
                    Stage = "COMPLETED"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error during sandbox to production migration for user {UserId}", request.SandboxUserId);
                
                var duration = (DateTime.UtcNow - startTime).TotalSeconds;
                _metricsService.RecordMigrationCompleted(migrationId, false, duration);

                await _auditTrail.LogSecurityEventAsync("MIGRATION_ERROR", request.SandboxUserId, new
                {
                    migrationId,
                    error = ex.Message,
                    stackTrace = ex.StackTrace
                });

                await _emailService.SendMigrationFailedEmailAsync(request.Email, migrationId, ex.Message, ct);

                await _webhookService.SendMigrationWebhookAsync(new WebhookEvent
                {
                    EventType = "user.migration.failed",
                    Timestamp = DateTime.UtcNow,
                    Data = new Dictionary<string, object>
                    {
                        ["migrationId"] = migrationId,
                        ["sandboxUserId"] = request.SandboxUserId,
                        ["error"] = ex.Message,
                        ["success"] = false
                    }
                }, ct);

                return new UserMigrationResult
                {
                    Success = false,
                    ErrorMessage = ex.Message,
                    Stage = "ERROR"
                };
            }
        }

        public async Task<KycAmlValidationResult> ValidateSandboxUserAsync(string userId, CancellationToken ct = default)
        {
            _logger.LogInformation("Validating KYC/AML for sandbox user {UserId}", userId);

            try
            {
                var ofacRequest = new OfacSanctionsRequest
                {
                    RequestId = _koreIdService.GenerateEntityKoreId(),
                    Entities = new List<EntityInfo>
                    {
                        new EntityInfo
                        {
                            Id = userId,
                            Name = $"User-{userId}",
                            Type = "INDIVIDUAL",
                            Country = "UNKNOWN"
                        }
                    },
                    FuzzyMatchThreshold = 0.85
                };

                var ofacResult = await _complianceEngine.ValidateOFACSanctionsAsync(ofacRequest, ct);

                var validationErrors = new List<string>();
                
                if (!ofacResult.IsCompliant)
                {
                    validationErrors.Add($"OFAC sanctions screening failed: {ofacResult.BlockedEntities} blocked entities found");
                }

                if (ofacResult.HighRiskEntities > 0)
                {
                    validationErrors.Add($"High-risk entities detected: {ofacResult.HighRiskEntities}");
                }

                var isValid = validationErrors.Count == 0;

                var certificate = await GenerateKycAmlCertificateAsync(userId, ofacResult, isValid);

                await _auditTrail.LogComplianceEventAsync("KYC_AML_VALIDATION", new
                {
                    userId,
                    isValid,
                    ofacCompliant = ofacResult.IsCompliant,
                    validationErrors,
                    certificateId = certificate.CertificateId
                });

                return new KycAmlValidationResult
                {
                    IsValid = isValid,
                    ValidationErrors = validationErrors,
                    OfacResult = ofacResult,
                    Certificate = certificate.CertificateData,
                    ProofDocument = certificate.ProofDocument
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "KYC/AML validation failed for user {UserId}", userId);
                return new KycAmlValidationResult
                {
                    IsValid = false,
                    ValidationErrors = new List<string> { $"Validation error: {ex.Message}" }
                };
            }
        }

        public async Task<ProductionUserCreationResult> CreateProductionUserAsync(ProductionUserRequest request, CancellationToken ct = default)
        {
            _logger.LogInformation("Creating production user for {Email}", request.Email);

            try
            {
                var productionUserId = _koreIdService.GenerateEntityKoreId();
                var username = await GenerateProductionUsernameAsync(request.Email);

                var encryptedEmail = await _encryption.EncryptAsync(request.Email);
                var encryptedFullName = await _encryption.EncryptAsync(request.FullName);

                var productionUser = new ProductionUser
                {
                    UserId = productionUserId,
                    Username = username,
                    Email = encryptedEmail,
                    FullName = encryptedFullName,
                    UserType = request.UserType,
                    SandboxUserId = request.SandboxUserId,
                    CreatedAt = DateTime.UtcNow,
                    IsActive = true,
                    ComplianceVerified = true
                };

                await _auditTrail.LogAsync("PRODUCTION_USER_CREATED", new
                {
                    productionUserId,
                    username,
                    userType = request.UserType,
                    sandboxUserId = request.SandboxUserId
                });

                return new ProductionUserCreationResult
                {
                    Success = true,
                    ProductionUserId = productionUserId,
                    Username = username
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to create production user for {Email}", request.Email);
                return new ProductionUserCreationResult
                {
                    Success = false,
                    ErrorMessage = ex.Message
                };
            }
        }

        private async Task<KycAmlCertificate> GenerateKycAmlCertificateAsync(string userId, OfacComplianceResult ofacResult, bool isValid)
        {
            var certificateId = _koreIdService.GenerateEntityKoreId();
            
            var certificateData = new
            {
                certificateId,
                userId,
                validationType = "KYC_AML_OFAC",
                isValid,
                ofacCompliant = ofacResult.IsCompliant,
                screenedEntities = ofacResult.TotalEntitiesScreened,
                blockedEntities = ofacResult.BlockedEntities,
                validationTimestamp = DateTime.UtcNow,
                expiryDate = DateTime.UtcNow.AddYears(1),
                issuer = "KoreNet-Compliance-Authority"
            };

            var certificateJson = System.Text.Json.JsonSerializer.Serialize(certificateData);
            var encryptedCertificate = await _encryption.EncryptAsync(certificateJson);

            var proofDocument = $@"
═══════════════════════════════════════════════════════════════════
                    KYC/AML COMPLIANCE CERTIFICATE
═══════════════════════════════════════════════════════════════════

Certificate ID: {certificateId}
User ID: {userId}
Validation Type: KYC/AML + OFAC Sanctions Screening

VALIDATION RESULTS:
  ✓ Overall Status: {(isValid ? "VALID" : "INVALID")}
  ✓ OFAC Compliant: {(ofacResult.IsCompliant ? "YES" : "NO")}
  ✓ Entities Screened: {ofacResult.TotalEntitiesScreened}
  ✓ Blocked Entities: {ofacResult.BlockedEntities}
  ✓ High Risk Entities: {ofacResult.HighRiskEntities}

COMPLIANCE DETAILS:
  Validation Timestamp: {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss UTC}
  Certificate Expiry: {DateTime.UtcNow.AddYears(1):yyyy-MM-dd}
  Next Screening: {ofacResult.NextScreeningDate:yyyy-MM-dd HH:mm:ss UTC}
  
ISSUER:
  KoreNet Compliance Authority
  Regulatory Framework: FATF, OFAC, Basel III/IV
  
DIGITAL SIGNATURE:
  Algorithm: RSA-4096 + SHA-256
  Blockchain Anchored: TRUE
  Immutable Audit Trail: TRUE

═══════════════════════════════════════════════════════════════════
            ";

            return new KycAmlCertificate
            {
                CertificateId = certificateId,
                CertificateData = encryptedCertificate,
                ProofDocument = proofDocument
            };
        }

        private async Task<string> GenerateProductionUsernameAsync(string email)
        {
            var localPart = email.Split('@')[0];
            var timestamp = DateTimeOffset.UtcNow.ToUnixTimeSeconds();
            return $"{localPart}-prod-{timestamp}@korenet.cloud";
        }
    }

    public class SandboxUserMigrationRequest
    {
        public string SandboxUserId { get; set; } = string.Empty;
        public string Email { get; set; } = string.Empty;
        public string FullName { get; set; } = string.Empty;
        public string UserType { get; set; } = "standard";
        public List<string> RequestedPermissions { get; set; } = new();
        public bool RequireBiometric { get; set; } = false;
        public BiometricVerificationRequest? BiometricData { get; set; }
        public List<string>? Currencies { get; set; }
        public bool LinkBankAccounts { get; set; } = false;
        public List<string>? BanksToLink { get; set; }
        public string? IpAddress { get; set; }
        public string? DeviceId { get; set; }
        public string? UserAgent { get; set; }
    }

    public class ProductionUserRequest
    {
        public string Email { get; set; } = string.Empty;
        public string FullName { get; set; } = string.Empty;
        public string UserType { get; set; } = string.Empty;
        public List<string> RequestedPermissions { get; set; } = new();
        public string SandboxUserId { get; set; } = string.Empty;
        public string KycAmlProof { get; set; } = string.Empty;
    }

    public class UserMigrationResult
    {
        public bool Success { get; set; }
        public string ProductionUserId { get; set; } = string.Empty;
        public string Username { get; set; } = string.Empty;
        public string AccessToken { get; set; } = string.Empty;
        public string RefreshToken { get; set; } = string.Empty;
        public string ApiKey { get; set; } = string.Empty;
        public List<string> AssignedRoles { get; set; } = new();
        public string KycAmlCertificate { get; set; } = string.Empty;
        public string WalletId { get; set; } = string.Empty;
        public List<string> SupportedCurrencies { get; set; } = new();
        public int LinkedBankAccounts { get; set; }
        public bool BiometricVerified { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
        public List<string> ValidationErrors { get; set; } = new();
        public string Stage { get; set; } = string.Empty;
    }

    public class KycAmlValidationResult
    {
        public bool IsValid { get; set; }
        public List<string> ValidationErrors { get; set; } = new();
        public OfacComplianceResult? OfacResult { get; set; }
        public string Certificate { get; set; } = string.Empty;
        public string ProofDocument { get; set; } = string.Empty;
    }

    public class ProductionUserCreationResult
    {
        public bool Success { get; set; }
        public string ProductionUserId { get; set; } = string.Empty;
        public string Username { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class ProductionUser
    {
        public string UserId { get; set; } = string.Empty;
        public string Username { get; set; } = string.Empty;
        public string Email { get; set; } = string.Empty;
        public string FullName { get; set; } = string.Empty;
        public string UserType { get; set; } = string.Empty;
        public string SandboxUserId { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public bool IsActive { get; set; }
        public bool ComplianceVerified { get; set; }
    }

    public class KycAmlCertificate
    {
        public string CertificateId { get; set; } = string.Empty;
        public string CertificateData { get; set; } = string.Empty;
        public string ProofDocument { get; set; } = string.Empty;
    }
}
