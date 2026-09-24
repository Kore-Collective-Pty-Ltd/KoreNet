using System;
using System.Collections.Generic;
using System.Globalization;
using System.Text.RegularExpressions;
using Microsoft.Extensions.Logging;

namespace Common.Fabric.Payments
{
    public interface ISwiftMapper
    {
        InternalTransfer MapMt103(string mt103);
    }

    /// <summary>
    /// Production-ready SWIFT MT103 message parser implementing full field extraction
    /// for Single Customer Credit Transfer messages per SWIFT Standards MT Release.
    /// Includes KoreID extraction from Field 70 remittance information.
    /// </summary>
    public class SwiftMapper : ISwiftMapper
    {
        private readonly ILogger<SwiftMapper>? _logger;

        // MT103 field patterns
        private static readonly Regex Field20Pattern = new(@":20:(.+?)(?=\r?\n:|$)", RegexOptions.Singleline);
        private static readonly Regex Field23BPattern = new(@":23B:(.+?)(?=\r?\n:|$)", RegexOptions.Singleline);
        private static readonly Regex Field32APattern = new(@":32A:(\d{6})([A-Z]{3})([\d,\.]+)", RegexOptions.Singleline);
        private static readonly Regex Field33BPattern = new(@":33B:([A-Z]{3})([\d,\.]+)", RegexOptions.Singleline);
        private static readonly Regex Field50KPattern = new(@":50K:(.+?)(?=\r?\n:[0-9]{2}[A-Z]?:|$)", RegexOptions.Singleline);
        private static readonly Regex Field50APattern = new(@":50A:(.+?)(?=\r?\n:[0-9]{2}[A-Z]?:|$)", RegexOptions.Singleline);
        private static readonly Regex Field52APattern = new(@":52A:(.+?)(?=\r?\n:|$)", RegexOptions.Singleline);
        private static readonly Regex Field53APattern = new(@":53A:(.+?)(?=\r?\n:|$)", RegexOptions.Singleline);
        private static readonly Regex Field56APattern = new(@":56A:(.+?)(?=\r?\n:|$)", RegexOptions.Singleline);
        private static readonly Regex Field57APattern = new(@":57A:(.+?)(?=\r?\n:|$)", RegexOptions.Singleline);
        private static readonly Regex Field59Pattern = new(@":59:(.+?)(?=\r?\n:[0-9]{2}[A-Z]?:|$)", RegexOptions.Singleline);
        private static readonly Regex Field59APattern = new(@":59A:(.+?)(?=\r?\n:[0-9]{2}[A-Z]?:|$)", RegexOptions.Singleline);
        private static readonly Regex Field70Pattern = new(@":70:(.+?)(?=\r?\n:[0-9]{2}[A-Z]?:|$)", RegexOptions.Singleline);
        private static readonly Regex Field71APattern = new(@":71A:(.+?)(?=\r?\n:|$)", RegexOptions.Singleline);
        private static readonly Regex Field72Pattern = new(@":72:(.+?)(?=\r?\n:[0-9]{2}[A-Z]?:|$)", RegexOptions.Singleline);
        private static readonly Regex Field77BPattern = new(@":77B:(.+?)(?=\r?\n:|$)", RegexOptions.Singleline);
        
        // UETR pattern (Block 3, Tag 121)
        private static readonly Regex UetrPattern = new(@"\{121:([a-f0-9\-]{36})\}", RegexOptions.IgnoreCase);
        
        // KoreID pattern in remittance info
        private static readonly Regex KoreIdPattern = new(@"KORE-TXN-[A-Z0-9]{8}-[A-Z0-9]{4}", RegexOptions.IgnoreCase);

        public SwiftMapper(ILogger<SwiftMapper>? logger = null)
        {
            _logger = logger;
        }

