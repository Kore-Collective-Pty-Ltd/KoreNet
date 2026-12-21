using global::Common.Fabric.Audit;

namespace KoreNet.API.Services
{
    public interface ISwiftErrorMapperService
    {
        SwiftErrorMapping? GetErrorMapping(string errorCode);
        List<SwiftErrorMapping> GetAllErrorMappings();
        string GetActionableGuidance(string errorCode);
    }

    public class SwiftErrorMapperService : ISwiftErrorMapperService
    {
        private readonly ILogger<SwiftErrorMapperService> _logger;
        private readonly IAuditTrail _auditTrail;

        private static readonly Dictionary<string, SwiftErrorMapping> ErrorMappings = new()
        {
            {
                "T27",
                new SwiftErrorMapping
                {
                    Code = "T27",
                    Category = "Transaction",
                    Meaning = "Invalid BIC",
                    Description = "The BIC (Bank Identifier Code) provided is invalid or not recognized in the SWIFT network",
                    InternalAction = "Revalidate destination bank BIC",
                    UserAction = "Verify the beneficiary bank's BIC code with the recipient",
                    Severity = ErrorSeverity.High,
                    IsRetryable = true,
                    RetryStrategy = "Update BIC and resubmit"
                }
            },
            {
                "T44",
                new SwiftErrorMapping
                {
                    Code = "T44",
                    Category = "Transaction",
                    Meaning = "Missing mandatory field",
                    Description = "One or more mandatory fields are missing from the SWIFT message",
                    InternalAction = "Check XML tag path and ensure all required fields are populated",
                    UserAction = "Complete all required payment information",
                    Severity = ErrorSeverity.High,
                    IsRetryable = true,
                    RetryStrategy = "Add missing fields and resubmit"
                }
            },
            {
                "T51",
                new SwiftErrorMapping
                {
                    Code = "T51",
                    Category = "Transaction",
                    Meaning = "Invalid field format",
                    Description = "A field contains data in an incorrect format",
                    InternalAction = "Validate field format against ISO 20022 schema",
                    UserAction = "Correct the format of the specified field",
                    Severity = ErrorSeverity.Medium,
                    IsRetryable = true,
                    RetryStrategy = "Reformat field data and resubmit"
                }
            },
            {
                "T52",
                new SwiftErrorMapping
                {
                    Code = "T52",
                    Category = "Transaction",
                    Meaning = "Field length exceeded",
                    Description = "A field contains more characters than allowed",
                    InternalAction = "Truncate or abbreviate field content",
                    UserAction = "Reduce the length of the specified field",
                    Severity = ErrorSeverity.Medium,
                    IsRetryable = true,
                    RetryStrategy = "Shorten field content and resubmit"
                }
            },

            {
                "N12",
                new SwiftErrorMapping
                {
                    Code = "N12",
                    Category = "Network",
                    Meaning = "Invalid currency",
                    Description = "The currency code is not valid or not supported",
                    InternalAction = "Fix currency code to ISO 4217 standard",
                    UserAction = "Verify the currency code is correct",
                    Severity = ErrorSeverity.High,
                    IsRetryable = true,
                    RetryStrategy = "Correct currency code and resubmit"
                }
            },
            {
                "N24",
                new SwiftErrorMapping
                {
                    Code = "N24",
                    Category = "Network",
                    Meaning = "Duplicate message",
                    Description = "A message with the same reference has already been sent",
                    InternalAction = "Generate new unique message reference",
                    UserAction = "Use a different transaction reference",
                    Severity = ErrorSeverity.Medium,
                    IsRetryable = true,
                    RetryStrategy = "Generate new reference and resubmit"
                }
            },
            {
                "N50",
                new SwiftErrorMapping
                {
                    Code = "N50",
                    Category = "Network",
                    Meaning = "Network timeout",
                    Description = "The SWIFT network did not respond within the timeout period",
                    InternalAction = "Retry with exponential backoff",
                    UserAction = "Wait and retry the transaction",
                    Severity = ErrorSeverity.Medium,
                    IsRetryable = true,
                    RetryStrategy = "Retry after 30 seconds"
                }
            },

            {
                "D54",
                new SwiftErrorMapping
                {
                    Code = "D54",
                    Category = "Delivery",
                    Meaning = "Account closed",
                    Description = "The beneficiary account has been closed",
                    InternalAction = "Notify sender and stop retry attempts",
                    UserAction = "Contact beneficiary for updated account details",
                    Severity = ErrorSeverity.Critical,
                    IsRetryable = false,
                    RetryStrategy = "Do not retry - requires new account information"
                }
            },
            {
                "D55",
                new SwiftErrorMapping
                {
                    Code = "D55",
                    Category = "Delivery",
                    Meaning = "Account blocked",
                    Description = "The beneficiary account is blocked or frozen",
                    InternalAction = "Notify sender and escalate to compliance",
                    UserAction = "Contact beneficiary bank for account status",
                    Severity = ErrorSeverity.Critical,
                    IsRetryable = false,
                    RetryStrategy = "Do not retry - requires account unblocking"
                }
            },
            {
                "D56",
                new SwiftErrorMapping
                {
                    Code = "D56",
                    Category = "Delivery",
                    Meaning = "Invalid account number",
                    Description = "The account number format is invalid or account does not exist",
                    InternalAction = "Validate account number format",
                    UserAction = "Verify the beneficiary account number",
                    Severity = ErrorSeverity.High,
                    IsRetryable = true,
                    RetryStrategy = "Correct account number and resubmit"
                }
            },

            {
                "C01",
                new SwiftErrorMapping
                {
                    Code = "C01",
                    Category = "Compliance",
                    Meaning = "Sanctions screening failure",
                    Description = "Transaction failed sanctions screening (OFAC, UN, EU)",
                    InternalAction = "Escalate to compliance team immediately",
                    UserAction = "Contact compliance department",
                    Severity = ErrorSeverity.Critical,
                    IsRetryable = false,
                    RetryStrategy = "Do not retry - requires compliance review"
                }
            },
            {
                "C02",
                new SwiftErrorMapping
                {
                    Code = "C02",
                    Category = "Compliance",
                    Meaning = "AML check failed",
                    Description = "Transaction failed anti-money laundering checks",
                    InternalAction = "Escalate to AML team for review",
                    UserAction = "Provide additional documentation",
                    Severity = ErrorSeverity.Critical,
                    IsRetryable = false,
                    RetryStrategy = "Do not retry - requires AML clearance"
                }
            },
            {
                "C03",
                new SwiftErrorMapping
                {
                    Code = "C03",
                    Category = "Compliance",
                    Meaning = "KYC information missing",
                    Description = "Know Your Customer information is incomplete or missing",
                    InternalAction = "Request KYC documentation from customer",
                    UserAction = "Provide required KYC documents",
                    Severity = ErrorSeverity.High,
                    IsRetryable = true,
                    RetryStrategy = "Submit KYC documents and resubmit"
                }
            },

            {
                "A01",
                new SwiftErrorMapping
                {
                    Code = "A01",
                    Category = "Amount",
                    Meaning = "Insufficient funds",
                    Description = "The debtor account has insufficient funds for the transaction",
                    InternalAction = "Notify sender of insufficient balance",
                    UserAction = "Ensure sufficient funds are available",
                    Severity = ErrorSeverity.High,
                    IsRetryable = true,
                    RetryStrategy = "Fund account and resubmit"
                }
            },
            {
                "A02",
                new SwiftErrorMapping
                {
                    Code = "A02",
                    Category = "Amount",
                    Meaning = "Amount exceeds limit",
                    Description = "Transaction amount exceeds the allowed limit",
                    InternalAction = "Check transaction limits and split if necessary",
                    UserAction = "Reduce amount or request limit increase",
                    Severity = ErrorSeverity.Medium,
                    IsRetryable = true,
                    RetryStrategy = "Split into multiple transactions or request approval"
                }
            },
            {
                "A03",
                new SwiftErrorMapping
                {
                    Code = "A03",
                    Category = "Amount",
                    Meaning = "Invalid amount format",
                    Description = "The amount format does not comply with ISO 20022 standards",
                    InternalAction = "Reformat amount to correct precision",
                    UserAction = "Verify amount format",
                    Severity = ErrorSeverity.Medium,
                    IsRetryable = true,
                    RetryStrategy = "Correct amount format and resubmit"
                }
            },

            {
                "R01",
                new SwiftErrorMapping
                {
                    Code = "R01",
                    Category = "Routing",
                    Meaning = "No routing path found",
                    Description = "Unable to find a routing path to the destination bank",
                    InternalAction = "Check correspondent banking relationships",
                    UserAction = "Verify beneficiary bank details",
                    Severity = ErrorSeverity.High,
                    IsRetryable = true,
                    RetryStrategy = "Use alternative correspondent bank"
                }
            },
            {
                "R02",
                new SwiftErrorMapping
                {
                    Code = "R02",
                    Category = "Routing",
                    Meaning = "Correspondent bank unavailable",
                    Description = "The correspondent bank is temporarily unavailable",
                    InternalAction = "Retry with alternative correspondent",
                    UserAction = "Wait and retry",
                    Severity = ErrorSeverity.Medium,
                    IsRetryable = true,
                    RetryStrategy = "Retry after 1 hour or use alternative route"
                }
            },

            {
                "S01",
                new SwiftErrorMapping
                {
                    Code = "S01",
                    Category = "System",
                    Meaning = "System error",
                    Description = "An internal system error occurred",
                    InternalAction = "Check system logs and escalate to technical team",
                    UserAction = "Contact support",
                    Severity = ErrorSeverity.Critical,
                    IsRetryable = true,
                    RetryStrategy = "Retry after system recovery"
                }
            },
            {
                "S02",
                new SwiftErrorMapping
                {
                    Code = "S02",
                    Category = "System",
                    Meaning = "Service unavailable",
                    Description = "The SWIFT service is temporarily unavailable",
                    InternalAction = "Monitor service status and retry when available",
                    UserAction = "Wait for service restoration",
                    Severity = ErrorSeverity.High,
                    IsRetryable = true,
                    RetryStrategy = "Retry after 15 minutes"
                }
            }
        };

