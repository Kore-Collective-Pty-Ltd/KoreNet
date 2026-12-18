namespace KoreNet.Correspondent.Infrastructure.Parsing;

using KoreNet.Correspondent.Domain.Enums;
using KoreNet.Correspondent.Domain.Models;
using System.Globalization;
using System.Xml.Linq;

public static class CamtParser
{
    public static MirrorStatement Parse(string xml, string gliId)
    {
        var doc = XDocument.Parse(xml);
        var ns = doc.Root?.GetDefaultNamespace() ?? XNamespace.None;

        var statement = new MirrorStatement
        {
            GliId = gliId,
            Format = StatementFormat.CAMT053,
            RawPayload = xml
        };

        var stmtElement = doc.Descendants(ns + "Stmt").FirstOrDefault()
            ?? doc.Descendants(ns + "Ntfctn").FirstOrDefault();

        if (stmtElement is null)
        {
            return statement;
        }

        statement.Format = stmtElement.Name.LocalName == "Ntfctn" ? StatementFormat.CAMT054 : StatementFormat.CAMT053;

        var acctId = stmtElement.Descendants(ns + "Acct").FirstOrDefault()
            ?.Descendants(ns + "Id").FirstOrDefault()
            ?.Descendants(ns + "IBAN").FirstOrDefault()?.Value
            ?? stmtElement.Descendants(ns + "Acct").FirstOrDefault()
                ?.Descendants(ns + "Id").FirstOrDefault()
                ?.Descendants(ns + "Othr").FirstOrDefault()
                ?.Descendants(ns + "Id").FirstOrDefault()?.Value
            ?? string.Empty;

        statement.AccountIdentifier = acctId;

        var balances = stmtElement.Descendants(ns + "Bal").ToList();
        foreach (var bal in balances)
        {
            var typeCode = bal.Descendants(ns + "Cd").FirstOrDefault()?.Value ?? string.Empty;
            var amtEl = bal.Descendants(ns + "Amt").FirstOrDefault();
            if (amtEl is null) continue;

            var amount = decimal.Parse(amtEl.Value, CultureInfo.InvariantCulture);
            var ccy = amtEl.Attribute("Ccy")?.Value ?? string.Empty;
            var cdtDbt = bal.Descendants(ns + "CdtDbtInd").FirstOrDefault()?.Value ?? "CRDT";

            if (cdtDbt == "DBIT") amount = -amount;

            if (string.IsNullOrEmpty(statement.Currency)) statement.Currency = ccy;

            if (typeCode == "OPBD") statement.OpeningBalance = amount;
            else if (typeCode == "CLBD") statement.ClosingBalance = amount;
        }

        var dtElement = stmtElement.Descendants(ns + "CreDtTm").FirstOrDefault();
        if (dtElement is not null && DateTimeOffset.TryParse(dtElement.Value, CultureInfo.InvariantCulture, DateTimeStyles.None, out var dt))
        {
            statement.StatementDate = dt;
        }

        var entries = stmtElement.Descendants(ns + "Ntry").ToList();
        foreach (var entry in entries)
        {
            var txn = new CanonicalTransaction
            {
                MirrorStatementId = statement.Id,
                Currency = statement.Currency
            };

            var entryAmt = entry.Descendants(ns + "Amt").FirstOrDefault();
            if (entryAmt is not null)
            {
                txn.Amount = decimal.Parse(entryAmt.Value, CultureInfo.InvariantCulture);
                var entryCcy = entryAmt.Attribute("Ccy")?.Value;
                if (!string.IsNullOrEmpty(entryCcy)) txn.Currency = entryCcy;
            }

            var cdtDbtInd = entry.Descendants(ns + "CdtDbtInd").FirstOrDefault()?.Value ?? "CRDT";
            txn.Direction = cdtDbtInd == "DBIT" ? TransactionDirection.Debit : TransactionDirection.Credit;
            if (txn.Direction == TransactionDirection.Debit) txn.Amount = -txn.Amount;

            var valDtEl = entry.Descendants(ns + "ValDt").FirstOrDefault();
            var valDt = valDtEl?.Descendants(ns + "Dt").FirstOrDefault()?.Value
                ?? valDtEl?.Descendants(ns + "DtTm").FirstOrDefault()?.Value;
            if (valDt is not null && DateTimeOffset.TryParse(valDt, CultureInfo.InvariantCulture, DateTimeStyles.None, out var vd))
            {
                txn.ValueDate = vd;
            }

            var refs = entry.Descendants(ns + "NtryRef").FirstOrDefault()?.Value
                ?? entry.Descendants(ns + "AcctSvcrRef").FirstOrDefault()?.Value
                ?? string.Empty;
            txn.Reference = refs;

            var addlInfo = entry.Descendants(ns + "AddtlNtryInf").FirstOrDefault()?.Value ?? string.Empty;
            txn.Narrative = addlInfo;

            statement.Transactions.Add(txn);
        }

        return statement;
    }
}
