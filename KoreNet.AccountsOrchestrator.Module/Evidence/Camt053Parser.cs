using System.Xml.Linq;
using KoreNet.AccountsOrchestrator.Module.Interfaces;
using KoreNet.AccountsOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;

namespace KoreNet.AccountsOrchestrator.Module.Evidence;

public class Camt053Parser : ICamt053Parser
{
    private readonly ILogger<Camt053Parser> _logger;
    private static readonly XNamespace Ns = "urn:iso:std:iso:20022:tech:xsd:camt.053.001.02";

    public Camt053Parser(ILogger<Camt053Parser> logger)
    {
        _logger = logger;
    }

    public Camt053Document Parse(string rawXml)
    {
        if (!TryParse(rawXml, out var document, out var error))
        {
            throw new InvalidOperationException($"Failed to parse camt.053: {error}");
        }
        return document!;
    }

    public bool TryParse(string rawXml, out Camt053Document? document, out string? error)
    {
        document = null;
        error = null;

        try
        {
            var xDoc = XDocument.Parse(rawXml);
            document = new Camt053Document { RawXml = rawXml };

            var ns = xDoc.Root?.GetDefaultNamespace() ?? Ns;
            var grpHdr = xDoc.Descendants(ns + "GrpHdr").FirstOrDefault();
            
            if (grpHdr != null)
            {
                document.MessageId = grpHdr.Element(ns + "MsgId")?.Value ?? string.Empty;
                if (DateTime.TryParse(grpHdr.Element(ns + "CreDtTm")?.Value, out var creationDateTime))
                {
                    document.CreationDateTime = creationDateTime;
                }
            }

            foreach (var stmt in xDoc.Descendants(ns + "Stmt"))
            {
                var statement = ParseStatement(stmt, ns);
                document.Statements.Add(statement);
            }

            _logger.LogInformation("Successfully parsed camt.053 document with {StatementCount} statements", 
                document.Statements.Count);
            return true;
        }
        catch (Exception ex)
        {
            error = ex.Message;
            _logger.LogError(ex, "Failed to parse camt.053 document");
            return false;
        }
    }

    private Camt053Statement ParseStatement(XElement stmt, XNamespace ns)
    {
        var statement = new Camt053Statement
        {
            StatementId = stmt.Element(ns + "Id")?.Value ?? string.Empty,
            ElectronicSequenceNumber = stmt.Element(ns + "ElctrncSeqNb")?.Value
        };

        if (DateTime.TryParse(stmt.Element(ns + "CreDtTm")?.Value, out var creationDateTime))
        {
            statement.CreationDateTime = creationDateTime;
        }

        var acct = stmt.Element(ns + "Acct");
        if (acct != null)
        {
            statement.Account = ParseAccount(acct, ns);
        }

        foreach (var bal in stmt.Elements(ns + "Bal"))
        {
            var balance = ParseBalance(bal, ns);
            statement.Balances.Add(balance);
        }

        foreach (var ntry in stmt.Elements(ns + "Ntry"))
        {
            var entry = ParseEntry(ntry, ns);
            statement.Entries.Add(entry);
        }

        return statement;
    }

    private Camt053Account ParseAccount(XElement acct, XNamespace ns)
    {
        var account = new Camt053Account();

        var id = acct.Element(ns + "Id");
        if (id != null)
        {
            account.IBAN = id.Element(ns + "IBAN")?.Value;
            account.OtherId = id.Element(ns + "Othr")?.Element(ns + "Id")?.Value;
        }

        account.Currency = acct.Element(ns + "Ccy")?.Value ?? string.Empty;
        account.OwnerName = acct.Element(ns + "Ownr")?.Element(ns + "Nm")?.Value;
        account.ServicerBIC = acct.Element(ns + "Svcr")?.Element(ns + "FinInstnId")?.Element(ns + "BIC")?.Value;

        return account;
    }

