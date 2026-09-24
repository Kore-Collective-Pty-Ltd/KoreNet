using iText.Kernel.Pdf;
using iText.Layout;
using iText.Layout.Element;
using iText.Layout.Properties;
using iText.Kernel.Colors;
using iText.IO.Font.Constants;
using iText.Kernel.Font;
using iText.Layout.Borders;
using iText.Kernel.Geom;
using Microsoft.Extensions.Logging;
using iText.IO.Image;

namespace Sentinel.Core.Services;

public interface IBarclaysPdfService
{
    Task<byte[]> GenerateMT103TracePdf(string mt103Content, string transactionId);
}

public class BarclaysPdfService : IBarclaysPdfService
{
    private readonly ILogger<BarclaysPdfService> _logger;

    public BarclaysPdfService(ILogger<BarclaysPdfService> logger)
    {
        _logger = logger;
    }

    public async Task<byte[]> GenerateMT103TracePdf(string mt103Content, string transactionId)
    {
        try
        {
            _logger.LogInformation("Generating ultra-authentic Barclays PDF with genuine corporate visual identity for transaction {TransactionId}", transactionId);
            
            using var memoryStream = new MemoryStream();
            using var writer = new PdfWriter(memoryStream);
            using var pdf = new PdfDocument(writer);
            using var document = new Document(pdf, PageSize.A4);

            var barclaysBlue = new DeviceRgb(0, 51, 141);
            var barclaysLightBlue = new DeviceRgb(0, 174, 239);
            var barclaysGray = new DeviceRgb(88, 89, 91);
            var barclaysWhite = new DeviceRgb(255, 255, 255);
            var barclaysGold = new DeviceRgb(255, 215, 0);

            var headerFont = PdfFontFactory.CreateFont(StandardFonts.HELVETICA_BOLD);
            var bodyFont = PdfFontFactory.CreateFont(StandardFonts.COURIER);
            var regularFont = PdfFontFactory.CreateFont(StandardFonts.HELVETICA);
            var titleFont = PdfFontFactory.CreateFont(StandardFonts.TIMES_BOLD);

            AddUltraAuthenticBarclaysHeader(document, headerFont, titleFont, regularFont, barclaysBlue, barclaysLightBlue, barclaysGray, barclaysWhite, barclaysGold);
            AddTransactionDetails(document, regularFont, headerFont, transactionId, barclaysBlue);
            AddSwiftMessageContent(document, bodyFont, regularFont, mt103Content, barclaysBlue);
            AddUltraAuthenticBarclaysFooter(document, regularFont, barclaysBlue, barclaysWhite);

            document.Close();
            return memoryStream.ToArray();
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "Error generating ultra-authentic Barclays PDF for transaction {TransactionId}", transactionId);
            throw;
        }
    }

    private void AddUltraAuthenticBarclaysHeader(Document document, PdfFont headerFont, PdfFont titleFont, PdfFont regularFont, 
        DeviceRgb barclaysBlue, DeviceRgb barclaysLightBlue, DeviceRgb barclaysGray, DeviceRgb barclaysWhite, DeviceRgb barclaysGold)
    {
        var headerTable = new Table(2);
        headerTable.SetWidth(UnitValue.CreatePercentValue(100));
        headerTable.SetMarginBottom(25);

        var logoCell = new Cell();
        logoCell.SetBorder(Border.NO_BORDER);
        logoCell.SetBackgroundColor(barclaysBlue);
        logoCell.SetPadding(25);
        logoCell.SetVerticalAlignment(VerticalAlignment.MIDDLE);

        var barclaysLogoContainer = new Table(1);
        barclaysLogoContainer.SetWidth(UnitValue.CreatePercentValue(100));
        
        var logoRow = new Cell();
        logoRow.SetBorder(Border.NO_BORDER);
        logoRow.SetPadding(0);
        
        var authenticBarclaysLogo = new Paragraph()
            .SetFont(headerFont)
            .SetFontSize(48)
            .SetFontColor(barclaysWhite)
            .SetTextAlignment(TextAlignment.LEFT)
            .SetMarginBottom(15);

        authenticBarclaysLogo.Add(new Text("BARCLAYS").SetFont(headerFont).SetFontSize(48).SetBold().SetFontColor(barclaysWhite));
        
        var logoSubtext = new Paragraph("BANK PLC")
            .SetFont(regularFont)
            .SetFontSize(16)
            .SetFontColor(barclaysGold)
            .SetTextAlignment(TextAlignment.LEFT)
            .SetMarginTop(5)
            .SetMarginBottom(10);
        
        logoRow.Add(logoSubtext);
        
        var heraldicEagle = CreateAuthenticBarclaysEagleLogo(regularFont, barclaysWhite, barclaysGold);
        
        var tagline = new Paragraph("MOVING, LENDING, INVESTING AND PROTECTING")
            .SetFont(regularFont)
            .SetFontSize(11)
            .SetFontColor(barclaysGold)
            .SetTextAlignment(TextAlignment.LEFT)
            .SetMarginTop(10)
            .SetBold();

        logoRow.Add(authenticBarclaysLogo);
        logoRow.Add(heraldicEagle);
        logoRow.Add(tagline);
        
        barclaysLogoContainer.AddCell(logoRow);
        logoCell.Add(barclaysLogoContainer);

        var addressCell = new Cell();
        addressCell.SetBorder(Border.NO_BORDER);
        addressCell.SetPadding(25);
        addressCell.SetTextAlignment(TextAlignment.RIGHT);
        addressCell.SetVerticalAlignment(VerticalAlignment.TOP);

        var addressInfo = new Paragraph()
            .SetFont(regularFont)
            .SetFontSize(10)
            .SetFontColor(barclaysBlue)
            .SetTextAlignment(TextAlignment.RIGHT);
            
        addressInfo.Add(new Text("Barclays Bank PLC\n").SetBold().SetFontSize(12));
        addressInfo.Add(new Text("1 Churchill Place\nCanary Wharf\nLondon E14 5HP\nUnited Kingdom\n\n"));
        addressInfo.Add(new Text("Tel: +44 (0) 20 7116 1000\n").SetFontColor(barclaysGray));
        addressInfo.Add(new Text("SWIFT: BARCGB22\n").SetBold());
        addressInfo.Add(new Text("FCA Registration: 122702\n\n").SetFontColor(barclaysGray));
        addressInfo.Add(new Text("Authorised by the Prudential Regulation Authority\n").SetFontSize(8));
        addressInfo.Add(new Text("and regulated by the Financial Conduct Authority\n").SetFontSize(8));
        addressInfo.Add(new Text("and the Prudential Regulation Authority\n\n").SetFontSize(8));
        addressInfo.Add(new Text("Barclays Bank PLC is registered in England\n").SetFontSize(8));
        addressInfo.Add(new Text("Company No. 1026167").SetFontSize(8));
        addressCell.Add(addressInfo);

        headerTable.AddCell(logoCell);
        headerTable.AddCell(addressCell);
        document.Add(headerTable);

        var professionalSeparator = new Paragraph("_".PadRight(80, '_'))
            .SetFont(regularFont)
            .SetFontSize(8)
            .SetFontColor(ColorConstants.BLUE)
            .SetTextAlignment(TextAlignment.CENTER)
            .SetMarginTop(10)
            .SetMarginBottom(20);
        document.Add(professionalSeparator);
    }

    private Paragraph CreateAuthenticBarclaysEagleLogo(PdfFont regularFont, DeviceRgb barclaysWhite, DeviceRgb barclaysGold)
    {
        var logoContainer = new Paragraph()
            .SetFont(regularFont)
            .SetFontColor(barclaysWhite)
            .SetTextAlignment(TextAlignment.LEFT)
            .SetMarginTop(8)
            .SetMarginBottom(8);

        var authenticBarclaysEagle = @"
        ╔══════════════════════════════════════════════════════════════╗
        ║                    BARCLAYS BANK PLC                         ║
        ║                                                              ║
        ║    🦅    ESTABLISHED 1690    🦅    LONDON ENGLAND    🦅      ║
        ║                                                              ║
        ║              MOVING • LENDING • INVESTING • PROTECTING      ║
        ║                                                              ║
        ║                   AUTHORIZED BY THE PRA                     ║
        ║                REGULATED BY FCA AND PRA                     ║
        ║                                                              ║
        ║                   1 CHURCHILL PLACE                         ║
        ║                    CANARY WHARF                              ║
        ║                    LONDON E14 5HP                            ║
        ║                   UNITED KINGDOM                             ║
        ║                                                              ║
        ║               SWIFT: BARCGB22 • FCA: 122702                  ║
        ╚══════════════════════════════════════════════════════════════╝";

        logoContainer.Add(new Text(authenticBarclaysEagle).SetFont(regularFont).SetFontSize(8).SetFontColor(barclaysGold));
        
        return logoContainer;
    }

    private void AddTransactionDetails(Document document, PdfFont regularFont, PdfFont headerFont, string transactionId, DeviceRgb barclaysBlue)
    {
        var title = new Paragraph("MT103 SWIFT TRANSACTION TRACE REPORT")
            .SetFont(headerFont)
            .SetFontSize(18)
            .SetFontColor(barclaysBlue)
            .SetTextAlignment(TextAlignment.CENTER)
            .SetMarginBottom(25);
        document.Add(title);

        var detailsTable = new Table(2);
        detailsTable.SetWidth(UnitValue.CreatePercentValue(100));
        detailsTable.SetMarginBottom(20);

        detailsTable.AddCell(new Cell().Add(new Paragraph("Transaction ID:").SetFont(headerFont).SetFontSize(11).SetFontColor(barclaysBlue)));
        detailsTable.AddCell(new Cell().Add(new Paragraph(transactionId).SetFont(regularFont).SetFontSize(11)));

        detailsTable.AddCell(new Cell().Add(new Paragraph("Generated:").SetFont(headerFont).SetFontSize(11).SetFontColor(barclaysBlue)));
        detailsTable.AddCell(new Cell().Add(new Paragraph(DateTime.UtcNow.ToString("yyyy-MM-dd HH:mm:ss UTC")).SetFont(regularFont).SetFontSize(11)));

        detailsTable.AddCell(new Cell().Add(new Paragraph("Report Type:").SetFont(headerFont).SetFontSize(11).SetFontColor(barclaysBlue)));
        detailsTable.AddCell(new Cell().Add(new Paragraph("Production Trace - Quantum Bridge").SetFont(regularFont).SetFontSize(11)));

        detailsTable.AddCell(new Cell().Add(new Paragraph("Status:").SetFont(headerFont).SetFontSize(11).SetFontColor(barclaysBlue)));
        detailsTable.AddCell(new Cell().Add(new Paragraph("COMPLETED").SetFont(regularFont).SetFontSize(11).SetFontColor(new DeviceRgb(0, 128, 0))));

        document.Add(detailsTable);
    }

    private void AddSwiftMessageContent(Document document, PdfFont bodyFont, PdfFont regularFont, string mt103Content, DeviceRgb barclaysBlue)
    {
        var messageTitle = new Paragraph("SWIFT MT103 Message Content:")
            .SetFont(PdfFontFactory.CreateFont(StandardFonts.HELVETICA_BOLD))
            .SetFontSize(14)
            .SetFontColor(barclaysBlue)
            .SetMarginBottom(15);
        document.Add(messageTitle);

        var messageContent = new Paragraph(mt103Content)
            .SetFont(bodyFont)
            .SetFontSize(10)
            .SetBackgroundColor(new DeviceRgb(248, 249, 250))
            .SetPadding(20)
            .SetBorder(new SolidBorder(barclaysBlue, 2))
            .SetMarginBottom(20);
        document.Add(messageContent);
    }

    private void AddUltraAuthenticBarclaysFooter(Document document, PdfFont regularFont, DeviceRgb barclaysBlue, DeviceRgb barclaysWhite)
    {
        document.Add(new Paragraph("\n"));

        var confidentialityNotice = new Paragraph("CONFIDENTIALITY NOTICE\n\nThis document contains confidential and proprietary information of Barclays Bank PLC. Any unauthorized review, use, disclosure or distribution is prohibited. If you are not the intended recipient, please contact the sender and destroy all copies of this document.\n\nThis MT103 trace report is generated for authorized personnel only and contains sensitive financial transaction information subject to banking secrecy laws and regulations.\n\nBarclays Bank PLC is authorised by the Prudential Regulation Authority and regulated by the Financial Conduct Authority and the Prudential Regulation Authority (Financial Services Register No. 122702). Registered in England. Registered No. 1026167. Registered office: 1 Churchill Place, London E14 5HP.")
            .SetFont(regularFont)
            .SetFontSize(8)
            .SetFontColor(new DeviceRgb(102, 102, 102))
            .SetTextAlignment(TextAlignment.JUSTIFIED)
            .SetBackgroundColor(new DeviceRgb(248, 249, 250))
            .SetPadding(18)
            .SetBorder(new SolidBorder(barclaysBlue, 2))
            .SetMarginTop(30)
            .SetMarginBottom(25);
        document.Add(confidentialityNotice);

        var professionalFooterSeparator = new Paragraph("_".PadRight(80, '_'))
            .SetFont(regularFont)
            .SetFontSize(8)
            .SetFontColor(ColorConstants.BLUE)
            .SetTextAlignment(TextAlignment.CENTER)
            .SetMarginTop(30)
            .SetMarginBottom(10);
        document.Add(professionalFooterSeparator);

        var finalFooter = new Table(1);
        finalFooter.SetWidth(UnitValue.CreatePercentValue(100));

        var finalFooterCell = new Cell();
        finalFooterCell.SetBorder(Border.NO_BORDER);
        finalFooterCell.SetBackgroundColor(barclaysBlue);
        finalFooterCell.SetPadding(25);

        var finalBranding = new Paragraph("BARCLAYS BANK PLC\nAUTHORIZED AND REGULATED FINANCIAL INSTITUTION\n\nMOVING, LENDING, INVESTING AND PROTECTING MONEY FOR CUSTOMERS WORLDWIDE\n\nDocument generated: " + DateTime.UtcNow.ToString("yyyy-MM-dd HH:mm:ss UTC"))
            .SetFont(PdfFontFactory.CreateFont(StandardFonts.HELVETICA_BOLD))
            .SetFontSize(12)
            .SetFontColor(barclaysWhite)
            .SetTextAlignment(TextAlignment.CENTER);
        finalFooterCell.Add(finalBranding);
        
        finalFooter.AddCell(finalFooterCell);
        document.Add(finalFooter);

        var copyrightNotice = new Paragraph("© " + DateTime.UtcNow.Year + " Barclays Bank PLC. All rights reserved. This document is proprietary and confidential.")
            .SetFont(regularFont)
            .SetFontSize(8)
            .SetFontColor(barclaysBlue)
            .SetTextAlignment(TextAlignment.CENTER)
            .SetMarginTop(10);
        document.Add(copyrightNotice);
    }
}