        public SwiftErrorMapperService(
            ILogger<SwiftErrorMapperService> logger,
            IAuditTrail auditTrail)
        {
            _logger = logger;
            _auditTrail = auditTrail;
        }

        public SwiftErrorMapping? GetErrorMapping(string errorCode)
        {
            if (string.IsNullOrWhiteSpace(errorCode))
                return null;

            var code = errorCode.ToUpperInvariant();

            if (ErrorMappings.TryGetValue(code, out var mapping))
            {
                _logger.LogInformation("Retrieved error mapping for code: {ErrorCode}", code);
                return mapping;
            }

            _logger.LogWarning("No error mapping found for code: {ErrorCode}", code);
            return null;
        }

        public List<SwiftErrorMapping> GetAllErrorMappings()
        {
            return ErrorMappings.Values.OrderBy(m => m.Code).ToList();
        }

        public string GetActionableGuidance(string errorCode)
        {
            var mapping = GetErrorMapping(errorCode);

            if (mapping == null)
            {
                return $"Unknown error code: {errorCode}. Please contact support for assistance.";
            }

            var guidance = $"Error {mapping.Code} - {mapping.Meaning}\n\n";
            guidance += $"Description: {mapping.Description}\n\n";
            guidance += $"Severity: {mapping.Severity}\n";
            guidance += $"Category: {mapping.Category}\n\n";
            guidance += $"Action Required: {mapping.UserAction}\n";
            guidance += $"Internal Action: {mapping.InternalAction}\n\n";

            if (mapping.IsRetryable)
            {
                guidance += $"✓ This error is retryable\n";
                guidance += $"Retry Strategy: {mapping.RetryStrategy}\n";
            }
            else
            {
                guidance += $"✗ This error is NOT retryable\n";
                guidance += $"Resolution Required: {mapping.RetryStrategy}\n";
            }

            return guidance;
        }
    }

    public class SwiftErrorMapping
    {
        public string Code { get; set; } = string.Empty;
        public string Category { get; set; } = string.Empty;
        public string Meaning { get; set; } = string.Empty;
        public string Description { get; set; } = string.Empty;
        public string InternalAction { get; set; } = string.Empty;
        public string UserAction { get; set; } = string.Empty;
        public ErrorSeverity Severity { get; set; }
        public bool IsRetryable { get; set; }
        public string RetryStrategy { get; set; } = string.Empty;
    }

    public enum ErrorSeverity
    {
        Low,
        Medium,
        High,
        Critical
    }
}