    private Camt053Balance ParseBalance(XElement bal, XNamespace ns)
    {
        var balance = new Camt053Balance
        {
            Type = bal.Element(ns + "Tp")?.Element(ns + "CdOrPrtry")?.Element(ns + "Cd")?.Value ?? string.Empty
        };

        var amt = bal.Element(ns + "Amt");
        if (amt != null)
        {
            if (decimal.TryParse(amt.Value, out var amount))
            {
                balance.Amount = amount;
            }
            balance.Currency = amt.Attribute("Ccy")?.Value ?? string.Empty;
        }

        balance.CreditDebitIndicator = bal.Element(ns + "CdtDbtInd")?.Value ?? string.Empty;

        if (DateTime.TryParse(bal.Element(ns + "Dt")?.Element(ns + "Dt")?.Value, out var date))
        {
            balance.Date = date;
        }

        return balance;
    }

    private Camt053Entry ParseEntry(XElement ntry, XNamespace ns)
    {
        var entry = new Camt053Entry
        {
            EntryReference = ntry.Element(ns + "NtryRef")?.Value,
            CreditDebitIndicator = ntry.Element(ns + "CdtDbtInd")?.Value ?? string.Empty,
            Status = ntry.Element(ns + "Sts")?.Value ?? string.Empty,
            BankTransactionCode = ntry.Element(ns + "BkTxCd")?.Element(ns + "Domn")?.Element(ns + "Cd")?.Value
        };

        var amt = ntry.Element(ns + "Amt");
        if (amt != null)
        {
            if (decimal.TryParse(amt.Value, out var amount))
            {
                entry.Amount = amount;
            }
            entry.Currency = amt.Attribute("Ccy")?.Value ?? string.Empty;
        }

        if (DateTime.TryParse(ntry.Element(ns + "BookgDt")?.Element(ns + "Dt")?.Value, out var bookingDate))
        {
            entry.BookingDate = bookingDate;
        }

        if (DateTime.TryParse(ntry.Element(ns + "ValDt")?.Element(ns + "Dt")?.Value, out var valueDate))
        {
            entry.ValueDate = valueDate;
        }

        foreach (var txDtls in ntry.Descendants(ns + "TxDtls"))
        {
            var details = ParseTransactionDetails(txDtls, ns);
            entry.TransactionDetails.Add(details);
        }

        return entry;
    }

    private Camt053TransactionDetails ParseTransactionDetails(XElement txDtls, XNamespace ns)
    {
        var details = new Camt053TransactionDetails();

        var refs = txDtls.Element(ns + "Refs");
        if (refs != null)
        {
            details.EndToEndId = refs.Element(ns + "EndToEndId")?.Value;
            details.InstructionId = refs.Element(ns + "InstrId")?.Value;
            details.TransactionId = refs.Element(ns + "TxId")?.Value;
        }

        var amt = txDtls.Element(ns + "Amt");
        if (amt != null)
        {
            if (decimal.TryParse(amt.Value, out var amount))
            {
                details.Amount = amount;
            }
            details.Currency = amt.Attribute("Ccy")?.Value;
        }

        var rltdPties = txDtls.Element(ns + "RltdPties");
        if (rltdPties != null)
        {
            details.Debtor = ParseParty(rltdPties.Element(ns + "Dbtr"), rltdPties.Element(ns + "DbtrAcct"), ns);
            details.Creditor = ParseParty(rltdPties.Element(ns + "Cdtr"), rltdPties.Element(ns + "CdtrAcct"), ns);
        }

        details.RemittanceInformation = txDtls.Element(ns + "RmtInf")?.Element(ns + "Ustrd")?.Value;

        return details;
    }

    private Camt053Party? ParseParty(XElement? party, XElement? account, XNamespace ns)
    {
        if (party == null && account == null)
            return null;

        var result = new Camt053Party
        {
            Name = party?.Element(ns + "Nm")?.Value
        };

        if (account != null)
        {
            var id = account.Element(ns + "Id");
            if (id != null)
            {
                result.IBAN = id.Element(ns + "IBAN")?.Value;
                result.OtherId = id.Element(ns + "Othr")?.Element(ns + "Id")?.Value;
            }
        }

        return result;
    }
}
