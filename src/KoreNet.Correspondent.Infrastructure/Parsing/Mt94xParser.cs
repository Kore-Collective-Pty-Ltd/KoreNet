namespace KoreNet.Correspondent.Infrastructure.Parsing;

using KoreNet.Correspondent.Domain.Enums;
using KoreNet.Correspondent.Domain.Models;
using System.Globalization;
using System.Text.RegularExpressions;

public static class Mt94xParser
{
    private static readonly Regex Tag25Regex = new(@":25:(.+)", RegexOptions.Compiled);
    private static readonly Regex Tag60FRegex = new(@":60F:([CD])(\d{6})([A-Z]{3})([\d,]+)", RegexOptions.Compiled);
    private static readonly Regex Tag62FRegex = new(@":62F:([CD])(\d{6})([A-Z]{3})([\d,]+)", RegexOptions.Compiled);
    private static readonly Regex Tag61Regex = new(@":61:(\d{6})(\d{4})?(R?[CD])([A-Za-z]?)([\d,]+)([A-Z]\d{3})(.+?)(?://(.+?))?(?:\r?\n(.+))?$", RegexOptions.Compiled | RegexOptions.Multiline);

    public static MirrorStatement Parse(string raw, string gliId)
    {
        var statement = new MirrorStatement
        {
            GliId = gliId,
            Format = raw.Contains(":60F:") ? StatementFormat.MT940 : StatementFormat.MT942,
            RawPayload = raw
        };

        var tag25Match = Tag25Regex.Match(raw);
        if (tag25Match.Success)
        {
            statement.AccountIdentifier = tag25Match.Groups[1].Value.Trim();
        }

        var tag60Match = Tag60FRegex.Match(raw);
        if (tag60Match.Success)
        {
            statement.Currency = tag60Match.Groups[3].Value;
            var sign = tag60Match.Groups[1].Value == "D" ? -1m : 1m;
            statement.OpeningBalance = sign * ParseAmount(tag60Match.Groups[4].Value);
            statement.StatementDate = ParseSwiftDate(tag60Match.Groups[2].Value);
        }

        var tag62Match = Tag62FRegex.Match(raw);
        if (tag62Match.Success)
        {
            var sign = tag62Match.Groups[1].Value == "D" ? -1m : 1m;
            statement.ClosingBalance = sign * ParseAmount(tag62Match.Groups[4].Value);
            if (string.IsNullOrEmpty(statement.Currency))
            {
                statement.Currency = tag62Match.Groups[3].Value;
            }
        }

        var tag61Matches = Tag61Regex.Matches(raw);
        foreach (Match m in tag61Matches)
        {
            var txn = new CanonicalTransaction
            {
                MirrorStatementId = statement.Id,
                ValueDate = ParseSwiftDate(m.Groups[1].Value),
                Direction = m.Groups[3].Value.EndsWith("C") != m.Groups[3].Value.StartsWith("R") ? TransactionDirection.Credit : TransactionDirection.Debit,
                Amount = ParseAmount(m.Groups[5].Value),
                Currency = statement.Currency,
                Reference = m.Groups.Count > 8 && m.Groups[8].Success ? m.Groups[8].Value.Trim() : string.Empty,
                Narrative = m.Groups.Count > 9 && m.Groups[9].Success ? m.Groups[9].Value.Trim() : string.Empty
            };

            if (txn.Direction == TransactionDirection.Debit)
            {
                txn.Amount = -txn.Amount;
            }

            statement.Transactions.Add(txn);
        }

        return statement;
    }

    private static decimal ParseAmount(string raw)
    {
        return decimal.Parse(raw.Replace(",", "."), CultureInfo.InvariantCulture);
    }

    private static DateTimeOffset ParseSwiftDate(string yymmdd)
    {
        var year = 2000 + int.Parse(yymmdd[..2], CultureInfo.InvariantCulture);
        var month = int.Parse(yymmdd[2..4], CultureInfo.InvariantCulture);
        var day = int.Parse(yymmdd[4..6], CultureInfo.InvariantCulture);
        return new DateTimeOffset(year, month, day, 0, 0, 0, TimeSpan.Zero);
    }
}
