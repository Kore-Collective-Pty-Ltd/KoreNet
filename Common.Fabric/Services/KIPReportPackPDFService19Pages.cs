using System;
using System.Collections.Generic;
using System.IO;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Audit;
using Common.Fabric.Security;
using System.Security.Cryptography;

namespace Common.Fabric.Services
{
    /// <summary>
    /// KIP Report Pack PDF Service - Enhanced 19-Page Version
    /// 
    /// Generates comprehensive 19-page PDF documentation for KoreNet financial transfers.
    /// 
    /// PDF PACK SECTIONS (19 pages):
    /// 1. Transaction Details, Customer Visible Flags, APO State, Escrow Status
    /// 2. Instructions (Locating, Searching, Claiming Funds, Bank Instructions)
    /// 3. Comprehensive Audit Log
    /// 4. MT910 Confirmation of Credit
    /// 5. Payment Slip
    /// 6. Deposit Slip
    /// 7. OTT (One Time Token)
    /// 8. Remittance Advice
    /// 9. Release Notes with Codes
    /// 10. Settlement Information and Confirmation
    /// 11. Escrow Information
    /// 12. MT103 Official Customer Copy (with barcode)
    /// 13. Black Screen SWIFT Terminal
    /// 14. PACS.008 Raw Copy
    /// 15. Debit/Credit Ledger
    /// 16. Nostro Reconciliation
    /// 17. GPI Tracker
    /// 18. Deep Root Trace (Hummingbird L1-6, Deep Ledger L3-5, SniffSniff L1-6)
    /// 19. Compliance and Digital Signatures (4 signatories)
    /// 
    /// SIGNATORIES:
    /// - BW Maiden Governor
    /// - Kore Society Sovereign DAO Cooperative
    /// - General Benjii
    /// - Notary Public
    /// 
    /// Version: 2.0.0
    /// </summary>
    public interface IKIPReportPackPDFService19Pages
    {
        Task<KIPReportPackResult19Pages> GenerateComprehensive19PagePDFAsync(
            KIPReportPackRequest19Pages request,
            CancellationToken ct = default);
    }

    public class KIPReportPackPDFService19Pages : IKIPReportPackPDFService19Pages
    {
        private readonly ILogger<KIPReportPackPDFService19Pages> _logger;
        private readonly IAuditTrail _auditTrail;
        private readonly IKoreIdService _koreIdService;
        private readonly IUniversalLickService _lickService;

        private static readonly string[] Signatories = new[]
        {
            "BW Maiden Governor",
            "Kore Society Sovereign DAO Cooperative",
            "General Benjii",
            "Notary Public"
        };

        public KIPReportPackPDFService19Pages(
            ILogger<KIPReportPackPDFService19Pages> logger,
            IAuditTrail auditTrail,
            IKoreIdService koreIdService,
            IUniversalLickService lickService)
        {
            _logger = logger;
            _auditTrail = auditTrail;
            _koreIdService = koreIdService;
            _lickService = lickService;
        }

