using KoreNet.API.Models.ISO20022;
using System.Text.RegularExpressions;
using global::Common.Fabric.Audit;

namespace KoreNet.API.Services
{
    public interface IISO20022ValidationService
    {
        Task<ValidationResult> ValidatePaymentRequestAsync(ISO20022PaymentRequest request);
        bool ValidateBIC(string bic);
        bool ValidateCurrency(string currency);
        bool ValidateCountry(string country);
        bool ValidateUETR(string uetr);
        bool ValidateIBAN(string iban);
        string GenerateUETR();
    }

    public class ISO20022ValidationService : IISO20022ValidationService
    {
        private readonly ILogger<ISO20022ValidationService> _logger;
        private readonly IAuditTrail _auditTrail;

        private static readonly Regex BicRegex = new Regex(@"^[A-Z]{6}[A-Z0-9]{2}([A-Z0-9]{3})?$", RegexOptions.Compiled);
        
        private static readonly Regex CurrencyRegex = new Regex(@"^[A-Z]{3}$", RegexOptions.Compiled);
        
        private static readonly Regex CountryRegex = new Regex(@"^[A-Z]{2}$", RegexOptions.Compiled);
        
        private static readonly Regex UetrRegex = new Regex(@"^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$", RegexOptions.Compiled | RegexOptions.IgnoreCase);
        
        private static readonly Regex IbanRegex = new Regex(@"^[A-Z]{2}[0-9]{2}[A-Z0-9]{1,30}$", RegexOptions.Compiled);

        private static readonly HashSet<string> SupportedCurrencies = new HashSet<string>
        {
            "USD", "EUR", "GBP", "JPY", "CHF", "CAD", "AUD", "NZD", "SEK", "NOK", "DKK",
            "ZAR", "CNY", "HKD", "SGD", "INR", "BRL", "MXN", "AED", "SAR", "KWD", "QAR",
            "OMR", "BHD", "JOD", "EGP", "MAD", "TND", "KES", "NGN", "GHS", "UGX", "TZS"
        };

        private static readonly HashSet<string> SupportedCountries = new HashSet<string>
        {
            "US", "GB", "DE", "FR", "IT", "ES", "NL", "BE", "CH", "AT", "SE", "NO", "DK", "FI",
            "IE", "PT", "GR", "PL", "CZ", "HU", "RO", "BG", "HR", "SI", "SK", "LT", "LV", "EE",
            "ZA", "CN", "JP", "HK", "SG", "AU", "NZ", "CA", "MX", "BR", "AR", "CL", "CO", "PE",
            "AE", "SA", "KW", "QA", "OM", "BH", "JO", "EG", "MA", "TN", "KE", "NG", "GH", "UG", "TZ"
        };

        public ISO20022ValidationService(
            ILogger<ISO20022ValidationService> logger,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _auditTrail = auditTrail;
        }

        public async Task<ValidationResult> ValidatePaymentRequestAsync(ISO20022PaymentRequest request)
        {
            var result = new ValidationResult
            {
                IsValid = true,
                Errors = new List<string>(),
                Warnings = new List<string>()
            };

            try
            {
                if (string.IsNullOrWhiteSpace(request.EndToEndId))
                {
                    result.Errors.Add("EndToEndId is required");
                    result.IsValid = false;
                }
                else if (request.EndToEndId.Length > 35)
                {
                    result.Errors.Add("EndToEndId must not exceed 35 characters");
                    result.IsValid = false;
                }

                if (string.IsNullOrWhiteSpace(request.InstructionId))
                {
                    result.Errors.Add("InstructionId is required");
                    result.IsValid = false;
                }
                else if (request.InstructionId.Length > 35)
                {
                    result.Errors.Add("InstructionId must not exceed 35 characters");
                    result.IsValid = false;
                }

                if (string.IsNullOrWhiteSpace(request.UETR))
                {
                    request.UETR = GenerateUETR();
                    result.Warnings.Add($"UETR was auto-generated: {request.UETR}");
                }
                else if (!ValidateUETR(request.UETR))
                {
                    result.Errors.Add("UETR must be a valid UUID v4 format");
                    result.IsValid = false;
                }

                if (request.Amount <= 0)
                {
                    result.Errors.Add("Amount must be greater than zero");
                    result.IsValid = false;
                }
                else if (request.Amount > 999999999999.99m)
                {
                    result.Errors.Add("Amount exceeds maximum allowed value");
                    result.IsValid = false;
                }

                var decimalPlaces = BitConverter.GetBytes(decimal.GetBits(request.Amount)[3])[2];
                if (decimalPlaces > 2 && request.Currency != "JPY" && request.Currency != "KRW")
                {
                    result.Errors.Add($"Amount precision must not exceed 2 decimal places for {request.Currency}");
                    result.IsValid = false;
                }

                if (!ValidateCurrency(request.Currency))
                {
                    result.Errors.Add($"Invalid currency format: {request.Currency}");
                    result.IsValid = false;
                }
                else if (!SupportedCurrencies.Contains(request.Currency))
                {
                    result.Warnings.Add($"Currency {request.Currency} is not in the standard supported list");
                }

                var debtorValidation = ValidateParty(request.Debtor, "Debtor");
                result.Errors.AddRange(debtorValidation.Errors);
                result.Warnings.AddRange(debtorValidation.Warnings);
                if (!debtorValidation.IsValid)
                {
                    result.IsValid = false;
                }

                var creditorValidation = ValidateParty(request.Creditor, "Creditor");
                result.Errors.AddRange(creditorValidation.Errors);
                result.Warnings.AddRange(creditorValidation.Warnings);
                if (!creditorValidation.IsValid)
                {
                    result.IsValid = false;
                }

                if (!string.IsNullOrWhiteSpace(request.RemittanceInformation) && request.RemittanceInformation.Length > 140)
                {
                    result.Errors.Add("Remittance information must not exceed 140 characters");
                    result.IsValid = false;
                }

                await _auditTrail.LogAsync("ISO20022ValidationCompleted", new
                {
                    endToEndId = request.EndToEndId,
                    uetr = request.UETR,
                    isValid = result.IsValid,
                    errorCount = result.Errors.Count,
                    warningCount = result.Warnings.Count
                });

                return result;
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error validating ISO20022 payment request");
                result.IsValid = false;
                result.Errors.Add($"Validation error: {ex.Message}");
                return result;
            }
        }

