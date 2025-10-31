using System;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;

namespace KoreNet.API.Services
{
    public static class LogSanitizer
    {
        public static string MaskEmail(string? email)
        {
            if (string.IsNullOrEmpty(email))
                return "[REDACTED]";

            var atIndex = email.IndexOf('@');
            if (atIndex <= 0)
                return "[REDACTED]";

            var localPart = email.Substring(0, atIndex);
            var domain = email.Substring(atIndex);

            if (localPart.Length <= 2)
                return $"**{domain}";

            return $"{localPart.Substring(0, 2)}***{domain}";
        }

        public static string MaskAccountNumber(string? accountNumber)
        {
            if (string.IsNullOrEmpty(accountNumber))
                return "[REDACTED]";

            if (accountNumber.Length <= 4)
                return "****";

            return $"****{accountNumber.Substring(accountNumber.Length - 4)}";
        }

        public static string MaskVaultId(string? vaultId)
        {
            if (string.IsNullOrEmpty(vaultId))
                return "[REDACTED]";

            if (vaultId.Length <= 4)
                return "****";

            return $"****{vaultId.Substring(vaultId.Length - 4)}";
        }

        public static string SanitizeForLog(string? input)
        {
            if (string.IsNullOrEmpty(input))
                return string.Empty;

            var sanitized = input
                .Replace("\r", "")
                .Replace("\n", " ")
                .Replace("\t", " ");

            sanitized = Regex.Replace(sanitized, @"[^\x20-\x7E]", "");

            if (sanitized.Length > 500)
                sanitized = sanitized.Substring(0, 500) + "...";

            return sanitized;
        }

        public static string MaskBeneficiaryName(string? name)
        {
            if (string.IsNullOrEmpty(name))
                return "[REDACTED]";

            var parts = name.Split(' ', StringSplitOptions.RemoveEmptyEntries);
            if (parts.Length == 0)
                return "[REDACTED]";

            if (parts.Length == 1)
                return $"{parts[0].Substring(0, Math.Min(2, parts[0].Length))}***";

            return $"{parts[0].Substring(0, Math.Min(2, parts[0].Length))}*** {parts[parts.Length - 1].Substring(0, 1)}***";
        }

        public static string MaskAddress(string? address)
        {
            if (string.IsNullOrEmpty(address))
                return "[REDACTED]";

            if (address.Length <= 8)
                return "****";

            return $"{address.Substring(0, 4)}...{address.Substring(address.Length - 4)}";
        }

        public static string MaskTxHash(string? txHash)
        {
            if (string.IsNullOrEmpty(txHash))
                return "[REDACTED]";

            if (txHash.Length <= 8)
                return "****";

            return $"{txHash.Substring(0, 6)}...{txHash.Substring(txHash.Length - 6)}";
        }

        public static string Hash(string? input)
        {
            if (string.IsNullOrEmpty(input))
                return "[REDACTED]";

            using (var sha256 = SHA256.Create())
            {
                var bytes = Encoding.UTF8.GetBytes(input);
                var hash = sha256.ComputeHash(bytes);
                return BitConverter.ToString(hash).Replace("-", "").Substring(0, 16).ToLower();
            }
        }
    }
}
