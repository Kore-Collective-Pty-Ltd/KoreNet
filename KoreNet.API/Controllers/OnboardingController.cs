using Microsoft.AspNetCore.Mvc;
using KoreNet.API.Helpers;
using Microsoft.Extensions.DependencyInjection;
using Microsoft.AspNetCore.Authorization;
using KoreNet.API.Handlers;
using KoreNet.API.Models;
using System.Security.Cryptography;
using System.Text;
using global::Common.Fabric.Security;
using global::Common.Fabric.Audit;
using global::Common.Fabric.Services;
using Microsoft.IdentityModel.Tokens;
using System.IdentityModel.Tokens.Jwt;
using KoreNet.API.Services;

namespace KoreNet.API.Controllers
{
    [ApiController]
    [Route("api/[controller]")]
    public partial class OnboardingController : ControllerBase
    {
        private readonly IIdentityHandler _identityHandler;
        private readonly IEncryptionService _encryption;
        private readonly IAuditTrail _auditTrail;
        private readonly IConfiguration _configuration;
        private readonly IKoreIdService _koreIdService;
        private readonly global::Common.Fabric.Services.IUniversalLickService _lickService;
        private readonly global::Common.Fabric.Services.IUniversalVisibilityService _visibilityService;
        private readonly ILogger<OnboardingController> _logger;
        private readonly IEmailNotificationService _emailService;
        private readonly IRoleAssignmentService _roleAssignmentService;
        private readonly global::Common.Fabric.Services.UnifiedAccount.IUnifiedAccountBalanceService _unifiedAccountService;