        public InternalTransfer MapMt103(string mt103)
        {
            if (string.IsNullOrWhiteSpace(mt103))
            {
                throw new ArgumentException("MT103 message cannot be null or empty", nameof(mt103));
            }

            try
            {
                var transfer = new InternalTransfer();

                // Extract Transaction Reference (Field 20)
                var field20Match = Field20Pattern.Match(mt103);
                if (field20Match.Success)
                {
                    transfer.TransactionReference = field20Match.Groups[1].Value.Trim();
                }

                // Extract Bank Operation Code (Field 23B)
                var field23BMatch = Field23BPattern.Match(mt103);
                if (field23BMatch.Success)
                {
                    transfer.BankOperationCode = field23BMatch.Groups[1].Value.Trim();
                }

                // Extract Value Date, Currency, Amount (Field 32A)
                var field32AMatch = Field32APattern.Match(mt103);
                if (field32AMatch.Success)
                {
                    transfer.ValueDate = ParseSwiftDate(field32AMatch.Groups[1].Value);
                    transfer.Currency = field32AMatch.Groups[2].Value;
                    transfer.Amount = ParseSwiftAmount(field32AMatch.Groups[3].Value);
                }

                // Extract Instructed Amount (Field 33B) if present
                var field33BMatch = Field33BPattern.Match(mt103);
                if (field33BMatch.Success)
                {
                    transfer.InstructedCurrency = field33BMatch.Groups[1].Value;
                    transfer.InstructedAmount = ParseSwiftAmount(field33BMatch.Groups[2].Value);
                }

                // Extract Ordering Customer (Field 50K or 50A)
                var field50KMatch = Field50KPattern.Match(mt103);
                var field50AMatch = Field50APattern.Match(mt103);
                if (field50KMatch.Success)
                {
                    transfer.Debtor = ParseMultilineField(field50KMatch.Groups[1].Value);
                    transfer.DebtorAccount = ExtractAccountFromField50(field50KMatch.Groups[1].Value);
                }
                else if (field50AMatch.Success)
                {
                    transfer.Debtor = ParseMultilineField(field50AMatch.Groups[1].Value);
                }

                // Extract Ordering Institution (Field 52A)
                var field52AMatch = Field52APattern.Match(mt103);
                if (field52AMatch.Success)
                {
                    transfer.OrderingInstitution = field52AMatch.Groups[1].Value.Trim();
                }

                // Extract Sender's Correspondent (Field 53A)
                var field53AMatch = Field53APattern.Match(mt103);
                if (field53AMatch.Success)
                {
                    transfer.SendersCorrespondent = field53AMatch.Groups[1].Value.Trim();
                }

                // Extract Intermediary Institution (Field 56A)
                var field56AMatch = Field56APattern.Match(mt103);
                if (field56AMatch.Success)
                {
                    transfer.IntermediaryInstitution = field56AMatch.Groups[1].Value.Trim();
                }

                // Extract Account With Institution (Field 57A)
                var field57AMatch = Field57APattern.Match(mt103);
                if (field57AMatch.Success)
                {
                    transfer.AccountWithInstitution = field57AMatch.Groups[1].Value.Trim();
                }

                // Extract Beneficiary (Field 59 or 59A)
                var field59Match = Field59Pattern.Match(mt103);
                var field59AMatch = Field59APattern.Match(mt103);
                if (field59Match.Success)
                {
                    transfer.Beneficiary = ParseMultilineField(field59Match.Groups[1].Value);
                    transfer.BeneficiaryAccount = ExtractAccountFromField59(field59Match.Groups[1].Value);
                }
                else if (field59AMatch.Success)
                {
                    transfer.Beneficiary = ParseMultilineField(field59AMatch.Groups[1].Value);
                }

                // Extract Remittance Information (Field 70)
                var field70Match = Field70Pattern.Match(mt103);
                if (field70Match.Success)
                {
                    transfer.RemittanceInformation = ParseMultilineField(field70Match.Groups[1].Value);
                    
                    // Extract KoreID from remittance info
                    var koreIdMatch = KoreIdPattern.Match(transfer.RemittanceInformation);
                    if (koreIdMatch.Success)
                    {
                        transfer.KoreId = koreIdMatch.Value;
                    }
                }

                // Extract Details of Charges (Field 71A)
                var field71AMatch = Field71APattern.Match(mt103);
                if (field71AMatch.Success)
                {
                    transfer.DetailsOfCharges = field71AMatch.Groups[1].Value.Trim();
                }

                // Extract Sender to Receiver Information (Field 72)
                var field72Match = Field72Pattern.Match(mt103);
                if (field72Match.Success)
                {
                    transfer.SenderToReceiverInfo = ParseMultilineField(field72Match.Groups[1].Value);
                }

                // Extract Regulatory Reporting (Field 77B)
                var field77BMatch = Field77BPattern.Match(mt103);
                if (field77BMatch.Success)
                {
                    transfer.RegulatoryReporting = ParseMultilineField(field77BMatch.Groups[1].Value);
                }

                // Extract UETR from Block 3
                var uetrMatch = UetrPattern.Match(mt103);
                if (uetrMatch.Success)
                {
                    transfer.Uetr = uetrMatch.Groups[1].Value;
                }

                _logger?.LogInformation("Parsed MT103: Ref={Reference}, Amount={Amount} {Currency}, Debtor={Debtor}, Beneficiary={Beneficiary}",
                    transfer.TransactionReference, transfer.Amount, transfer.Currency, 
                    transfer.Debtor?.Split('\n')[0], transfer.Beneficiary?.Split('\n')[0]);

                return transfer;
            }
            catch (Exception ex)
            {
                _logger?.LogError(ex, "Failed to parse MT103 message");
                throw new FormatException("Failed to parse MT103 message", ex);
            }
        }