        private ValidationResult ValidateParty(PartyDetails party, string partyType)
        {
            var result = new ValidationResult
            {
                IsValid = true,
                Errors = new List<string>(),
                Warnings = new List<string>()
            };

            if (string.IsNullOrWhiteSpace(party.Name))
            {
                result.Errors.Add($"{partyType} name is required");
                result.IsValid = false;
            }
            else if (party.Name.Length > 140)
            {
                result.Errors.Add($"{partyType} name must not exceed 140 characters");
                result.IsValid = false;
            }

            if (!ValidateBIC(party.BIC))
            {
                result.Errors.Add($"{partyType} BIC format is invalid: {party.BIC}");
                result.IsValid = false;
            }

            if (!ValidateCountry(party.Country))
            {
                result.Errors.Add($"{partyType} country code is invalid: {party.Country}");
                result.IsValid = false;
            }
            else if (!SupportedCountries.Contains(party.Country))
            {
                result.Warnings.Add($"{partyType} country {party.Country} is not in the standard supported list");
            }

            if (string.IsNullOrWhiteSpace(party.IBAN) && string.IsNullOrWhiteSpace(party.AccountNumber))
            {
                result.Errors.Add($"{partyType} must have either IBAN or account number");
                result.IsValid = false;
            }

            if (!string.IsNullOrWhiteSpace(party.IBAN) && !ValidateIBAN(party.IBAN))
            {
                result.Errors.Add($"{partyType} IBAN format is invalid: {party.IBAN}");
                result.IsValid = false;
            }

            if (!string.IsNullOrWhiteSpace(party.AddressLine1) && party.AddressLine1.Length > 70)
            {
                result.Errors.Add($"{partyType} address line 1 must not exceed 70 characters");
                result.IsValid = false;
            }

            if (!string.IsNullOrWhiteSpace(party.AddressLine2) && party.AddressLine2.Length > 70)
            {
                result.Errors.Add($"{partyType} address line 2 must not exceed 70 characters");
                result.IsValid = false;
            }

            return result;
        }

        public bool ValidateBIC(string bic)
        {
            if (string.IsNullOrWhiteSpace(bic))
                return false;

            return BicRegex.IsMatch(bic.ToUpperInvariant());
        }

        public bool ValidateCurrency(string currency)
        {
            if (string.IsNullOrWhiteSpace(currency))
                return false;

            return CurrencyRegex.IsMatch(currency.ToUpperInvariant());
        }

        public bool ValidateCountry(string country)
        {
            if (string.IsNullOrWhiteSpace(country))
                return false;

            return CountryRegex.IsMatch(country.ToUpperInvariant());
        }

        public bool ValidateUETR(string uetr)
        {
            if (string.IsNullOrWhiteSpace(uetr))
                return false;

            return UetrRegex.IsMatch(uetr);
        }

        public bool ValidateIBAN(string iban)
        {
            if (string.IsNullOrWhiteSpace(iban))
                return false;

            return IbanRegex.IsMatch(iban.ToUpperInvariant());
        }

        public string GenerateUETR()
        {
            return $"ID-{DateTime.UtcNow:yyyyMMddHHmmss}".ToLowerInvariant();
        }
    }

    public class ValidationResult
    {
        public bool IsValid { get; set; }
        public List<string> Errors { get; set; } = new();
        public List<string> Warnings { get; set; } = new();
    }
}