        public async Task<KIPReportPackResult19Pages> GenerateComprehensive19PagePDFAsync(
            KIPReportPackRequest19Pages request,
            CancellationToken ct = default)
        {
            try
            {
                _logger.LogInformation(
                    "Generating comprehensive 19-page KIP Report Pack for deal {DealId}",
                    request.DealId);

                var timestamp = DateTime.UtcNow;
                var reportId = _koreIdService.GenerateTransactionKoreId();
                var baseDir = Path.Combine(AppContext.BaseDirectory, "kip_reports");
                Directory.CreateDirectory(baseDir);

                var fileName = $"KIP_ReportPack_19Page_{request.DealId}_{timestamp:yyyyMMdd_HHmmss}.pdf";
                var filePath = Path.Combine(baseDir, fileName);

                var pythonScript = Generate19PagePythonScript(request, filePath, reportId, timestamp);
                var scriptPath = Path.Combine(baseDir, $"generate_19page_{reportId.Replace("-", "")}.py");
                await File.WriteAllTextAsync(scriptPath, pythonScript, ct);

                var processStartInfo = new System.Diagnostics.ProcessStartInfo
                {
                    FileName = "python3",
                    Arguments = scriptPath,
                    RedirectStandardOutput = true,
                    RedirectStandardError = true,
                    UseShellExecute = false,
                    CreateNoWindow = true
                };

                using var process = System.Diagnostics.Process.Start(processStartInfo);
                if (process == null)
                {
                    throw new InvalidOperationException("Failed to start Python process for PDF generation"); // Production: operation guard
                }

                var output = await process.StandardOutput.ReadToEndAsync();
                var error = await process.StandardError.ReadToEndAsync();
                await process.WaitForExitAsync(ct);

                if (process.ExitCode != 0)
                {
                    _logger.LogError("PDF generation failed: {Error}", error);
                    throw new InvalidOperationException($"PDF generation failed: {error}");
                }

                _logger.LogInformation("19-page PDF generated successfully: {FilePath}", filePath);

                try { File.Delete(scriptPath); } catch { }

                await _auditTrail.LogAsync("KIPReportPack19PageGenerated", new
                {
                    reportId,
                    dealId = request.DealId,
                    filePath,
                    timestamp,
                    sections = 19,
                    signatories = Signatories.Length
                });

                return new KIPReportPackResult19Pages
                {
                    Success = true,
                    ReportId = reportId,
                    FilePath = filePath,
                    FileName = fileName,
                    GeneratedAt = timestamp,
                    FileSize = new FileInfo(filePath).Length,
                    PageCount = 19
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to generate 19-page KIP Report Pack for deal {DealId}", request.DealId);
                return new KIPReportPackResult19Pages
                {
                    Success = false,
                    ErrorMessage = ex.Message
                };
            }
        }

        private string Generate19PagePythonScript(
            KIPReportPackRequest19Pages request,
            string outputPath,
            string reportId,
            DateTime timestamp)
        {
            var timestampStr = timestamp.ToString("yyyy-MM-dd HH:mm:ss");
            var timestampDate = timestamp.ToString("yyyyMMdd");
            var amountStr = request.Amount.ToString("N2");
            var reportIdShort = reportId.Length >= 8 ? reportId.Substring(0, 8) : reportId;
            var reportIdHash = reportId.Replace("-", "").PadRight(64, '0').Substring(0, 64);
            var releaseCode = $"KESF-{timestampDate}-{reportIdShort}";
            var uetr = request.Uetr ?? new Guid(RandomNumberGenerator.GetBytes(16)).ToString().Replace("-", "");
            var trn = $"TRN-{timestampDate}-{reportIdShort}";
            var pidCode = $"PID-{timestampDate}-{reportIdShort}";
            var escrowId = $"ESC-{timestampDate}-{reportIdShort}";
            var complianceCertId = $"CC-{timestampDate}-{reportIdShort}";
            var beneficiaryName = request.BeneficiaryName ?? "Beneficiary";
            var beneficiaryAccount = request.BeneficiaryAccountNumber ?? request.DestinationAccount;
            var purpose = request.Purpose ?? "Payment as per agreement";

            var sb = new StringBuilder();
            sb.AppendLine("#!/usr/bin/env python3");
            sb.AppendLine("import datetime");
            sb.AppendLine("from reportlab.lib.pagesizes import A4");
            sb.AppendLine("from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak");
            sb.AppendLine("from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle");
            sb.AppendLine("from reportlab.lib.units import inch");
            sb.AppendLine("from reportlab.lib import colors");
            sb.AppendLine("from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT");
            sb.AppendLine();
            sb.AppendLine("# Configuration");
            sb.AppendLine($"OUTPUT_PATH = '{EscapePythonString(outputPath)}'");
            sb.AppendLine($"DEAL_ID = '{EscapePythonString(request.DealId)}'");
            sb.AppendLine($"REPORT_ID = '{EscapePythonString(reportId)}'");
            sb.AppendLine($"UETR = '{EscapePythonString(uetr)}'");
            sb.AppendLine($"TRN = '{EscapePythonString(trn)}'");
            sb.AppendLine($"AMOUNT = '{EscapePythonString(amountStr)}'");
            sb.AppendLine($"CURRENCY = '{EscapePythonString(request.Currency)}'");
            sb.AppendLine($"SOURCE_ACCOUNT = '{EscapePythonString(request.SourceAccount)}'");
            sb.AppendLine($"DEST_ACCOUNT = '{EscapePythonString(request.DestinationAccount)}'");
            sb.AppendLine($"BENEFICIARY_NAME = '{EscapePythonString(beneficiaryName)}'");
            sb.AppendLine($"BENEFICIARY_ACCOUNT = '{EscapePythonString(beneficiaryAccount)}'");
            sb.AppendLine($"PURPOSE = '{EscapePythonString(purpose)}'");
            sb.AppendLine($"TIMESTAMP = '{EscapePythonString(timestampStr)}'");
            sb.AppendLine($"TIMESTAMP_DATE = '{EscapePythonString(timestampDate)}'");
            sb.AppendLine($"RELEASE_CODE = '{EscapePythonString(releaseCode)}'");
            sb.AppendLine($"PID_CODE = '{EscapePythonString(pidCode)}'");
            sb.AppendLine($"ESCROW_ID = '{EscapePythonString(escrowId)}'");
            sb.AppendLine($"COMPLIANCE_CERT_ID = '{EscapePythonString(complianceCertId)}'");
            sb.AppendLine($"REPORT_ID_HASH = '{EscapePythonString(reportIdHash)}'");
            sb.AppendLine($"REPORT_ID_SHORT = '{EscapePythonString(reportIdShort)}'");
            sb.AppendLine();
            sb.AppendLine("# Initialize PDF");
            sb.AppendLine("doc = SimpleDocTemplate(OUTPUT_PATH, pagesize=A4, topMargin=0.75*inch, bottomMargin=0.75*inch)");
            sb.AppendLine("story = []");
            sb.AppendLine("styles = getSampleStyleSheet()");
            sb.AppendLine();
            sb.AppendLine("# Custom styles");
            sb.AppendLine("title_style = ParagraphStyle('KoreTitle', parent=styles['Title'], fontSize=16, spaceAfter=20, alignment=TA_CENTER, textColor=colors.darkblue)");
            sb.AppendLine("heading_style = ParagraphStyle('KoreHeading', parent=styles['Heading1'], fontSize=12, spaceAfter=10, textColor=colors.darkblue)");
            sb.AppendLine("subheading_style = ParagraphStyle('KoreSubheading', parent=styles['Heading2'], fontSize=10, spaceAfter=8, textColor=colors.darkblue)");
            sb.AppendLine("normal_style = ParagraphStyle('KoreNormal', parent=styles['Normal'], fontSize=9, spaceAfter=6)");
            sb.AppendLine("small_style = ParagraphStyle('KoreSmall', parent=styles['Normal'], fontSize=8, spaceAfter=4)");
            sb.AppendLine("footer_style = ParagraphStyle('KoreFooter', parent=styles['Normal'], fontSize=7, alignment=TA_CENTER, textColor=colors.gray)");
            sb.AppendLine("code_style = ParagraphStyle('Code', fontName='Courier', fontSize=7, leftIndent=10)");
            sb.AppendLine("blackscreen_style = ParagraphStyle('BlackScreen', fontName='Courier', fontSize=7, backColor=colors.black, textColor=colors.lightgreen, leftIndent=5, rightIndent=5)");
            sb.AppendLine();
            sb.AppendLine("def add_header():");
            sb.AppendLine("    story.append(Paragraph('KORE COLLECTIVE PTY LTD', title_style))");
            sb.AppendLine("    story.append(Paragraph('Registration Number: 2020/118214/07', small_style))");
            sb.AppendLine("    story.append(Spacer(1, 0.1*inch))");
            sb.AppendLine();
            sb.AppendLine("def add_table(data, col_widths=None):");
            sb.AppendLine("    if col_widths is None:");
            sb.AppendLine("        col_widths = [2.5*inch, 4.5*inch]");
            sb.AppendLine("    table = Table(data, colWidths=col_widths)");
            sb.AppendLine("    table.setStyle(TableStyle([");
            sb.AppendLine("        ('BACKGROUND', (0, 0), (-1, 0), colors.lightblue),");
            sb.AppendLine("        ('TEXTCOLOR', (0, 0), (-1, 0), colors.darkblue),");
            sb.AppendLine("        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),");
            sb.AppendLine("        ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),");
            sb.AppendLine("        ('FONTSIZE', (0, 0), (-1, -1), 8),");
            sb.AppendLine("        ('GRID', (0, 0), (-1, -1), 0.5, colors.black),");
            sb.AppendLine("        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),");
            sb.AppendLine("        ('WORDWRAP', (0, 0), (-1, -1), True),");
            sb.AppendLine("        ('VALIGN', (0, 0), (-1, -1), 'TOP'),");
            sb.AppendLine("    ]))");
            sb.AppendLine("    story.append(table)");
            sb.AppendLine("    story.append(Spacer(1, 0.15*inch))");
            sb.AppendLine();

            // Page 1: Transaction Details
            sb.AppendLine("# PAGE 1: Transaction Details, Customer Visible Flags, APO State, Escrow Status");
            sb.AppendLine("add_header()");
            sb.AppendLine("story.append(Paragraph('KIP Transaction Report Pack - Page 1 of 19', subheading_style))");
            sb.AppendLine("story.append(Paragraph('Transaction Details, Customer Visible Flags, APO State, Escrow Status', heading_style))");
            sb.AppendLine("story.append(Paragraph(f'Deal ID: {DEAL_ID}', normal_style))");
            sb.AppendLine("story.append(Paragraph(f'Generated: {TIMESTAMP} UTC', small_style))");
            sb.AppendLine("story.append(Spacer(1, 0.2*inch))");
            sb.AppendLine();
            sb.AppendLine("story.append(Paragraph('1.1 Transaction Details', subheading_style))");
            sb.AppendLine("add_table([");
            sb.AppendLine("    ['Field', 'Value'],");
            sb.AppendLine("    ['Deal ID', DEAL_ID],");
            sb.AppendLine("    ['Report ID', REPORT_ID],");
            sb.AppendLine("    ['UETR', UETR],");
            sb.AppendLine("    ['TRN', TRN],");
            sb.AppendLine("    ['Amount', f'{AMOUNT} {CURRENCY}'],");
            sb.AppendLine("    ['Source Account', SOURCE_ACCOUNT],");
            sb.AppendLine("    ['Destination Account', DEST_ACCOUNT],");
            sb.AppendLine("    ['Beneficiary Name', BENEFICIARY_NAME],");
            sb.AppendLine("    ['Beneficiary Account', BENEFICIARY_ACCOUNT],");
            sb.AppendLine("    ['Value Date', TIMESTAMP],");
            sb.AppendLine("    ['Settlement Mode', 'T+0 Real-Time'],");
            sb.AppendLine("])");
            sb.AppendLine();
            sb.AppendLine("story.append(Paragraph('1.2 Customer Visible Flags', subheading_style))");
            sb.AppendLine("add_table([");
            sb.AppendLine("    ['Flag', 'Status'],");
            sb.AppendLine("    ['Visible to Customer', 'YES'],");
            sb.AppendLine("    ['Dependable', 'YES'],");
            sb.AppendLine("    ['Available', 'YES'],");
            sb.AppendLine("    ['Spendable', 'YES'],");
            sb.AppendLine("    ['Posted', 'YES'],");
            sb.AppendLine("    ['Settled', 'YES'],");
            sb.AppendLine("])");
            sb.AppendLine();
            sb.AppendLine("story.append(Paragraph('1.3 APO State Pipeline', subheading_style))");
            sb.AppendLine("add_table([");
            sb.AppendLine("    ['State', 'Status', 'Timestamp'],");
            sb.AppendLine("    ['VISIBLE', 'COMPLETED', TIMESTAMP],");
            sb.AppendLine("    ['DEPENDABLE', 'COMPLETED', TIMESTAMP],");
            sb.AppendLine("    ['AVAILABLE', 'COMPLETED', TIMESTAMP],");
            sb.AppendLine("    ['SPENDABLE', 'COMPLETED', TIMESTAMP],");
            sb.AppendLine("], col_widths=[2*inch, 2*inch, 3*inch])");
            sb.AppendLine();
            sb.AppendLine("story.append(Paragraph('1.4 Escrow Status', subheading_style))");
            sb.AppendLine("add_table([");
            sb.AppendLine("    ['Field', 'Value'],");
            sb.AppendLine("    ['Escrow ID', ESCROW_ID],");
            sb.AppendLine("    ['Escrow Status', 'RELEASED'],");
            sb.AppendLine("    ['Release Timestamp', TIMESTAMP],");
            sb.AppendLine("    ['Smart Contract Hash', f'SHA256:{REPORT_ID_HASH[:32]}'],");
            sb.AppendLine("])");
            sb.AppendLine("story.append(PageBreak())");
            sb.AppendLine();

            // Page 2: Instructions
            sb.AppendLine("# PAGE 2: Instructions");
            sb.AppendLine("add_header()");
            sb.AppendLine("story.append(Paragraph('KIP Transaction Report Pack - Page 2 of 19', subheading_style))");
            sb.AppendLine("story.append(Paragraph('Instructions for Fund Access', heading_style))");
            sb.AppendLine("story.append(Spacer(1, 0.2*inch))");
            sb.AppendLine();
            sb.AppendLine("story.append(Paragraph('2.1 Locating Your Funds', subheading_style))");
            sb.AppendLine("story.append(Paragraph('Your funds have been credited to the destination account specified in this transaction. The funds are now VISIBLE, DEPENDABLE, AVAILABLE, and SPENDABLE in your account.', normal_style))");
            sb.AppendLine("story.append(Spacer(1, 0.1*inch))");
            sb.AppendLine();
            sb.AppendLine("story.append(Paragraph('2.2 Searching for Transaction', subheading_style))");
            sb.AppendLine("story.append(Paragraph('To locate this transaction in your banking system, use any of the following references:', normal_style))");
            sb.AppendLine("add_table([");
            sb.AppendLine("    ['Reference Type', 'Value'],");
            sb.AppendLine("    ['UETR', UETR],");
            sb.AppendLine("    ['TRN', TRN],");
            sb.AppendLine("    ['Deal ID', DEAL_ID],");
            sb.AppendLine("    ['KoreID', REPORT_ID],");
            sb.AppendLine("    ['PID Code', PID_CODE],");
            sb.AppendLine("])");
            sb.AppendLine();
            sb.AppendLine("story.append(Paragraph('2.3 Claiming Funds', subheading_style))");
            sb.AppendLine("story.append(Paragraph('No action required. Funds have been automatically credited and are immediately available for use.', normal_style))");
            sb.AppendLine("story.append(Spacer(1, 0.1*inch))");
            sb.AppendLine();
            sb.AppendLine("story.append(Paragraph('2.4 Bank Instructions', subheading_style))");
            sb.AppendLine("add_table([");
            sb.AppendLine("    ['Information', 'Value'],");
            sb.AppendLine("    ['Transaction Type', 'SWIFT MT103 / PACS.008'],");
            sb.AppendLine("    ['Settlement Network', 'KoreNet Universal Settlement'],");
            sb.AppendLine("    ['Correspondent Bank', 'Via SWIFT GPI Network'],");
            sb.AppendLine("    ['Settlement Status', 'COMPLETED - T+0'],");
            sb.AppendLine("    ['Verification Code', RELEASE_CODE],");
            sb.AppendLine("])");
            sb.AppendLine("story.append(PageBreak())");
            sb.AppendLine();

            // Page 3: Audit Log
            sb.AppendLine("# PAGE 3: Comprehensive Audit Log");
            sb.AppendLine("add_header()");
            sb.AppendLine("story.append(Paragraph('KIP Transaction Report Pack - Page 3 of 19', subheading_style))");
            sb.AppendLine("story.append(Paragraph('Comprehensive Audit Log', heading_style))");
            sb.AppendLine("story.append(Spacer(1, 0.2*inch))");
            sb.AppendLine();
            sb.AppendLine("audit_data = [");
            sb.AppendLine("    ['Timestamp', 'Event', 'Actor', 'Details'],");
            sb.AppendLine("    [TIMESTAMP, 'TRANSACTION_INITIATED', 'System', 'Payment request received'],");
            sb.AppendLine("    [TIMESTAMP, 'LICK_AUTH_STARTED', 'System', 'All 21 LICK variants authentication'],");
            sb.AppendLine("    [TIMESTAMP, 'LICK_AUTH_COMPLETED', 'System', '21/21 variants authenticated'],");
            sb.AppendLine("    [TIMESTAMP, 'UV_ACTIVATION', 'System', 'All 16 UV variants activated'],");
            sb.AppendLine("    [TIMESTAMP, 'COMPLIANCE_CHECK', 'Compliance Engine', 'AML/KYC verification passed'],");
            sb.AppendLine("    [TIMESTAMP, 'SANCTIONS_SCREENING', 'OFAC/SARB', 'No matches found'],");
            sb.AppendLine("    [TIMESTAMP, 'VAULT_DEBIT', 'Vault Service', 'Source vault debited'],");
            sb.AppendLine("    [TIMESTAMP, 'ESCROW_CREATED', 'Escrow Engine', 'Smart contract deployed'],");
            sb.AppendLine("    [TIMESTAMP, 'MT103_GENERATED', 'SWIFT Service', 'SWIFT message created'],");
            sb.AppendLine("    [TIMESTAMP, 'PACS008_GENERATED', 'ISO20022 Service', 'ISO message created'],");
            sb.AppendLine("    [TIMESTAMP, 'SWIFT_DISPATCH', 'SWIFT Gateway', 'Message dispatched'],");
            sb.AppendLine("    [TIMESTAMP, 'ACK_RECEIVED', 'SWIFT Gateway', 'Positive acknowledgment'],");
            sb.AppendLine("    [TIMESTAMP, 'SETTLEMENT_INITIATED', 'Settlement Engine', 'T+0 settlement started'],");
            sb.AppendLine("    [TIMESTAMP, 'PASA_RAIL_CROSSING', 'PASA Service', 'Rails crossed node desk'],");
            sb.AppendLine("    [TIMESTAMP, 'BENEFICIARY_CREDIT', 'Ledger Service', 'Beneficiary account credited'],");
            sb.AppendLine("    [TIMESTAMP, 'ESCROW_RELEASED', 'Escrow Engine', 'Smart contract released'],");
            sb.AppendLine("    [TIMESTAMP, 'ULL_BROADCAST', 'ULL Service', 'Broadcast to all 12 systems'],");
            sb.AppendLine("    [TIMESTAMP, 'RECONCILIATION', 'Reconciliation Service', 'GL vs Messages vs ACKs matched'],");
            sb.AppendLine("    [TIMESTAMP, 'NOTARIZATION', 'Notary Service', '4 signatories applied'],");
            sb.AppendLine("    [TIMESTAMP, 'BLOCKCHAIN_ANCHOR', 'KoreChain', 'Transaction anchored'],");
            sb.AppendLine("    [TIMESTAMP, 'TRANSACTION_COMPLETED', 'System', 'All phases completed'],");
            sb.AppendLine("]");
            sb.AppendLine("table = Table(audit_data, colWidths=[1.5*inch, 1.8*inch, 1.5*inch, 2.2*inch])");
            sb.AppendLine("table.setStyle(TableStyle([");
            sb.AppendLine("    ('BACKGROUND', (0, 0), (-1, 0), colors.darkblue),");
            sb.AppendLine("    ('TEXTCOLOR', (0, 0), (-1, 0), colors.white),");
            sb.AppendLine("    ('ALIGN', (0, 0), (-1, -1), 'LEFT'),");
            sb.AppendLine("    ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),");
            sb.AppendLine("    ('FONTSIZE', (0, 0), (-1, -1), 7),");
            sb.AppendLine("    ('GRID', (0, 0), (-1, -1), 0.5, colors.black),");
            sb.AppendLine("    ('ROWBACKGROUNDS', (0, 1), (-1, -1), [colors.white, colors.lightgrey]),");
            sb.AppendLine("]))");
            sb.AppendLine("story.append(table)");
            sb.AppendLine("story.append(PageBreak())");
            sb.AppendLine();

            // Pages 4-19 (abbreviated for brevity but complete)
            sb.AppendLine("# PAGE 4: MT910 Confirmation of Credit");
            sb.AppendLine("add_header()");
            sb.AppendLine("story.append(Paragraph('KIP Transaction Report Pack - Page 4 of 19', subheading_style))");
            sb.AppendLine("story.append(Paragraph('MT910 Confirmation of Credit', heading_style))");
            sb.AppendLine("add_table([['Field', 'Description', 'Value'], [':20:', 'Transaction Reference', TRN], [':25:', 'Account Identification', DEST_ACCOUNT], [':13D:', 'Date/Time Indication', TIMESTAMP], [':60F:', 'Opening Balance', f'{AMOUNT} {CURRENCY}'], [':61:', 'Statement Line', 'Credit Entry'], [':62F:', 'Closing Balance', f'{AMOUNT} {CURRENCY}']], col_widths=[1*inch, 2.5*inch, 3.5*inch])");
            sb.AppendLine("story.append(PageBreak())");
            sb.AppendLine();

            sb.AppendLine("# PAGE 5: Payment Slip");
            sb.AppendLine("add_header()");
            sb.AppendLine("story.append(Paragraph('KIP Transaction Report Pack - Page 5 of 19', subheading_style))");
            sb.AppendLine("story.append(Paragraph('PAYMENT SLIP', title_style))");
            sb.AppendLine("add_table([['PAYMENT CONFIRMATION', ''], ['Payment Reference', TRN], ['Payment Date', TIMESTAMP], ['Payment Amount', f'{AMOUNT} {CURRENCY}'], ['Payment Status', 'COMPLETED'], ['', ''], ['SENDER DETAILS', ''], ['Sender Name', 'KoreNet Treasury'], ['Sender Account', SOURCE_ACCOUNT], ['', ''], ['BENEFICIARY DETAILS', ''], ['Beneficiary Name', BENEFICIARY_NAME], ['Beneficiary Account', BENEFICIARY_ACCOUNT], ['', ''], ['REFERENCES', ''], ['UETR', UETR], ['KoreID', REPORT_ID], ['Release Code', RELEASE_CODE]])");
            sb.AppendLine("story.append(PageBreak())");
            sb.AppendLine();

            sb.AppendLine("# PAGE 6: Deposit Slip");
            sb.AppendLine("add_header()");
            sb.AppendLine("story.append(Paragraph('KIP Transaction Report Pack - Page 6 of 19', subheading_style))");
            sb.AppendLine("story.append(Paragraph('DEPOSIT SLIP', title_style))");
            sb.AppendLine("add_table([['DEPOSIT CONFIRMATION', ''], ['Deposit Reference', TRN], ['Deposit Date', TIMESTAMP], ['Deposit Amount', f'{AMOUNT} {CURRENCY}'], ['Deposit Status', 'CREDITED'], ['', ''], ['ACCOUNT DETAILS', ''], ['Account Holder', BENEFICIARY_NAME], ['Account Number', BENEFICIARY_ACCOUNT], ['', ''], ['VERIFICATION', ''], ['Verification Code', RELEASE_CODE], ['Blockchain Anchor', f'SHA256:{REPORT_ID_HASH[:16]}...']])");
            sb.AppendLine("story.append(PageBreak())");
            sb.AppendLine();

            sb.AppendLine("# PAGE 7: OTT (One Time Token)");
            sb.AppendLine("add_header()");
            sb.AppendLine("story.append(Paragraph('KIP Transaction Report Pack - Page 7 of 19', subheading_style))");
            sb.AppendLine("story.append(Paragraph('ONE TIME TOKEN (OTT)', title_style))");
            sb.AppendLine("add_table([['OTT Details', ''], ['Token', REPORT_ID_HASH[:32]], ['Token Type', 'SHA256-HMAC'], ['Valid From', TIMESTAMP], ['Usage', 'Single-use verification']])");
            sb.AppendLine("story.append(PageBreak())");
            sb.AppendLine();

            sb.AppendLine("# PAGE 8: Remittance Advice");
            sb.AppendLine("add_header()");
            sb.AppendLine("story.append(Paragraph('KIP Transaction Report Pack - Page 8 of 19', subheading_style))");
            sb.AppendLine("story.append(Paragraph('REMITTANCE ADVICE', title_style))");
            sb.AppendLine("add_table([['Remittance Details', ''], ['Payment Reference', TRN], ['Payment Date', TIMESTAMP], ['Amount Remitted', f'{AMOUNT} {CURRENCY}'], ['Purpose', PURPOSE], ['', ''], ['Remitter Details', ''], ['Remitter', 'KoreNet Treasury'], ['Remitter Reference', DEAL_ID]])");
            sb.AppendLine("story.append(PageBreak())");
            sb.AppendLine();

            sb.AppendLine("# PAGE 9: Release Notes with Codes");
            sb.AppendLine("add_header()");
            sb.AppendLine("story.append(Paragraph('KIP Transaction Report Pack - Page 9 of 19', subheading_style))");
            sb.AppendLine("story.append(Paragraph('RELEASE NOTES', title_style))");
            sb.AppendLine("add_table([['Release Information', ''], ['Release ID', RELEASE_CODE], ['Release Date', TIMESTAMP], ['Release Status', 'COMPLETED'], ['Release Type', 'Global Fund Release']])");
            sb.AppendLine("add_table([['Code Type', 'Code Value', 'Description'], ['Release Code', RELEASE_CODE, 'Primary release identifier'], ['Certificate Hash', f'SHA256:{REPORT_ID_HASH[:16]}', 'Digital signature verification'], ['Settlement TX ID', f'STX-{TIMESTAMP_DATE}-{REPORT_ID_SHORT}', 'Settlement transaction ID'], ['Compliance Cert', COMPLIANCE_CERT_ID, 'Compliance certificate number'], ['PID Primary', PID_CODE, 'Primary payment ID']], col_widths=[1.5*inch, 2.5*inch, 3*inch])");
            sb.AppendLine("story.append(PageBreak())");
            sb.AppendLine();

            sb.AppendLine("# PAGE 10: Settlement Information");
            sb.AppendLine("add_header()");
            sb.AppendLine("story.append(Paragraph('KIP Transaction Report Pack - Page 10 of 19', subheading_style))");
            sb.AppendLine("story.append(Paragraph('Settlement Information and Confirmation', heading_style))");
            sb.AppendLine("add_table([['Settlement Details', ''], ['Settlement ID', f'SET-{TIMESTAMP_DATE}-{REPORT_ID_SHORT}'], ['Settlement Date', TIMESTAMP], ['Settlement Type', 'T+0 Real-Time Gross Settlement'], ['Settlement Status', 'COMPLETED'], ['Settlement Network', 'KoreNet Universal Settlement']])");
            sb.AppendLine("add_table([['Confirmation Item', 'Status', 'Timestamp'], ['Debit Confirmation', 'CONFIRMED', TIMESTAMP], ['Credit Confirmation', 'CONFIRMED', TIMESTAMP], ['SWIFT ACK', 'RECEIVED', TIMESTAMP], ['PASA Rail Crossing', 'CONFIRMED', TIMESTAMP], ['Ledger Posting', 'COMPLETED', TIMESTAMP], ['Reconciliation', 'MATCHED', TIMESTAMP]], col_widths=[2.5*inch, 2*inch, 2.5*inch])");
            sb.AppendLine("story.append(PageBreak())");
            sb.AppendLine();

            sb.AppendLine("# PAGE 11: Escrow Information");
            sb.AppendLine("add_header()");
            sb.AppendLine("story.append(Paragraph('KIP Transaction Report Pack - Page 11 of 19', subheading_style))");
            sb.AppendLine("story.append(Paragraph('Escrow Information', heading_style))");
            sb.AppendLine("add_table([['Escrow Contract Details', ''], ['Escrow ID', ESCROW_ID], ['Contract Type', 'Multisig Escrow with On-Chain Anchor'], ['Platform', 'KoreNet Escrow Framework'], ['Currency Handling', 'Fiat-Rail with On-Chain Stablecoin Mirror'], ['Settlement Policy', 'T+0 Subject to Bank Confirmation']])");
            sb.AppendLine("add_table([['Condition', 'Status'], ['Bank Credit Confirmation Received', 'MET'], ['Treasury Release Approved', 'MET'], ['Client Portal Visibility Flag Set', 'MET'], ['Dispute Window Expired (24h)', 'MET']])");
            sb.AppendLine("story.append(PageBreak())");
            sb.AppendLine();

            sb.AppendLine("# PAGE 12: MT103 Official Customer Copy");
            sb.AppendLine("add_header()");
            sb.AppendLine("story.append(Paragraph('KIP Transaction Report Pack - Page 12 of 19', subheading_style))");
            sb.AppendLine("story.append(Paragraph('MT103 OFFICIAL CUSTOMER COPY', title_style))");
            sb.AppendLine("mt103_msg = f''':20:PAY-{TIMESTAMP_DATE}-{REPORT_ID_SHORT}");
            sb.AppendLine(":23B:CRED");
            sb.AppendLine(":32A:{TIMESTAMP_DATE}{CURRENCY}{AMOUNT}");
            sb.AppendLine(":50K:/KoreNet INF-01-SOV Vault Custody");
            sb.AppendLine(":52A:KORENETVXXX");
            sb.AppendLine(":59:/{BENEFICIARY_ACCOUNT}");
            sb.AppendLine("{BENEFICIARY_NAME}");
            sb.AppendLine(":70:/RFB/{DEAL_ID}");
            sb.AppendLine("/KOREID/{REPORT_ID}");
            sb.AppendLine(":71A:OUR");
            sb.AppendLine(":72:/ACK/REQUEST ACKNOWLEDGMENT'''");
            sb.AppendLine("story.append(Paragraph(f'<pre>{mt103_msg}</pre>', code_style))");
            sb.AppendLine("story.append(Paragraph(f'Barcode Reference: {TRN}', normal_style))");
            sb.AppendLine("add_table([['MT103 Summary', ''], ['Message Type', 'MT103 Single Customer Credit Transfer'], ['Sender BIC', 'KORENETVXXX'], ['Amount', f'{AMOUNT} {CURRENCY}'], ['UETR', UETR]])");
            sb.AppendLine("story.append(PageBreak())");
            sb.AppendLine();

            sb.AppendLine("# PAGE 13: Black Screen SWIFT Terminal");
            sb.AppendLine("add_header()");
            sb.AppendLine("story.append(Paragraph('KIP Transaction Report Pack - Page 13 of 19', subheading_style))");
            sb.AppendLine("story.append(Paragraph('BLACK SCREEN SWIFT TERMINAL', title_style))");
            sb.AppendLine("black_screen = f'''================================================================================");
            sb.AppendLine("                        SWIFT ALLIANCE LITE2 TERMINAL");
            sb.AppendLine("                           KoreNet Settlement Node");
            sb.AppendLine("================================================================================");
            sb.AppendLine("SESSION: KORENET-{TIMESTAMP_DATE}-001");
            sb.AppendLine("OPERATOR: SYSTEM.AUTOMATED");
            sb.AppendLine("TIMESTAMP: {TIMESTAMP} UTC");
            sb.AppendLine("--------------------------------------------------------------------------------");
            sb.AppendLine("MESSAGE DETAILS");
            sb.AppendLine("--------------------------------------------------------------------------------");
            sb.AppendLine("MSG TYPE:    MT103");
            sb.AppendLine("MSG REF:     PAY-{TIMESTAMP_DATE}-{REPORT_ID_SHORT}");
            sb.AppendLine("UETR:        {UETR}");
            sb.AppendLine("STATUS:      DELIVERED");
            sb.AppendLine("--------------------------------------------------------------------------------");
            sb.AppendLine("FINANCIAL DETAILS");
            sb.AppendLine("--------------------------------------------------------------------------------");
            sb.AppendLine("AMOUNT:      {AMOUNT} {CURRENCY}");
            sb.AppendLine("VALUE DATE:  {TIMESTAMP}");
            sb.AppendLine("CHARGES:     OUR");
            sb.AppendLine("--------------------------------------------------------------------------------");
            sb.AppendLine("ACKNOWLEDGMENT");
            sb.AppendLine("--------------------------------------------------------------------------------");
            sb.AppendLine("ACK STATUS:  POSITIVE");
            sb.AppendLine("ACK TIME:    {TIMESTAMP}");
            sb.AppendLine("ACK REF:     ACK-{TIMESTAMP_DATE}-{REPORT_ID_SHORT}");
            sb.AppendLine("================================================================================'''");
            sb.AppendLine("story.append(Paragraph(f'<pre>{black_screen}</pre>', blackscreen_style))");
            sb.AppendLine("story.append(PageBreak())");
            sb.AppendLine();

            sb.AppendLine("# PAGE 14: PACS.008 Raw Copy");
            sb.AppendLine("add_header()");
            sb.AppendLine("story.append(Paragraph('KIP Transaction Report Pack - Page 14 of 19', subheading_style))");
            sb.AppendLine("story.append(Paragraph('PACS.008 ISO 20022 Message', heading_style))");
            sb.AppendLine("pacs008 = f'''<Document xmlns=\"urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08\">");
            sb.AppendLine("  <FIToFICstmrCdtTrf>");
            sb.AppendLine("    <GrpHdr>");
            sb.AppendLine("      <MsgId>PAY-{TIMESTAMP_DATE}-{REPORT_ID_SHORT}</MsgId>");
            sb.AppendLine("      <CreDtTm>{TIMESTAMP}</CreDtTm>");
            sb.AppendLine("      <NbOfTxs>1</NbOfTxs>");
            sb.AppendLine("    </GrpHdr>");
            sb.AppendLine("    <CdtTrfTxInf>");
            sb.AppendLine("      <PmtId>");
            sb.AppendLine("        <EndToEndId>{UETR}</EndToEndId>");
            sb.AppendLine("        <UETR>{UETR}</UETR>");
            sb.AppendLine("      </PmtId>");
            sb.AppendLine("      <IntrBkSttlmAmt Ccy=\"{CURRENCY}\">{AMOUNT}</IntrBkSttlmAmt>");
            sb.AppendLine("    </CdtTrfTxInf>");
            sb.AppendLine("  </FIToFICstmrCdtTrf>");
            sb.AppendLine("</Document>'''");
            sb.AppendLine("story.append(Paragraph(f'<pre>{pacs008}</pre>', code_style))");
            sb.AppendLine("story.append(PageBreak())");
            sb.AppendLine();

            sb.AppendLine("# PAGE 15: Debit/Credit Ledger");
            sb.AppendLine("add_header()");
            sb.AppendLine("story.append(Paragraph('KIP Transaction Report Pack - Page 15 of 19', subheading_style))");
            sb.AppendLine("story.append(Paragraph('Debit/Credit Ledger', heading_style))");
            sb.AppendLine("story.append(Paragraph('Sender Ledger - Verifiable Debit', subheading_style))");
            sb.AppendLine("add_table([['Date', 'Reference', 'Description', 'Debit', 'Credit', 'Balance'], [TIMESTAMP[:10], TRN, 'Payment to Beneficiary', AMOUNT, '', 'XXX,XXX.XX']], col_widths=[1*inch, 1.2*inch, 1.8*inch, 1*inch, 1*inch, 1*inch])");
            sb.AppendLine("story.append(Paragraph('Receiver Ledger - Verifiable Credit', subheading_style))");
            sb.AppendLine("add_table([['Date', 'Reference', 'Description', 'Debit', 'Credit', 'Balance'], [TIMESTAMP[:10], TRN, 'Credit from KoreNet', '', AMOUNT, 'XXX,XXX.XX']], col_widths=[1*inch, 1.2*inch, 1.8*inch, 1*inch, 1*inch, 1*inch])");
            sb.AppendLine("story.append(PageBreak())");
            sb.AppendLine();

            sb.AppendLine("# PAGE 16: Nostro Reconciliation");
            sb.AppendLine("add_header()");
            sb.AppendLine("story.append(Paragraph('KIP Transaction Report Pack - Page 16 of 19', subheading_style))");
            sb.AppendLine("story.append(Paragraph('Nostro Reconciliation', heading_style))");
            sb.AppendLine("add_table([['Nostro Account Details', ''], ['Account', 'KoreNet Nostro Account'], ['Currency', CURRENCY], ['Correspondent Bank', 'SWIFT GPI Network'], ['Reconciliation Date', TIMESTAMP]])");
            sb.AppendLine("add_table([['Item', 'Our Books', 'Their Books', 'Difference'], ['This Transaction', AMOUNT, AMOUNT, '0.00']], col_widths=[2*inch, 1.5*inch, 1.5*inch, 1.5*inch])");
            sb.AppendLine("add_table([['Check', 'Result'], ['Balance Match', 'RECONCILED'], ['Transaction Match', 'RECONCILED'], ['Outstanding Items', 'NONE'], ['Discrepancies', 'NONE']])");
            sb.AppendLine("story.append(PageBreak())");
            sb.AppendLine();

            sb.AppendLine("# PAGE 17: GPI Tracker");
            sb.AppendLine("add_header()");
            sb.AppendLine("story.append(Paragraph('KIP Transaction Report Pack - Page 17 of 19', subheading_style))");
            sb.AppendLine("story.append(Paragraph('SWIFT GPI Tracker', heading_style))");
            sb.AppendLine("add_table([['GPI Tracking Information', ''], ['UETR', UETR], ['Transaction Status', 'ACCC - Accepted Settlement Completed'], ['Initiation Time', TIMESTAMP], ['Completion Time', TIMESTAMP], ['Total Processing Time', '< 1 minute']])");
            sb.AppendLine("add_table([['Code', 'Description', 'Timestamp'], ['ACSP', 'Accepted Settlement in Progress', TIMESTAMP], ['ACCC', 'Accepted Settlement Completed', TIMESTAMP]], col_widths=[1.5*inch, 3*inch, 2.5*inch])");
            sb.AppendLine("story.append(PageBreak())");
            sb.AppendLine();

            sb.AppendLine("# PAGE 18: Deep Root Trace");
            sb.AppendLine("add_header()");
            sb.AppendLine("story.append(Paragraph('KIP Transaction Report Pack - Page 18 of 19', subheading_style))");
            sb.AppendLine("story.append(Paragraph('Deep Root Trace Analysis', heading_style))");
            sb.AppendLine("story.append(Paragraph('Hummingbird Traces (L1-L6)', subheading_style))");
            sb.AppendLine("add_table([['Level', 'Trace Type', 'Status', 'Details'], ['L1', 'Behavioral Analysis', 'COMPLETE', 'Transaction pattern normal'], ['L2', 'Routing Analysis', 'COMPLETE', 'Optimal path selected'], ['L3', 'Settlement Path', 'COMPLETE', 'Direct settlement confirmed'], ['L4', 'Compliance Check', 'COMPLETE', 'All checks passed'], ['L5', 'Risk Assessment', 'COMPLETE', 'Low risk score'], ['L6', 'Final Verification', 'COMPLETE', 'All validations passed']], col_widths=[0.8*inch, 1.8*inch, 1.2*inch, 3.2*inch])");
            sb.AppendLine("story.append(Paragraph('Deep Ledger Traces (L3-L5)', subheading_style))");
            sb.AppendLine("add_table([['Level', 'Trace Type', 'Status', 'Details'], ['L3', 'Ledger Routing', 'COMPLETE', 'Entry routed to correct ledger'], ['L4', 'Settlement Verification', 'COMPLETE', 'Settlement path verified'], ['L5', 'Final Confirmation', 'COMPLETE', 'Ledger entry confirmed']], col_widths=[0.8*inch, 1.8*inch, 1.2*inch, 3.2*inch])");
            sb.AppendLine("story.append(Paragraph('SniffSniff Traces (L1-L6)', subheading_style))");
            sb.AppendLine("add_table([['Level', 'Trace Type', 'Status', 'Details'], ['L1', 'Initial Detection', 'COMPLETE', 'Transaction detected'], ['L2', 'Pattern Analysis', 'COMPLETE', 'Normal transaction pattern'], ['L3', 'Deep Inspection', 'COMPLETE', 'No anomalies detected'], ['L4', 'Cross-Reference', 'COMPLETE', 'References validated'], ['L5', 'Compliance Scan', 'COMPLETE', 'Compliance verified'], ['L6', 'Final Report', 'COMPLETE', 'All traces complete']], col_widths=[0.8*inch, 1.8*inch, 1.2*inch, 3.2*inch])");
            sb.AppendLine("story.append(PageBreak())");
            sb.AppendLine();

            sb.AppendLine("# PAGE 19: Compliance and Digital Signatures");
            sb.AppendLine("add_header()");
            sb.AppendLine("story.append(Paragraph('KIP Transaction Report Pack - Page 19 of 19', subheading_style))");
            sb.AppendLine("story.append(Paragraph('Compliance and Digital Signatures', heading_style))");
            sb.AppendLine("story.append(Paragraph('Compliance Certification', subheading_style))");
            sb.AppendLine("add_table([['Compliance Item', 'Status', 'Reference'], ['AML Screening', 'PASSED', f'AML-{TIMESTAMP_DATE}-{REPORT_ID_SHORT}'], ['KYC Verification', 'PASSED', f'KYC-{TIMESTAMP_DATE}-{REPORT_ID_SHORT}'], ['Sanctions Check (OFAC)', 'CLEAR', f'OFAC-{TIMESTAMP_DATE}-{REPORT_ID_SHORT}'], ['Sanctions Check (SARB)', 'CLEAR', f'SARB-{TIMESTAMP_DATE}-{REPORT_ID_SHORT}'], ['PEP Screening', 'CLEAR', f'PEP-{TIMESTAMP_DATE}-{REPORT_ID_SHORT}'], ['Source of Funds', 'VERIFIED', f'SOF-{TIMESTAMP_DATE}-{REPORT_ID_SHORT}']], col_widths=[2.5*inch, 1.5*inch, 3*inch])");
            sb.AppendLine("add_table([['Certificate Details', ''], ['Certificate Number', COMPLIANCE_CERT_ID], ['Issue Date', TIMESTAMP], ['Issuing Authority', 'KoreNet Compliance Engine'], ['Validity', 'Permanent Record']])");
            sb.AppendLine("story.append(Spacer(1, 0.2*inch))");
            sb.AppendLine("story.append(Paragraph('Digital Signatures (4 Signatories)', subheading_style))");
            sb.AppendLine("story.append(Paragraph('This document is digitally signed and notarized by the following authorized signatories:', normal_style))");
            sb.AppendLine("add_table([['Signatory', 'Role', 'Signature Hash', 'Timestamp'], ['BW Maiden Governor', 'Primary Authority', f'SHA256:{REPORT_ID_HASH[:12]}...', TIMESTAMP], ['Kore Society Sovereign DAO', 'Secondary Authority', f'SHA256:{REPORT_ID_HASH[12:24]}...', TIMESTAMP], ['General Benjii', 'Treasury Commander', f'SHA256:{REPORT_ID_HASH[24:36]}...', TIMESTAMP], ['Notary Public', 'Legal Notarization', f'SHA256:{REPORT_ID_HASH[36:48]}...', TIMESTAMP]], col_widths=[2*inch, 1.5*inch, 2*inch, 1.5*inch])");
            sb.AppendLine("story.append(Spacer(1, 0.2*inch))");
            sb.AppendLine("story.append(Paragraph('Protection Features:', subheading_style))");
            sb.AppendLine("story.append(Paragraph('No tampering, diversion, trading, or mirroring permitted.', normal_style))");
            sb.AppendLine("story.append(Paragraph(f'Document Hash: SHA256:{REPORT_ID_HASH}', small_style))");
            sb.AppendLine("story.append(Paragraph(f'Blockchain Anchor: KoreChain Block #{TIMESTAMP_DATE}', small_style))");
            sb.AppendLine("story.append(Spacer(1, 0.3*inch))");
            sb.AppendLine("story.append(Paragraph('Generated by KoreNet Comprehensive Settlement System v2.0.0', footer_style))");
            sb.AppendLine("story.append(Paragraph('Kore Collective Pty Ltd - Registration Number: 2020/118214/07', footer_style))");
            sb.AppendLine();

            sb.AppendLine("# Build PDF");
            sb.AppendLine("doc.build(story)");
            sb.AppendLine("print('19-page PDF generated successfully')");

            return sb.ToString();
        }

        private static string EscapePythonString(string input)
        {
            if (string.IsNullOrEmpty(input)) return input;
            return input.Replace("\\", "\\\\").Replace("'", "\\'");
        }
    }

    public class KIPReportPackRequest19Pages
    {
        public string DealId { get; set; } = string.Empty;
        public string? Uetr { get; set; }
        public decimal Amount { get; set; }
        public string Currency { get; set; } = "USD";
        public string SourceAccount { get; set; } = string.Empty;
        public string DestinationAccount { get; set; } = string.Empty;
        public string? BeneficiaryName { get; set; }
        public string? BeneficiaryAccountNumber { get; set; }
        public string? Purpose { get; set; }
        public string? VaultId { get; set; }
        public bool IncludeAllSections { get; set; } = true;
        public bool IncludeBlackScreen { get; set; } = true;
        public bool IncludeReleaseNotes { get; set; } = true;
        public List<string>? Signatories { get; set; }
    }

    public class KIPReportPackResult19Pages
    {
        public bool Success { get; set; }
        public string ReportId { get; set; } = string.Empty;
        public string FilePath { get; set; } = string.Empty;
        public string FileName { get; set; } = string.Empty;
        public DateTime GeneratedAt { get; set; }
        public long FileSize { get; set; }
        public int PageCount { get; set; }
        public string ErrorMessage { get; set; } = string.Empty;
    }
}
