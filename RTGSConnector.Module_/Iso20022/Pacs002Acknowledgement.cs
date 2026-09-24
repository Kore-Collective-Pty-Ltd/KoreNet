using System.Xml;
using System.Xml.Linq;

namespace RTGSConnector.Module.Iso20022;

public sealed record Pacs002Acknowledgement(string Status, string BankReference, string? RejectReason)
{
    public static Pacs002Acknowledgement Parse(string body, string expectedUetr)
    {
        using var reader = XmlReader.Create(new StringReader(body), new XmlReaderSettings
        {
            DtdProcessing = DtdProcessing.Prohibit,
            XmlResolver = null,
            MaxCharactersInDocument = 1024 * 1024
        });
        var document = XDocument.Load(reader);
        XNamespace ns = "urn:iso:std:iso:20022:tech:xsd:pacs.002.001.10";
        if (document.Root?.Name != ns + "Document")
            throw new InvalidOperationException("Expected pacs.002.001.10 Document; outcome UNKNOWN; do not retry.");
        var report = document.Root.Element(ns + "FIToFIPmtStsRpt")
            ?? throw new InvalidOperationException("Missing payment status report; outcome UNKNOWN; do not retry.");
        var transactions = report.Elements(ns + "TxInfAndSts").ToArray();
        if (transactions.Length != 1)
            throw new InvalidOperationException("Expected one transaction status; outcome UNKNOWN; do not retry.");
        var transaction = transactions[0];
        var originalUetr = transaction.Elements(ns + "OrgnlUETR").ToArray();
        if (!Guid.TryParse(expectedUetr, out var expected)
            || originalUetr.Length != 1
            || !Guid.TryParse(originalUetr[0].Value, out var actual)
            || actual != expected)
            throw new InvalidOperationException("Acknowledgement UETR mismatch; outcome UNKNOWN; do not retry.");
        var statuses = transaction.Elements(ns + "TxSts").ToArray();
        var references = transaction.Elements(ns + "AcctSvcrRef").ToArray();
        if (statuses.Length != 1 || statuses[0].Value is not ("ACSP" or "ACSC" or "RJCT")
            || references.Length != 1 || string.IsNullOrWhiteSpace(references[0].Value))
            throw new InvalidOperationException("Incomplete bank acknowledgement; outcome UNKNOWN; do not retry.");
        var reason = transaction.Descendants(ns + "StsRsnInf")
            .Descendants(ns + "Rsn").Elements(ns + "Cd").FirstOrDefault()?.Value;
        return new(statuses[0].Value, references[0].Value, reason);
    }
}