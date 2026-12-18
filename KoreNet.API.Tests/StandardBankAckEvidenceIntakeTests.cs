using KoreNet.API.Models;
using KoreNet.API.Services.StandardBank;
using Microsoft.Extensions.Configuration;
using Xunit;

namespace KoreNet.API.Tests;

public sealed class StandardBankAckEvidenceIntakeTests
{
    private const string Uetr = "8b2f1e1c-0f6b-4b4a-9f2a-2f2f5c7d1a01";

    [Theory]
    [InlineData("pain.002", "CstmrPmtStsRpt")]
    [InlineData("pacs.002", "FIToFIPmtStsRpt")]
    public async Task WithoutRestrictedStorage_ValidXmlFailsClosed(string family, string element)
    {
        var intake = new StandardBankAckEvidenceIntake(new ConfigurationBuilder().Build());
        var ack = Ack($"<Document><{element}><OrgnlUETR>{Uetr}</OrgnlUETR><GrpSts>ACCP</GrpSts><TxSts>ACCP</TxSts></{element}></Document>");

        await Assert.ThrowsAsync<InvalidOperationException>(() => intake.RecordAsync(ack, family, default));
    }

    [Theory]
    [InlineData("<Document><FIToFIPmtStsRpt><OrgnlUETR>11111111-1111-4111-8111-111111111111</OrgnlUETR><GrpSts>ACCP</GrpSts></FIToFIPmtStsRpt></Document>")]
    [InlineData("<Document><FIToFIPmtStsRpt><OrgnlUETR>8b2f1e1c-0f6b-4b4a-9f2a-2f2f5c7d1a01</OrgnlUETR><GrpSts>RJCT</GrpSts></FIToFIPmtStsRpt></Document>")]
    [InlineData("<!DOCTYPE Document [<!ENTITY x SYSTEM 'file:///etc/passwd'>]><Document>&x;</Document>")]
    public async Task ConflictingOrUnsafeXmlIsRejected(string xml)
    {
        var intake = new StandardBankAckEvidenceIntake(new ConfigurationBuilder().Build());
        var error = await Record.ExceptionAsync(() => intake.RecordAsync(Ack(xml), "pacs.002", default));
        Assert.NotNull(error);
        Assert.True(error is ArgumentException or System.Xml.XmlException, error.ToString());
    }

    private static StandardBankIso20022InboundAckRequest Ack(string xml) => new()
    {
        Uetr = Uetr,
        GroupStatus = "ACCP",
        Iso20022Xml = xml
    };
}
