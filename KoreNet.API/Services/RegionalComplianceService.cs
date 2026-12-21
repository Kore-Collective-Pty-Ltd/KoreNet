using KoreNet.API.Models;
using global::Common.Fabric.Audit;

namespace KoreNet.API.Services
{
    public class RegionalComplianceService : IRegionalComplianceService
    {
        private readonly IAuditTrail _auditTrail;
        private readonly ILogger<RegionalComplianceService> _logger;
        private readonly Dictionary<string, RegionalComplianceInfo> _complianceRules;

        public RegionalComplianceService(IAuditTrail auditTrail, ILogger<RegionalComplianceService> logger)
        {
            _auditTrail = auditTrail;
            _logger = logger;
            _complianceRules = InitializeComplianceRules();
        }

        public async Task<string> DetectRegionAsync(string consentId)
        {
            await _auditTrail.LogAsync("region_detection", new { consentId });

            if (consentId.StartsWith("uk_"))
                return "UK";
            if (consentId.StartsWith("eu_"))
                return "EU";
            if (consentId.StartsWith("us_"))
                return "US";
            if (consentId.StartsWith("au_"))
                return "AU";
            if (consentId.StartsWith("ca_"))
                return "CA";
            if (consentId.StartsWith("sg_"))
                return "SG";
            if (consentId.StartsWith("hk_"))
                return "HK";
            if (consentId.StartsWith("jp_"))
                return "JP";

            return "UK";
        }

        public async Task<ConsentValidationResult> ValidateConsentAsync(string consentId, string region)
        {
            try
            {
                await _auditTrail.LogAsync("consent_validation", new { consentId, region });

                if (!_complianceRules.ContainsKey(region))
                {
                    return new ConsentValidationResult
                    {
                        IsValid = false,
                        ErrorMessage = $"Region {region} not supported"
                    };
                }

                var complianceInfo = _complianceRules[region];

                if (string.IsNullOrEmpty(consentId) || consentId.Length < 10)
                {
                    return new ConsentValidationResult
                    {
                        IsValid = false,
                        ErrorMessage = "Invalid consent ID format"
                    };
                }

                return new ConsentValidationResult
                {
                    IsValid = true,
                    ComplianceVersion = complianceInfo.Version,
                    ExpiresAt = DateTime.UtcNow.AddDays(90)
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error validating consent");
                return new ConsentValidationResult
                {
                    IsValid = false,
                    ErrorMessage = "Validation error occurred"
                };
            }
        }

        public async Task<ConsentValidationResult> ValidatePaymentConsentAsync(string consentId, decimal amount, string region)
        {
            try
            {
                await _auditTrail.LogAsync("payment_consent_validation", new { consentId, amount, region });

                var baseValidation = await ValidateConsentAsync(consentId, region);
                if (!baseValidation.IsValid)
                    return baseValidation;

                var complianceInfo = _complianceRules[region];
                var maxAmount = GetMaxPaymentAmountForRegion(region);

                if (amount > maxAmount)
                {
                    return new ConsentValidationResult
                    {
                        IsValid = false,
                        ErrorMessage = $"Amount exceeds maximum limit for region {region}: {maxAmount}"
                    };
                }

                if (amount > 10000m && !await ValidateStrongCustomerAuthenticationAsync(consentId, "biometric", region))
                {
                    return new ConsentValidationResult
                    {
                        IsValid = false,
                        ErrorMessage = "Strong Customer Authentication required for high-value payments"
                    };
                }

                return baseValidation;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error validating payment consent");
                return new ConsentValidationResult
                {
                    IsValid = false,
                    ErrorMessage = "Payment validation error occurred"
                };
            }
        }

        public async Task<RegionalComplianceInfo> GetComplianceInfoAsync(string region)
        {
            await _auditTrail.LogAsync("compliance_info_request", new { region });

            return _complianceRules.GetValueOrDefault(region);
        }

        public async Task<bool> ValidateStrongCustomerAuthenticationAsync(string userId, string authMethod, string region)
        {
            try
            {
                await _auditTrail.LogAsync("sca_validation", new { userId, authMethod, region });

                var supportedMethods = GetSupportedAuthMethodsForRegion(region);

                if (!supportedMethods.Contains(authMethod))
                {
                    _logger.LogWarning("Unsupported auth method {AuthMethod} for region {Region}", authMethod, region);
                    return false;
                }

                return true;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error validating SCA");
                return false;
            }
        }

        private Dictionary<string, RegionalComplianceInfo> InitializeComplianceRules()
        {
            return new Dictionary<string, RegionalComplianceInfo>
            {
                ["UK"] = new RegionalComplianceInfo
                {
                    Region = "UK",
                    Standard = "CMA9",
                    Version = "3.1.10",
                    SupportedPaymentMethods = new List<string> { "faster_payments", "chaps", "bacs" },
                    RequiredScopes = new List<string> { "accounts", "payments" },
                    RegionalRequirements = new Dictionary<string, object>
                    {
                        ["max_payment_amount"] = 1000000,
                        ["sca_required_above"] = 10000,
                        ["consent_validity_days"] = 90
                    }
                },
                ["EU"] = new RegionalComplianceInfo
                {
                    Region = "EU",
                    Standard = "PSD2",
                    Version = "1.3.8",
                    SupportedPaymentMethods = new List<string> { "sepa_instant", "sepa_credit", "target2" },
                    RequiredScopes = new List<string> { "AIS", "PIS", "CAF" },
                    RegionalRequirements = new Dictionary<string, object>
                    {
                        ["max_payment_amount"] = 999999,
                        ["sca_required_above"] = 30,
                        ["consent_validity_days"] = 90
                    }
                },
                ["US"] = new RegionalComplianceInfo
                {
                    Region = "US",
                    Standard = "FFIEC",
                    Version = "2024.1",
                    SupportedPaymentMethods = new List<string> { "ach", "fedwire", "rtp" },
                    RequiredScopes = new List<string> { "account_access", "payment_initiation" },
                    RegionalRequirements = new Dictionary<string, object>
                    {
                        ["max_payment_amount"] = 5000000,
                        ["sca_required_above"] = 25000,
                        ["consent_validity_days"] = 365
                    }
                },
                ["AU"] = new RegionalComplianceInfo
                {
                    Region = "AU",
                    Standard = "CDR",
                    Version = "1.28.0",
                    SupportedPaymentMethods = new List<string> { "npp", "bpay", "de" },
                    RequiredScopes = new List<string> { "bank:accounts.basic:read", "bank:transactions:read" },
                    RegionalRequirements = new Dictionary<string, object>
                    {
                        ["max_payment_amount"] = 2000000,
                        ["sca_required_above"] = 10000,
                        ["consent_validity_days"] = 365
                    }
                }
            };
        }

        private decimal GetMaxPaymentAmountForRegion(string region)
        {
            if (_complianceRules.TryGetValue(region, out var info) &&
                info.RegionalRequirements.TryGetValue("max_payment_amount", out var maxAmount))
            {
                return Convert.ToDecimal(maxAmount);
            }
            return 100000m;
        }

        private List<string> GetSupportedAuthMethodsForRegion(string region)
        {
            return region switch
            {
                "UK" or "EU" => new List<string> { "sms", "push", "biometric", "hardware_token" },
                "US" => new List<string> { "sms", "email", "app_auth", "hardware_token" },
                "AU" => new List<string> { "sms", "push", "biometric" },
                _ => new List<string> { "sms", "push" }
            };
        }
    }
}