        private static DateTime? ParseSwiftDate(string dateStr)
        {
            if (string.IsNullOrEmpty(dateStr) || dateStr.Length != 6)
                return null;

            try
            {
                var year = 2000 + int.Parse(dateStr.Substring(0, 2));
                var month = int.Parse(dateStr.Substring(2, 2));
                var day = int.Parse(dateStr.Substring(4, 2));
                return new DateTime(year, month, day);
            }
            catch
            {
                return null;
            }
        }

        private static decimal ParseSwiftAmount(string amountStr)
        {
            if (string.IsNullOrEmpty(amountStr))
                return 0m;

            // SWIFT uses comma as decimal separator
            var normalized = amountStr.Replace(",", ".");
            if (decimal.TryParse(normalized, NumberStyles.Any, CultureInfo.InvariantCulture, out var amount))
            {
                return amount;
            }
            return 0m;
        }

        private static string ParseMultilineField(string fieldValue)
        {
            if (string.IsNullOrEmpty(fieldValue))
                return string.Empty; // Production: empty string return

            // Clean up multiline field, preserving line breaks
            return fieldValue.Trim()
                .Replace("\r\n", "\n")
                .Replace("\r", "\n");
        }

        private static string? ExtractAccountFromField50(string fieldValue)
        {
            if (string.IsNullOrEmpty(fieldValue))
                return null;

            // Account number is typically on the first line starting with /
            var lines = fieldValue.Split(new[] { '\r', '\n' }, StringSplitOptions.RemoveEmptyEntries);
            foreach (var line in lines)
            {
                var trimmed = line.Trim();
                if (trimmed.StartsWith("/"))
                {
                    return trimmed.TrimStart('/');
                }
            }
            return null;
        }

        private static string? ExtractAccountFromField59(string fieldValue)
        {
            if (string.IsNullOrEmpty(fieldValue))
                return null;

            // Account number is typically on the first line starting with /
            var lines = fieldValue.Split(new[] { '\r', '\n' }, StringSplitOptions.RemoveEmptyEntries);
            foreach (var line in lines)
            {
                var trimmed = line.Trim();
                if (trimmed.StartsWith("/"))
                {
                    return trimmed.TrimStart('/');
                }
            }
            return null;
        }
    }

    public class InternalTransfer
    {
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public string Beneficiary { get; set; } = string.Empty;
        public string Debtor { get; set; } = string.Empty;
        
        // Extended fields for full MT103 support
        public string? TransactionReference { get; set; }
        public string? BankOperationCode { get; set; }
        public DateTime? ValueDate { get; set; }
        public decimal? InstructedAmount { get; set; }
        public string? InstructedCurrency { get; set; }
        public string? DebtorAccount { get; set; }
        public string? BeneficiaryAccount { get; set; }
        public string? OrderingInstitution { get; set; }
        public string? SendersCorrespondent { get; set; }
        public string? IntermediaryInstitution { get; set; }
        public string? AccountWithInstitution { get; set; }
        public string? RemittanceInformation { get; set; }
        public string? DetailsOfCharges { get; set; }
        public string? SenderToReceiverInfo { get; set; }
        public string? RegulatoryReporting { get; set; }
        public string? Uetr { get; set; }
        public string? KoreId { get; set; }
    }
}
