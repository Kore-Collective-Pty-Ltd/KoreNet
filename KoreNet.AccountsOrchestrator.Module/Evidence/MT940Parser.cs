using System.Globalization;
using System.Text.RegularExpressions;
using KoreNet.AccountsOrchestrator.Module.Interfaces;
using KoreNet.AccountsOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreNet.AccountsOrchestrator.Module.Evidence;

public class MT940Parser : IMT940Parser
{
    private readonly ILogger<MT940Parser> _logger;

    public MT940Parser(ILogger<MT940Parser> logger)
    {
        _logger = logger;
    }

    public MT940Statement Parse(string rawMessage)
    {
        if (!TryParse(rawMessage, out var statement, out var error))
        {
            throw new InvalidOperationException($"Failed to parse MT940: {error}");
        }
        return statement!;
    }

    public bool TryParse(string rawMessage, out MT940Statement? statement, out string? error)
    {
        statement = null;
        error = null;

        try
        {
            statement = new MT940Statement { RawMessage = rawMessage };
            var lines = rawMessage.Split(new[] { "\r\n", "\r", "\n" }, StringSplitOptions.None);
            var currentField = string.Empty;
            var fieldContent = new List<string>();

            foreach (var line in lines)
            {
                if (line.StartsWith(":"))
                {
                    if (!string.IsNullOrEmpty(currentField))
                    {
                        ProcessField(statement, currentField, string.Join("\n", fieldContent));
                    }
                    
                    var colonIndex = line.IndexOf(':', 1);
                    if (colonIndex > 0)
                    {
                        currentField = line.Substring(1, colonIndex - 1);
                        fieldContent = new List<string> { line.Substring(colonIndex + 1) };
                    }
                }
                else if (!string.IsNullOrWhiteSpace(line))
                {
                    fieldContent.Add(line);
                }
            }

            if (!string.IsNullOrEmpty(currentField))
            {
                ProcessField(statement, currentField, string.Join("\n", fieldContent));
            }

            _logger.LogInformation("Successfully parsed MT940 statement with {TransactionCount} transactions", 
                statement.Transactions.Count);
            return true;
        }
        catch (Exception ex)
        {
            error = ex.Message;
            _logger.LogError(ex, "Failed to parse MT940 statement");
            return false;
        }
    }

    private void ProcessField(MT940Statement statement, string fieldTag, string content)
    {
        switch (fieldTag)
        {
            case "20":
                statement.TransactionReferenceNumber = content.Trim();
                break;
            case "21":
                statement.RelatedReference = content.Trim();
                break;
            case "25":
                statement.AccountIdentification = content.Trim();
                break;
            case "28C":
                statement.StatementNumber = content.Trim();
                break;
            case "60F":
            case "60M":
                statement.OpeningBalance = ParseBalance(content);
                break;
            case "61":
                var transaction = ParseTransaction(content);
                if (transaction != null)
                {
                    statement.Transactions.Add(transaction);
                }
                break;
            case "86":
                if (statement.Transactions.Count > 0)
                {
                    var lastTransaction = statement.Transactions[^1];
                    lastTransaction.InformationToAccountOwner = content.Trim();
                }
                break;
            case "62F":
            case "62M":
                statement.ClosingBalance = ParseBalance(content);
                break;
            case "64":
                statement.ClosingAvailableBalance = ParseBalance(content);
                break;
        }
    }

    private MT940Balance ParseBalance(string content)
    {
        var balance = new MT940Balance();
        
        if (content.Length < 15)
            return balance;

        balance.DebitCredit = content[0].ToString();
        
        if (DateTime.TryParseExact(content.Substring(1, 6), "yyMMdd", 
            CultureInfo.InvariantCulture, DateTimeStyles.None, out var date))
        {
            balance.Date = date;
        }

        balance.Currency = content.Substring(7, 3);

        var amountStr = content.Substring(10).Replace(",", ".");
        if (decimal.TryParse(amountStr, NumberStyles.Any, CultureInfo.InvariantCulture, out var amount))
        {
            balance.Amount = amount;
        }

        return balance;
    }

    private MT940Transaction? ParseTransaction(string content)
    {
        if (content.Length < 16)
            return null;

        var transaction = new MT940Transaction();

        if (DateTime.TryParseExact(content.Substring(0, 6), "yyMMdd", 
            CultureInfo.InvariantCulture, DateTimeStyles.None, out var valueDate))
        {
            transaction.ValueDate = valueDate;
        }

        var offset = 6;
        if (content.Length > 10 && char.IsDigit(content[6]))
        {
            if (DateTime.TryParseExact(content.Substring(6, 4), "MMdd", 
                CultureInfo.InvariantCulture, DateTimeStyles.None, out var entryDate))
            {
                transaction.EntryDate = new DateTime(transaction.ValueDate.Year, entryDate.Month, entryDate.Day);
            }
            offset = 10;
        }

        transaction.DebitCredit = content[offset].ToString();
        offset++;

        if (content[offset] == 'R')
        {
            transaction.FundsCode = "R";
            offset++;
        }

        var amountMatch = Regex.Match(content.Substring(offset), @"^(\d+[,.]?\d*)");
        if (amountMatch.Success)
        {
            var amountStr = amountMatch.Groups[1].Value.Replace(",", ".");
            if (decimal.TryParse(amountStr, NumberStyles.Any, CultureInfo.InvariantCulture, out var amount))
            {
                transaction.Amount = amount;
            }
            offset += amountMatch.Length;
        }

        if (content.Length > offset + 4)
        {
            transaction.TransactionType = content.Substring(offset, 4);
            offset += 4;
        }

        var referenceMatch = Regex.Match(content.Substring(offset), @"^([^\s/]+)");
        if (referenceMatch.Success)
        {
            transaction.Reference = referenceMatch.Groups[1].Value;
            offset += referenceMatch.Length;
        }

        if (content.Length > offset && content[offset] == '/')
        {
            offset++;
            var bankRefMatch = Regex.Match(content.Substring(offset), @"^([^\s]+)");
            if (bankRefMatch.Success)
            {
                transaction.BankReference = bankRefMatch.Groups[1].Value;
            }
        }

        return transaction;
    }
}
