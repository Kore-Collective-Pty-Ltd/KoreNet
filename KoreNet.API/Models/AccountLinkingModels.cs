using System;

namespace KoreNet.API.Models
{
    public class BankAccountOwnerOnboardingRequest
    {
        public string FullName { get; set; } = string.Empty;
        public string Email { get; set; } = string.Empty;
        public DateTime DateOfBirth { get; set; }
        public string[] BankAccountIds { get; set; } = Array.Empty<string>();
        public string PhoneNumber { get; set; } = string.Empty;
        public string Address { get; set; } = string.Empty;
    }

    public class BankAccountOwnerOnboardingResponse
    {
        public bool Success { get; set; }
        public string UserId { get; set; } = string.Empty;
        public string KoreId { get; set; } = string.Empty;
        public string Email { get; set; } = string.Empty;
        public string ActivationToken { get; set; } = string.Empty;
        public DateTime TokenExpiresAt { get; set; }
        public string ActivationUrl { get; set; } = string.Empty;
        public AccountLinkSummary[] LinkedAccounts { get; set; } = Array.Empty<AccountLinkSummary>();
        public string[] AssignedRoles { get; set; } = Array.Empty<string>();
        public string Message { get; set; } = string.Empty;
    }

    public class AccountLinkSummary
    {
        public string Bank { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string Currency { get; set; } = string.Empty;
        public string Role { get; set; } = string.Empty;
        public string LinkId { get; set; } = string.Empty;
    }

    public class AccountUserLink
    {
        public string LinkId { get; set; } = string.Empty;
        public string UserId { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public string AccountNumber { get; set; } = string.Empty;
        public string Bank { get; set; } = string.Empty;
        public string Role { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public string CreatedBy { get; set; } = string.Empty;
        public bool IsActive { get; set; }
    }

    public class ActivationTokenData
    {
        public string TokenId { get; set; } = string.Empty;
        public string UserId { get; set; } = string.Empty;
        public string Email { get; set; } = string.Empty;
        public string Purpose { get; set; } = "activate_user";
        public DateTime CreatedAt { get; set; }
        public DateTime ExpiresAt { get; set; }
        public bool IsUsed { get; set; }
        public DateTime? UsedAt { get; set; }
    }
}
