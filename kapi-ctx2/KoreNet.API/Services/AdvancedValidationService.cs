using KoreNet.API.Models;
using System;
using System.Collections.Generic;
using System.Threading.Tasks;
using System.Linq;
using Microsoft.Extensions.Logging;

namespace KoreNet.API.Services
{
    public interface IValidationService
    {
        Task<ValidationResult> ValidateRequestAsync(dynamic request);
        Task<ValidationResult> ValidateResponseAsync(dynamic response);
        Task<bool> ValidateBusinessRulesAsync(string ruleSet, dynamic data);
    }

    public class AdvancedValidationService : IValidationService
    {
        private readonly ILogger<AdvancedValidationService> _logger;

        public AdvancedValidationService(ILogger<AdvancedValidationService> logger)
        {
            _logger = logger;
        }

        public async Task<ValidationResult> ValidateRequestAsync(dynamic request)
        {
            var result = new ValidationResult { IsValid = true, Errors = new List<string>() };

            try
            {
                if (request == null)
                {
                    result.IsValid = false;
                    result.Errors.Add("Request cannot be null");
                    return result;
                }

                await ValidateSchema(request, result);
                await ValidateSecurity(request, result);
                await ValidateBusinessLogic(request, result);
                await ValidateCompliance(request, result);

                _logger.LogInformation("Request validation completed. IsValid: {IsValid}, Errors: {ErrorCount}", 
                    result.IsValid, result.Errors.Count);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error during request validation");
                result.IsValid = false;
                result.Errors.Add($"Validation error: {ex.Message}");
            }

            return result;
        }

        public async Task<ValidationResult> ValidateResponseAsync(dynamic response)
        {
            var result = new ValidationResult { IsValid = true, Errors = new List<string>() };

            try
            {
                if (response == null)
                {
                    result.IsValid = false;
                    result.Errors.Add("Response cannot be null");
                    return result;
                }

                await ValidateResponseStructure(response, result);
                await ValidateDataIntegrity(response, result);

                _logger.LogInformation("Response validation completed. IsValid: {IsValid}", result.IsValid);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error during response validation");
                result.IsValid = false;
                result.Errors.Add($"Validation error: {ex.Message}");
            }

            return result;
        }

        public async Task<bool> ValidateBusinessRulesAsync(string ruleSet, dynamic data)
        {
            _logger.LogInformation("Validating business rules: {RuleSet}", ruleSet);

            var rules = GetBusinessRules(ruleSet);
            foreach (var rule in rules)
            {
                var ruleResult = await EvaluateRule(rule, data);
                if (!ruleResult)
                {
                    _logger.LogWarning("Business rule failed: {RuleName}", rule.Name);
                    return false;
                }
            }

            return true;
        }

        private async Task ValidateSchema(dynamic request, ValidationResult result)
        {
            // Verify the request is not an empty object and has at least one property
            if (request is null)
            {
                result.IsValid = false;
                result.Errors.Add("SCHEMA: Request object is null");
                return;
            }

            // For typed objects, check common required fields via reflection
            var type = ((object)request).GetType();
            var props = type.GetProperties(System.Reflection.BindingFlags.Public | System.Reflection.BindingFlags.Instance);
            if (props.Length == 0)
            {
                result.IsValid = false;
                result.Errors.Add("SCHEMA: Request has no accessible properties");
            }
        }

        private async Task ValidateSecurity(dynamic request, ValidationResult result)
        {
            // Check for injection patterns in string properties
            var obj = (object)request;
            var props = obj.GetType().GetProperties(System.Reflection.BindingFlags.Public | System.Reflection.BindingFlags.Instance);
            foreach (var prop in props)
            {
                if (prop.PropertyType != typeof(string)) continue;
                var value = prop.GetValue(obj) as string;
                if (string.IsNullOrEmpty(value)) continue;

                // SQL injection and script injection detection
                if (value.Contains("<script", StringComparison.OrdinalIgnoreCase) ||
                    value.Contains("--", StringComparison.Ordinal) ||
                    value.Contains(";", StringComparison.Ordinal) && value.Contains("DROP", StringComparison.OrdinalIgnoreCase))
                {
                    result.IsValid = false;
                    result.Errors.Add($"SECURITY: Potential injection detected in field '{prop.Name}'");
                }
            }
        }

        private async Task ValidateBusinessLogic(dynamic request, ValidationResult result)
        {
            // Check Amount field if present - must be positive
            var obj = (object)request;
            var amountProp = obj.GetType().GetProperty("Amount");
            if (amountProp != null)
            {
                var amountVal = amountProp.GetValue(obj);
                if (amountVal != null)
                {
                    var amount = Convert.ToDecimal(amountVal);
                    if (amount <= 0)
                    {
                        result.IsValid = false;
                        result.Errors.Add("BUSINESS: Amount must be greater than zero");
                    }
                    if (amount > 10_000_000_000m)
                    {
                        result.IsValid = false;
                        result.Errors.Add("BUSINESS: Amount exceeds single-transaction cap of 10 billion");
                    }
                }
            }
        }