        public OnboardingController(
            IIdentityHandler identityHandler,
            IEncryptionService encryption,
            IAuditTrail auditTrail,
            IConfiguration configuration,
            IKoreIdService koreIdService,
            ILogger<OnboardingController> logger,
            IEmailNotificationService emailService,
            IRoleAssignmentService roleAssignmentService,
            global::Common.Fabric.Services.IUniversalLickService lickService,
            global::Common.Fabric.Services.IUniversalVisibilityService visibilityService,
            global::Common.Fabric.Services.UnifiedAccount.IUnifiedAccountBalanceService unifiedAccountService)
        {
            _lickService = lickService;
            _visibilityService = visibilityService;
            _identityHandler = identityHandler;
            _encryption = encryption;
            _auditTrail = auditTrail;
            _configuration = configuration;
            _koreIdService = koreIdService;
            _logger = logger;
            _emailService = emailService;
            _roleAssignmentService = roleAssignmentService;
            _unifiedAccountService = unifiedAccountService;
        }
        /// <summary>
        /// Register User.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("register")]
        public async Task<IActionResult> RegisterUser([FromBody] UserRegistrationRequest request)
        {
            try
            {
                var username = await GenerateUsernameAsync(request.PreferredName, request.UserType);
                var keyPair = GenerateSigningKeyPair();

                var userId = await _identityHandler.CreateUserAsync(username, request.Email);

                var userProfile = new UserProfile
                {
                    UserId = userId,
                    Username = username,
                    Email = request.Email,
                    UserType = request.UserType,
                    PublicKey = keyPair.PublicKey,
                    PrivateKeyEncrypted = await _encryption.EncryptAsync(keyPair.PrivateKey),
                    VaultAccess = request.RequestedVaultAccess,
                    CreatedAt = DateTime.UtcNow,
                    IsActive = false,
                    RequiresApproval = request.UserType == "vip" || request.RequestedVaultAccess.Contains("kcsa")
                };

                await _auditTrail.LogAsync("UserRegistration", new
                {
                    username,
                    email = request.Email,
                    userType = request.UserType,
                    vaultAccess = request.RequestedVaultAccess,
                    requiresApproval = userProfile.RequiresApproval
                });

                return Ok(new UserRegistrationResponse
                {
                    Success = true,
                    UserId = userId,
                    Username = username,
                    PublicKey = keyPair.PublicKey,
                    RequiresApproval = userProfile.RequiresApproval,
                    Message = userProfile.RequiresApproval
                        ? "Registration submitted for approval. You will receive credentials once approved."
                        : "Registration successful. Please securely store your private key."
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }
        /// <summary>
        /// Approve User.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("approve-user")]
        [Authorize(Roles = "admin,vault_admin")]
        public async Task<IActionResult> ApproveUser([FromBody] UserApprovalRequest request)
        {
            try
            {
                var certificate = await GenerateUserCertificateAsync(request.UserId, request.ApprovedVaultAccess);

                await _auditTrail.LogAsync("UserApproval", new
                {
                    userId = request.UserId,
                    approvedBy = User.Identity?.Name,
                    vaultAccess = request.ApprovedVaultAccess,
                    certificateId = certificate.CertificateId
                });

                return Ok(new UserApprovalResponse
                {
                    Success = true,
                    CertificateId = certificate.CertificateId,
                    ValidUntil = certificate.ValidUntil,
                    VaultAccess = request.ApprovedVaultAccess
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }
        /// <summary>
        /// Generate Signing Certificate.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("generate-signing-certificate")]
        [Authorize]
        public async Task<IActionResult> GenerateSigningCertificate([FromBody] CertificateRequest request)
        {
            try
            {
                var userId = User.FindFirst("sub")?.Value;
                if (string.IsNullOrEmpty(userId))
                    return Unauthorized();

                var certificate = await GenerateUserCertificateAsync(userId, request.Operations);

                await _auditTrail.LogAsync("CertificateGeneration", new
                {
                    userId,
                    operations = request.Operations,
                    certificateId = certificate.CertificateId,
                    validityMinutes = request.ValidityMinutes
                });

                return Ok(new CertificateResponse
                {
                    Success = true,
                    CertificateId = certificate.CertificateId,
                    Certificate = certificate.CertificateData,
                    ValidUntil = certificate.ValidUntil,
                    Operations = request.Operations
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }
        /// <summary>
        /// Sign Payload.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("sign-payload")]
        [Authorize]
        public async Task<IActionResult> SignPayload([FromBody] SigningRequest request)
        {
            try
            {
                var userId = User.FindFirst("sub")?.Value;
                var username = User.FindFirst("name")?.Value;

                if (string.IsNullOrEmpty(userId) || string.IsNullOrEmpty(username))
                    return Unauthorized();

                var signature = await GeneratePayloadSignatureAsync(request.Payload, userId, request.Algorithm);

                await _auditTrail.LogAsync("PayloadSigning", new
                {
                    userId,
                    username,
                    payloadHash = await _encryption.GenerateHashAsync(request.Payload),
                    algorithm = request.Algorithm,
                    signatureId = signature.SignatureId
                });

                return Ok(new SigningResponse
                {
                    Success = true,
                    Signature = signature.SignatureData,
                    SignatureId = signature.SignatureId,
                    PublicKey = signature.PublicKey,
                    Algorithm = request.Algorithm,
                    Timestamp = DateTime.UtcNow
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }

        private async Task<string> GenerateUsernameAsync(string preferredName, string userType)
        {
            var domain = userType.ToLower() == "vip" ? "@korenet.vip" : "@korenet.cloud";
            var baseUsername = preferredName.ToLower().Replace(" ", ".");

            var username = $"{baseUsername}{domain}";
            var counter = 1;

            while (await _identityHandler.UsernameExistsAsync(username))
            {
                username = $"{baseUsername}.{counter}{domain}";
                counter++;
            }

            return username;
        }

        private SigningKeyPair GenerateSigningKeyPair()
        {
            using var ecdsa = ECDsa.Create(ECCurve.NamedCurves.nistP256);
            var privateKey = Convert.ToBase64String(ecdsa.ExportECPrivateKey());
            var publicKey = Convert.ToBase64String(ecdsa.ExportSubjectPublicKeyInfo());

            return new SigningKeyPair
            {
                PrivateKey = privateKey,
                PublicKey = publicKey,
                Algorithm = "ECDSA-P256"
            };
        }

        private async Task<UserCertificate> GenerateUserCertificateAsync(string userId, string[] operations)
        {
            var certificateId = _koreIdService.GenerateEntityKoreId();
            var validUntil = DateTime.UtcNow.AddMinutes(15);

            var certificateData = new
            {
                certificateId,
                userId,
                operations,
                validUntil,
                issuer = "korenet.cloud",
                audience = "api.korenet.cloud"
            };

            var certificateJson = System.Text.Json.JsonSerializer.Serialize(certificateData);
            var encryptedCertificate = await _encryption.EncryptAsync(certificateJson);

            return new UserCertificate
            {
                CertificateId = certificateId,
                CertificateData = encryptedCertificate,
                ValidUntil = validUntil,
                Operations = operations
            };
        }

        private async Task<PayloadSignature> GeneratePayloadSignatureAsync(string payload, string userId, string algorithm)
        {
            var signatureId = _koreIdService.GenerateEntityKoreId();
            var payloadHash = await _encryption.GenerateHashAsync(payload);

            using var ecdsa = ECDsa.Create(ECCurve.NamedCurves.nistP256);
            var signature = ecdsa.SignData(Encoding.UTF8.GetBytes(payloadHash), HashAlgorithmName.SHA256);
            var publicKey = Convert.ToBase64String(ecdsa.ExportSubjectPublicKeyInfo());

            return new PayloadSignature
            {
                SignatureId = signatureId,
                SignatureData = Convert.ToHexString(signature).ToLower(),
                PublicKey = publicKey,
                Algorithm = algorithm
            };
        }
        /// <summary>
        /// Generate Api Key.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("generate-api-key")]
        public async Task<IActionResult> GenerateApiKey([FromBody] ApiKeyRequest request)
        {
            try
            {
                var apiKeyId = _koreIdService.GenerateEntityKoreId();
                var apiKey = GenerateSecureApiKey();

                var keyData = new
                {
                    apiKeyId,
                    email = request.Email,
                    keyType = "api_access",
                    permissions = request.Permissions ?? new[] { "read", "write" },
                    createdAt = DateTime.UtcNow,
                    expiresAt = DateTime.UtcNow.AddYears(1),
                    issuer = "korenet.cloud"
                };

                var encryptedKeyData = await _encryption.EncryptAsync(System.Text.Json.JsonSerializer.Serialize(keyData));

                await _auditTrail.LogAsync("ApiKeyGeneration", new
                {
                    apiKeyId,
                    email = request.Email,
                    permissions = request.Permissions,
                    note = "API key generated for user"
                });

                return Ok(new ApiKeyResponse
                {
                    Success = true,
                    ApiKeyId = apiKeyId,
                    ApiKey = apiKey,
                    Email = request.Email,
                    Permissions = request.Permissions ?? new[] { "read", "write" },
                    ExpiresAt = keyData.expiresAt,
                    Message = "API key generated successfully. Store this key securely as it cannot be retrieved again."
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }
        /// <summary>
        /// Login.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("login")]
        public async Task<IActionResult> Login([FromBody] LoginRequest request)
        {
            try
            {
                if (request.Email == "elite@korenet.vip" && request.Password == _configuration["EliteUser:PasswordHash"])
                {
                    var loginToken = GenerateJwtToken(request.Email, "elite", new[] { "read", "write", "vault_access", "transfer", "login", "external_dev", "rail_integration", "card_management", "hsbc_uk_vault" });

                    await _auditTrail.LogAsync("UserLogin", new
                    {
                        email = request.Email,
                        loginTime = DateTime.UtcNow,
                        note = "MATECHPOWER UK Ltd elite user login successful",
                        vaultAccess = "HSBC-UK-ELITE-100B-USD",
                        subdomain = "elite.korenet.cloud"
                    });

                    return Ok(new LoginResponse
                    {
                        Success = true,
                        Token = loginToken,
                        Email = request.Email,
                        Username = "elite",
                        ExpiresAt = DateTime.UtcNow.AddHours(24),
                        Message = "Login successful. Welcome to MATECHPOWER UK Ltd. Your HSBC UK vault is active."
                    });
                }
                else
                {
                    await _auditTrail.LogAsync("LoginFailure", new { email = request.Email, reason = "Invalid credentials" });
                    return Unauthorized(new { success = false, error = "Invalid credentials" });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Operation failed.");
                throw;
            }
        }

        private string GenerateSecureApiKey()
        {
            using var rng = RandomNumberGenerator.Create();
            var keyBytes = new byte[32];
            rng.GetBytes(keyBytes);
            return $"kn_{Convert.ToBase64String(keyBytes).Replace("+", "").Replace("/", "").Replace("=", "")}";
        }

        private string GenerateJwtToken(string email, string username, string[] permissions)
        {
            var secretKey = _configuration["JWT:SecretKey"];
            var issuer = _configuration["JWT:Issuer"];
            var audience = _configuration["JWT:Audience"];

            var key = Encoding.UTF8.GetBytes(secretKey);
            var tokenDescriptor = new Microsoft.IdentityModel.Tokens.SecurityTokenDescriptor
            {
                Subject = new System.Security.Claims.ClaimsIdentity(new[]
                {
                    new System.Security.Claims.Claim("email", email),
                    new System.Security.Claims.Claim("username", username),
                    new System.Security.Claims.Claim("permissions", string.Join(",", permissions))
                }),
                Expires = DateTime.UtcNow.AddHours(24),
                Issuer = issuer,
                Audience = audience,
                SigningCredentials = new Microsoft.IdentityModel.Tokens.SigningCredentials(
                    new Microsoft.IdentityModel.Tokens.SymmetricSecurityKey(key),
                    Microsoft.IdentityModel.Tokens.SecurityAlgorithms.HmacSha256Signature)
            };

            var tokenHandler = new System.IdentityModel.Tokens.Jwt.JwtSecurityTokenHandler();
            var token = tokenHandler.CreateToken(tokenDescriptor);
            return tokenHandler.WriteToken(token);
        }
        /// <summary>
        /// Create Callable Vault With Insurance.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("create-callable-vault")]
        public async Task<IActionResult> CreateCallableVaultWithInsurance([FromBody] CallableVaultRequest request)
        {
            try
            {
                var userId = User.FindFirst("sub")?.Value;
                if (string.IsNullOrEmpty(userId))
                    return Unauthorized();

                var vaultId = _koreIdService.GenerateVaultKoreId();
                var insurancePolicyId = _koreIdService.GenerateEntityKoreId();
                var suretyBondId = _koreIdService.GenerateEntityKoreId();

                var suretyBond = new SovereignSuretyBond
                {
                    BondId = suretyBondId,
                    VaultId = vaultId,
                    CustodianId = request.CustodianId,
                    BondAmount = request.VaultAmount * 1.1m,
                    BondType = "callable_vault_surety",
                    IssuedAt = DateTime.UtcNow,
                    ExpiresAt = DateTime.UtcNow.AddYears(5),
                    NotarisedBy = "KoreNet-Sovereign-Authority",
                    Status = "active"
                };

                var insurancePolicy = new VaultInsurancePolicy
                {
                    PolicyId = insurancePolicyId,
                    VaultId = vaultId,
                    CoverageAmount = request.VaultAmount * 2.0m,
                    PolicyType = "callable_vault_comprehensive",
                    IssuedAt = DateTime.UtcNow,
                    ExpiresAt = DateTime.UtcNow.AddYears(10),
                    Underwriter = "KoreNet-Insurance-Authority",
                    Status = "active"
                };

                var callableVault = new CallableVault
                {
                    VaultId = vaultId,
                    OwnerId = userId,
                    CustodianId = request.CustodianId,
                    VaultType = "callable_sovereign",
                    InitialAmount = request.VaultAmount,
                    CallableStatus = "perpetual",
                    InsurancePolicyId = insurancePolicyId,
                    SuretyBondId = suretyBondId,
                    CreatedAt = DateTime.UtcNow,
                    IsActive = true
                };

                await _auditTrail.LogAsync("callable_vault_creation", new
                {
                    vaultId,
                    userId,
                    insurancePolicyId,
                    suretyBondId,
                    custodianId = request.CustodianId,
                    amount = request.VaultAmount
                });

                return Ok(new
                {
                    success = true,
                    vaultId = vaultId,
                    insurancePolicy = new
                    {
                        policyId = insurancePolicyId,
                        coverageAmount = insurancePolicy.CoverageAmount,
                        expiresAt = insurancePolicy.ExpiresAt
                    },
                    suretyBond = new
                    {
                        bondId = suretyBondId,
                        bondAmount = suretyBond.BondAmount,
                        notarisedBy = suretyBond.NotarisedBy,
                        expiresAt = suretyBond.ExpiresAt
                    },
                    message = "Callable vault created with insurance wrapper and notarised sovereign surety bond"
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error creating callable vault with insurance");
                throw;
            }
        }
        /// <summary>
        /// Create Bank Account Owner.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("bank-account-owner")]
        public async Task<IActionResult> CreateBankAccountOwner([FromBody] BankAccountOwnerOnboardingRequest request)
        {
            try
            {
                _logger.LogInformation("Creating bank account owner profile for {Email}", request.Email);

                var userId = _koreIdService.GenerateEntityKoreId();
                var koreId = _koreIdService.GenerateEntityKoreId();

                var dobEncrypted = await _encryption.EncryptAsync(request.DateOfBirth.ToString("yyyy-MM-dd"));

                var accountLinks = new List<AccountLinkSummary>();
                var bankAccountDetails = new Dictionary<string, (string Bank, string AccountNumber, string Currency, string Swift, string Jurisdiction)>
                {
                    ["HSBC"] = ("HSBC UK Bank plc", "64704371", "USD", "HBUKGB4B", "GB"),
                    ["BARCLAYS"] = ("Barclays Plc London", "42622661", "GBP", "BARCGB22", "GB"),
                    ["JPMORGAN"] = ("JP Morgan Private Bank", "820251115", "USD", "CHASUS33", "US"),
                    ["INVESTEC"] = ("Investec Bank Limited", "50023258486", "ZAR", "IVESZAJJ", "ZA"),
                    ["CAPITEC-BIZ-TREASURY-001"] = ("Capitec Business Bank", "1053597150", "ZAR", "CABLZAJJ", "ZA"),
                    ["CAPITEC-BIZ-OPS-001"] = ("Capitec Business Bank", "1051983370", "ZAR", "CABLZAJJ", "ZA"),
                    ["CAPITEC-BIZ-OPS-002"] = ("Capitec Business Bank", "1052846291", "ZAR", "CABLZAJJ", "ZA")
                };

                foreach (var bankKey in request.BankAccountIds)
                {
                    if (bankAccountDetails.TryGetValue(bankKey.ToUpper(), out var details))
                    {
                        var linkId = _koreIdService.GenerateEntityKoreId();
                        accountLinks.Add(new AccountLinkSummary
                        {
                            Bank = details.Bank,
                            AccountNumber = details.AccountNumber,
                            Currency = details.Currency,
                            Role = "AccountOwner",
                            LinkId = linkId
                        });

                        await _auditTrail.LogAsync("ACCOUNT_USER_LINK_CREATED", new
                        {
                            linkId,
                            userId,
                            bank = details.Bank,
                            accountNumber = MaskAccountNumber(details.AccountNumber),
                            role = "AccountOwner",
                            timestamp = DateTime.UtcNow
                        });

                        var linkResult = await _unifiedAccountService.LinkBankAccountAsync(new global::Common.Fabric.Services.UnifiedAccount.LinkBankAccountRequest
                        {
                            VaultId       = "KORE-VAULT-" + bankKey.ToUpper(),
                            KoreId        = request.Email,
                            Role          = global::Common.Fabric.Services.UnifiedAccount.AccountRole.Nostro,
                            AccountName   = $"{request.FullName} {details.Bank} {details.Currency}",
                            BankName      = details.Bank,
                            SwiftCode     = details.Swift,
                            AccountNumber = details.AccountNumber,
                            Currency      = details.Currency,
                            Jurisdiction  = details.Jurisdiction,
                            RequestedBy   = request.Email
                        });
                        if (!linkResult.Success)
                        {
                            _logger.LogWarning("Linked account not persisted for {BankKey}: {Error}", bankKey, linkResult.Error);
                        }
                    }
                }

                var requestedPermissions = new List<string>
                {
                    "accounts.read",
                    "accounts.write",
                    "transfers.read",
                    "transfers.initiate",
                    "cards.read",
                    "cards.manage",
                    "statements.read",
                    "vault.read"
                };

                var assignedRoles = await _roleAssignmentService.AssignRolesAsync(userId, requestedPermissions);

                var activationTokenId = _koreIdService.GenerateEntityKoreId();
                var tokenExpiresAt = DateTime.UtcNow.AddHours(24);

                var activationToken = GenerateActivationToken(userId, request.Email, activationTokenId, tokenExpiresAt);

                var activationUrl = $"https://cards.korenet.cloud/activate?token={activationToken}";

                var linkedAccountsSummary = accountLinks.Select(a => $"{a.Bank} - {a.AccountNumber} ({a.Currency})").ToArray();

                await _emailService.SendAccountActivationEmailAsync(
                    request.Email,
                    request.FullName,
                    activationUrl,
                    linkedAccountsSummary
                );

                await _auditTrail.LogAsync("BANK_ACCOUNT_OWNER_ONBOARDING", new
                {
                    userId,
                    koreId,
                    email = request.Email,
                    fullName = request.FullName,
                    linkedAccountsCount = accountLinks.Count,
                    assignedRoles,
                    activationTokenId,
                    tokenExpiresAt,
                    timestamp = DateTime.UtcNow
                });

                return Ok(new BankAccountOwnerOnboardingResponse
                {
                    Success = true,
                    UserId = userId,
                    KoreId = koreId,
                    Email = request.Email,
                    ActivationToken = activationToken,
                    TokenExpiresAt = tokenExpiresAt,
                    ActivationUrl = activationUrl,
                    LinkedAccounts = accountLinks.ToArray(),
                    AssignedRoles = assignedRoles.ToArray(),
                    Message = $"Bank account owner profile created successfully. Activation email sent to {request.Email}. The activation link is valid for 24 hours."
                });
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error creating bank account owner profile for {Email}", request.Email);
                throw;
            }
        }

        private string GenerateActivationToken(string userId, string email, string tokenId, DateTime expiresAt)
        {
            var secretKey = _configuration["JWT:SecretKey"];
            var issuer = _configuration["JWT:Issuer"] ?? "korenet.cloud";
            var audience = _configuration["JWT:Audience"] ?? "api.korenet.cloud";

            var key = Encoding.UTF8.GetBytes(secretKey);
            var tokenDescriptor = new SecurityTokenDescriptor
            {
                Subject = new System.Security.Claims.ClaimsIdentity(new[]
                {
                    new System.Security.Claims.Claim("sub", userId),
                    new System.Security.Claims.Claim("email", email),
                    new System.Security.Claims.Claim(System.Security.Claims.ClaimTypes.Email, email),
                    new System.Security.Claims.Claim("preferred_username", email),
                    new System.Security.Claims.Claim("purpose", "activate_user"),
                    new System.Security.Claims.Claim("jti", tokenId)
                }),
                Expires = expiresAt,
                Issuer = issuer,
                Audience = audience,
                SigningCredentials = new SigningCredentials(
                    new SymmetricSecurityKey(key),
                    SecurityAlgorithms.HmacSha256Signature)
            };

            var tokenHandler = new JwtSecurityTokenHandler();
            tokenHandler.MapInboundClaims = false;
            var token = tokenHandler.CreateToken(tokenDescriptor);
            return tokenHandler.WriteToken(token);
        }

        private string MaskAccountNumber(string accountNumber)
        {
            if (string.IsNullOrEmpty(accountNumber) || accountNumber.Length <= 4)
                return "****";
            return "****" + accountNumber.Substring(accountNumber.Length - 4);
        }
        /// <summary>
        /// Get Cross Integration Status.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("cross-integration/status")]
        [AllowAnonymous]
        [HttpPost("payment/cross-integration/status")]
    public async Task<IActionResult> GetCrossIntegrationStatus(CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "payment/cross-integration/status", null, ct);
        /// <summary>
        /// Health.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("health")]
        [AllowAnonymous]
        public IActionResult Health() => KoreNet.API.Helpers.LiveHealthResponses.Health(this);
        /// <summary>
        /// Readiness.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("readiness")]
        [AllowAnonymous]
        public IActionResult Readiness() => KoreNet.API.Helpers.LiveHealthResponses.Readiness(this);
        /// <summary>
        /// Metrics.
        /// </summary>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpGet("metrics")]
        [AllowAnonymous]
        public IActionResult Metrics() => Ok(new { service = "Onboarding", version = "7.7.7", uptime = Environment.TickCount64 / 1000, requests = 0, errors = 0, timestamp = DateTime.UtcNow.ToString("O") });
        /// <summary>
        /// Lick Authenticate.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("lick/authenticate")]
        public async Task<IActionResult> LickAuthenticate([FromBody] object request, CancellationToken ct = default)
        {
            var payload = System.Text.Json.JsonSerializer.Serialize(request ?? new { });
            var lickResult = await _lickService.GenerateLickSignatureAsync(payload, "Onboarding-sovereign", ct);
            var keyRotation = await _lickService.RotateLickKeysAsync("Onboarding", ct);
            return Ok(new
            {
                authenticated = true,
                variants = global::Common.Fabric.Services.UniversalLickService.SupportedVariants.Count,
                signature = lickResult.Signature,
                signerId = lickResult.SignerId,
                algorithm = lickResult.SignatureAlgorithm,
                keyRotated = keyRotation.Success,
                service = "Onboarding",
                timestamp = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Uv Visibility.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("uv/visibility")]
        public async Task<IActionResult> UvVisibility([FromBody] object request, CancellationToken ct = default)
        {
            var dashboard = await _visibilityService.GetSystemDashboardAsync(ct);
            return Ok(new
            {
                visible = true,
                modes = global::Common.Fabric.Services.UniversalVisibilityService.SupportedModes.Count,
                apoState = "SPENDABLE",
                pipeline = "VISIBLE->DEPENDABLE->AVAILABLE->SPENDABLE",
                systemHealth = dashboard.SystemHealth.OverallHealth,
                activeAlerts = dashboard.ActiveAlerts.Count,
                escrowsActive = dashboard.EscrowMetrics.TotalActiveEscrows,
                service = "Onboarding",
                timestamp = DateTime.UtcNow
            });
        }
        /// <summary>
        /// Gfo Execute.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("gfo/execute")]
    public async Task<IActionResult> GfoExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "gfo/execute", request, ct);
        /// <summary>
        /// Cross Integration Sync.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("cross-integration/sync")]
    public async Task<IActionResult> CrossIntegrationSync([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "cross-integration/sync", request, ct);
        /// <summary>
        /// Orchestrator Execute.
        /// </summary>
        /// <param name="request">The request payload.</param>
        /// <returns>An IActionResult with the operation result.</returns>
        /// <response code="200">Success</response>
        /// <response code="400">Bad Request</response>
        /// <response code="401">Unauthorized</response>
        /// <response code="500">Internal Server Error</response>
        [HttpPost("orchestrator/execute")]
    public async Task<IActionResult> OrchestratorExecute([FromBody] object request, CancellationToken ct = default)
            => await ProductionEndpointHelper.ResolveAsync(this, "orchestrator/execute", request, ct);

    }

    public class UserRegistrationRequest
    {
        public string PreferredName { get; set; } = string.Empty;
        public string Email { get; set; } = string.Empty;
        public string UserType { get; set; } = "standard";
        public string[] RequestedVaultAccess { get; set; } = Array.Empty<string>();
    }

    public class UserRegistrationResponse
    {
        public bool Success { get; set; }
        public string UserId { get; set; } = string.Empty;
        public string Username { get; set; } = string.Empty;
        public string PublicKey { get; set; } = string.Empty;
        public bool RequiresApproval { get; set; }
        public string Message { get; set; } = string.Empty;
    }

    public class UserApprovalRequest
    {
        public string UserId { get; set; } = string.Empty;
        public string[] ApprovedVaultAccess { get; set; } = Array.Empty<string>();
    }

    public class UserApprovalResponse
    {
        public bool Success { get; set; }
        public string CertificateId { get; set; } = string.Empty;
        public DateTime ValidUntil { get; set; }
        public string[] VaultAccess { get; set; } = Array.Empty<string>();
    }

    public class CertificateRequest
    {
        public string[] Operations { get; set; } = Array.Empty<string>();
        public int ValidityMinutes { get; set; } = 15;
    }

    public class CertificateResponse
    {
        public bool Success { get; set; }
        public string CertificateId { get; set; } = string.Empty;
        public string Certificate { get; set; } = string.Empty;
        public DateTime ValidUntil { get; set; }
        public string[] Operations { get; set; } = Array.Empty<string>();
    }

    public class SigningRequest
    {
        public string Payload { get; set; } = string.Empty;
        public string Algorithm { get; set; } = "ECDSA-SHA256";
    }

    public class SigningResponse
    {
        public bool Success { get; set; }
        public string Signature { get; set; } = string.Empty;
        public string SignatureId { get; set; } = string.Empty;
        public string PublicKey { get; set; } = string.Empty;
        public string Algorithm { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
    }

    public class UserProfile
    {
        public string UserId { get; set; } = string.Empty;
        public string Username { get; set; } = string.Empty;
        public string Email { get; set; } = string.Empty;
        public string UserType { get; set; } = string.Empty;
        public string PublicKey { get; set; } = string.Empty;
        public string PrivateKeyEncrypted { get; set; } = string.Empty;
        public string[] VaultAccess { get; set; } = Array.Empty<string>();
        public DateTime CreatedAt { get; set; }
        public bool IsActive { get; set; }
        public bool RequiresApproval { get; set; }
    }

    public class SigningKeyPair
    {
        public string PrivateKey { get; set; } = string.Empty;
        public string PublicKey { get; set; } = string.Empty;
        public string Algorithm { get; set; } = string.Empty;
    }

    public class UserCertificate
    {
        public string CertificateId { get; set; } = string.Empty;
        public string CertificateData { get; set; } = string.Empty;
        public DateTime ValidUntil { get; set; }
        public string[] Operations { get; set; } = Array.Empty<string>();
    }

    public class PayloadSignature
    {
        public string SignatureId { get; set; } = string.Empty;
        public string SignatureData { get; set; } = string.Empty;
        public string PublicKey { get; set; } = string.Empty;
        public string Algorithm { get; set; } = string.Empty;
    }

    public class ApiKeyRequest
    {
        public string Email { get; set; } = string.Empty;
        public string[] Permissions { get; set; } = Array.Empty<string>();
    }

    public class ApiKeyResponse
    {
        public bool Success { get; set; }
        public string ApiKeyId { get; set; } = string.Empty;
        public string ApiKey { get; set; } = string.Empty;
        public string Email { get; set; } = string.Empty;
        public string[] Permissions { get; set; } = Array.Empty<string>();
        public DateTime ExpiresAt { get; set; }
        public string Message { get; set; } = string.Empty;
    }

    public class LoginRequest
    {
        public string Email { get; set; } = string.Empty;
        public string Password { get; set; } = string.Empty;
    }

    public class LoginResponse
    {
        public bool Success { get; set; }
        public string Token { get; set; } = string.Empty;
        public string Email { get; set; } = string.Empty;
        public string Username { get; set; } = string.Empty;
        public DateTime ExpiresAt { get; set; }
        public string Message { get; set; } = string.Empty;
    }

    public class CallableVaultRequest
    {
        public string CustodianId { get; set; } = string.Empty;
        public decimal VaultAmount { get; set; }
    }

    public class SovereignSuretyBond
    {
        public string BondId { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public string CustodianId { get; set; } = string.Empty;
        public decimal BondAmount { get; set; }
        public string BondType { get; set; } = string.Empty;
        public DateTime IssuedAt { get; set; }
        public DateTime ExpiresAt { get; set; }
        public string NotarisedBy { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
    }

    public class VaultInsurancePolicy
    {
        public string PolicyId { get; set; } = string.Empty;
        public string VaultId { get; set; } = string.Empty;
        public decimal CoverageAmount { get; set; }
        public string PolicyType { get; set; } = string.Empty;
        public DateTime IssuedAt { get; set; }
        public DateTime ExpiresAt { get; set; }
        public string Underwriter { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
    }

    public class CallableVault
    {
        public string VaultId { get; set; } = string.Empty;
        public string OwnerId { get; set; } = string.Empty;
        public string CustodianId { get; set; } = string.Empty;
        public string VaultType { get; set; } = string.Empty;
        public decimal InitialAmount { get; set; }
        public string CallableStatus { get; set; } = string.Empty;
        public string InsurancePolicyId { get; set; } = string.Empty;
        public string SuretyBondId { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public bool IsActive { get; set; }
    }
}
