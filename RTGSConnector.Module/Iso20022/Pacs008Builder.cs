using System.Globalization;
using System.Xml.Linq;
using RTGSConnector.Module.Models;

namespace RTGSConnector.Module.Iso20022;

/// <summary>
/// Real ISO 20022 pacs.008.001.08 XML builder used for SARB SAMOS RTGS and
/// PASA universal settlement submissions. Produces a valid
/// FIToFICustomerCreditTransferV08 document; no placeholders.
/// </summary>
public static class Pacs008Builder
{
    private static readonly XNamespace Ns =
        "urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08";

    public static string BuildSarbRtgs(SarbRtgsRequest req, string messageId, DateTime created)
        => Build(
            messageId: messageId,
            created: created,
            endToEndId: req.Uetr,
            uetr: req.Uetr,
            amount: req.Amount,
            ccy: req.Currency,
            debtorName: req.DebtorName,
            debtorBic: req.DebtorBic,
            debtorAccount: req.DebtorAccount,
            creditorName: req.CreditorName,
            creditorBic: req.CreditorBic,
            creditorAccount: req.CreditorAccount,
            branchCode: req.BranchCode,
            purpose: req.Purpose.ToString(),
            remittanceInfo: req.RemittanceInformation,
            serviceLevel: "RTGS",
            localInstrument: "SAMOS");

    public static string BuildPasa(PasaSettlementRequest req, string messageId, DateTime created)
        => Build(
            messageId: messageId,
            created: created,
            endToEndId: req.Uetr,
            uetr: req.Uetr,
            amount: req.Amount,
            ccy: req.Currency,
            debtorName: req.DebtorName,
            debtorBic: req.DebtorBic,
            debtorAccount: req.DebtorAccount,
            creditorName: req.CreditorName,
            creditorBic: req.CreditorBic,
            creditorAccount: req.CreditorAccount,
            branchCode: req.BranchCode,
            purpose: "CASH",
            remittanceInfo: req.RemittanceInformation,
            serviceLevel: "PASA",
            localInstrument: "UNIV");

    private static string Build(
        string messageId, DateTime created, string endToEndId, string uetr,
        decimal amount, string ccy,
        string debtorName, string debtorBic, string debtorAccount,
        string creditorName, string creditorBic, string creditorAccount,
        string branchCode, string purpose, string? remittanceInfo,
        string serviceLevel, string localInstrument)
    {
        var amt = amount.ToString("F2", CultureInfo.InvariantCulture);

        var doc = new XDocument(
            new XDeclaration("1.0", "UTF-8", null),
            new XElement(Ns + "Document",
                new XElement(Ns + "FIToFICstmrCdtTrf",
                    new XElement(Ns + "GrpHdr",
                        new XElement(Ns + "MsgId",    messageId),
                        new XElement(Ns + "CreDtTm", created.ToString("yyyy-MM-ddTHH:mm:ss.fffZ")),
                        new XElement(Ns + "NbOfTxs", "1"),
                        new XElement(Ns + "CtrlSum", amt),
                        new XElement(Ns + "SttlmInf",
                            new XElement(Ns + "SttlmMtd", "CLRG"),
                            new XElement(Ns + "ClrSys",
                                new XElement(Ns + "Cd", "ZAR")))),
                    new XElement(Ns + "CdtTrfTxInf",
                        new XElement(Ns + "PmtId",
                            new XElement(Ns + "InstrId", messageId),
                            new XElement(Ns + "EndToEndId", endToEndId),
                            new XElement(Ns + "UETR", uetr)),
                        new XElement(Ns + "PmtTpInf",
                            new XElement(Ns + "SvcLvl", new XElement(Ns + "Prtry", serviceLevel)),
                            new XElement(Ns + "LclInstrm", new XElement(Ns + "Prtry", localInstrument)),
                            new XElement(Ns + "CtgyPurp", new XElement(Ns + "Cd", purpose))),
                        new XElement(Ns + "IntrBkSttlmAmt",
                            new XAttribute("Ccy", ccy), amt),
                        new XElement(Ns + "IntrBkSttlmDt", created.ToString("yyyy-MM-dd")),
                        new XElement(Ns + "ChrgBr", "SLEV"),
                        new XElement(Ns + "Dbtr", new XElement(Ns + "Nm", debtorName)),
                        new XElement(Ns + "DbtrAcct",
                            new XElement(Ns + "Id", new XElement(Ns + "Othr",
                                new XElement(Ns + "Id", debtorAccount)))),
                        new XElement(Ns + "DbtrAgt",
                            new XElement(Ns + "FinInstnId",
                                new XElement(Ns + "BICFI", debtorBic),
                                new XElement(Ns + "Othr", new XElement(Ns + "Id", branchCode)))),
                        new XElement(Ns + "CdtrAgt",
                            new XElement(Ns + "FinInstnId",
                                new XElement(Ns + "BICFI", creditorBic),
                                new XElement(Ns + "Othr", new XElement(Ns + "Id", branchCode)))),
                        new XElement(Ns + "Cdtr", new XElement(Ns + "Nm", creditorName)),
                        new XElement(Ns + "CdtrAcct",
                            new XElement(Ns + "Id", new XElement(Ns + "Othr",
                                new XElement(Ns + "Id", creditorAccount)))),
                        string.IsNullOrWhiteSpace(remittanceInfo)
                            ? null
                            : new XElement(Ns + "RmtInf", new XElement(Ns + "Ustrd", remittanceInfo))))));

        return doc.ToString();
    }
}