        private async Task ValidateCompliance(dynamic request, ValidationResult result)
        {
            // Check Currency field against known sanctioned / unsupported currencies
            var obj = (object)request;
            var currencyProp = obj.GetType().GetProperty("Currency");
            if (currencyProp != null)
            {
                var currency = currencyProp.GetValue(obj) as string;
                if (!string.IsNullOrEmpty(currency))
                {
                    var unsupported = new[] { "KPW", "IRR" };
                    if (unsupported.Contains(currency.ToUpperInvariant()))
                    {
                        result.IsValid = false;
                        result.Errors.Add($"COMPLIANCE: Currency '{currency}' is not supported due to sanctions");
                    }
                }
            }
        }

        private async Task ValidateResponseStructure(dynamic response, ValidationResult result)
        {
            if (response is null)
            {
                result.IsValid = false;
                result.Errors.Add("RESPONSE_STRUCTURE: Response is null");
                return;
            }

            var obj = (object)response;
            var successProp = obj.GetType().GetProperty("Success") ?? obj.GetType().GetProperty("IsSuccessful");
            if (successProp == null)
            {
                // Not all responses have Success - only warn at debug level
                _logger.LogDebug("Response type {Type} does not have a Success property", obj.GetType().Name);
            }
        }

        private async Task ValidateDataIntegrity(dynamic response, ValidationResult result)
        {
            var obj = (object)response;
            var props = obj.GetType().GetProperties(System.Reflection.BindingFlags.Public | System.Reflection.BindingFlags.Instance);

            foreach (var prop in props)
            {
                if (prop.PropertyType != typeof(string)) continue;
                var value = prop.GetValue(obj) as string;
                // Flag fields named *Id or *Reference that are non-null but suspiciously short
                if (value != null && (prop.Name.EndsWith("Id") || prop.Name.EndsWith("Reference"))
                    && value.Length > 0 && value.Length < 3)
                {
                    result.Errors.Add($"DATA_INTEGRITY: Field '{prop.Name}' value '{value}' appears truncated");
                    // Non-fatal - don't set IsValid = false
                }
            }
        }

        private List<BusinessRule> GetBusinessRules(string ruleSet)
        {
            var ruleSets = new Dictionary<string, List<BusinessRule>>
            {
                {
                    "TRANSFER", new List<BusinessRule>
                    {
                        new BusinessRule { Name = "MinimumAmount", Description = "Minimum transfer amount" },
                        new BusinessRule { Name = "MaximumAmount", Description = "Maximum transfer amount" },
                        new BusinessRule { Name = "DailyLimit", Description = "Daily transfer limit" },
                        new BusinessRule { Name = "ComplianceCheck", Description = "Compliance validation" }
                    }
                },
                {
                    "VAULT", new List<BusinessRule>
                    {
                        new BusinessRule { Name = "VaultBalance", Description = "Sufficient vault balance" },
                        new BusinessRule { Name = "VaultStatus", Description = "Vault must be active" },
                        new BusinessRule { Name = "VaultPermissions", Description = "User has vault access" }
                    }
                },
                {
                    "SETTLEMENT", new List<BusinessRule>
                    {
                        new BusinessRule { Name = "SettlementWindow", Description = "Within settlement window" },
                        new BusinessRule { Name = "LiquidityCheck", Description = "Sufficient liquidity" }
                    }
                }
            };

            return ruleSets.ContainsKey(ruleSet) ? ruleSets[ruleSet] : new List<BusinessRule>();
        }

        private async Task<bool> EvaluateRule(BusinessRule rule, dynamic data)
        {
            if (rule.Evaluate != null)
            {
                try { return rule.Evaluate((object)data); }
                catch (Exception ex)
                {
                    _logger.LogWarning(ex, "Business rule '{RuleName}' threw during evaluation", rule.Name);
                    return false;
                }
            }

            // Built-in rule evaluation by name
            var obj = (object)data;
            return rule.Name switch
            {
                "MinimumAmount" => GetDecimalProperty(obj, "Amount") >= 0.01m,
                "MaximumAmount" => GetDecimalProperty(obj, "Amount") <= 1_000_000_000m,
                "DailyLimit"    => GetDecimalProperty(obj, "Amount") <= 50_000_000m,
                "VaultBalance"  => GetDecimalProperty(obj, "Balance") >= GetDecimalProperty(obj, "Amount"),
                "VaultStatus"   => GetStringProperty(obj, "Status") == "ACTIVE",
                _               => true // Unknown rules pass by default
            };
        }

        private static decimal GetDecimalProperty(object obj, string name)
        {
            var prop = obj.GetType().GetProperty(name);
            if (prop == null) return 0m;
            try { return Convert.ToDecimal(prop.GetValue(obj)); } catch { return 0m; }
        }

        private static string GetStringProperty(object obj, string name)
        {
            var prop = obj.GetType().GetProperty(name);
            return prop?.GetValue(obj) as string ?? string.Empty;
        }
    }

    public class BusinessRule
    {
        public string Name { get; set; }
        public string Description { get; set; }
        public Func<dynamic, bool> Evaluate { get; set; }
    }
}
