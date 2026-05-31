using System.Globalization;
using KoreNet.API.Models;
using QuestPDF.Elements.Table;
using QuestPDF.Fluent;
using QuestPDF.Helpers;
using QuestPDF.Infrastructure;

namespace KoreNet.API.Services
{
    public interface IBankStatementPdfService
    {
        byte[] GeneratePdf(ComprehensiveBankStatement statement);
    }

    public class BankStatementPdfService : IBankStatementPdfService
    {
        private readonly ILogger<BankStatementPdfService> _logger;

        private const float DefaultFontSize = 9f;
        private const float SmallFontSize = 7.5f;
        private const float TinyFontSize = 6.5f;
        private const float MicroFontSize = 6f;
        private const float SectionTitleFontSize = 10f;
        private const float PageTitleFontSize = 13f;
        private const string DefaultFontFamily = "Arial";

        public BankStatementPdfService(ILogger<BankStatementPdfService> logger)
        {
            _logger = logger;
        }

        public byte[] GeneratePdf(ComprehensiveBankStatement statement)
        {
            _logger.LogInformation(
                "[BANK-STATEMENT-PDF] Generating PDF for statement {StatementId}",
                statement.StatementId);

            var document = Document.Create(container =>
            {
                // ── Page 1: Cover / Account Summary ─────────────────────────────
                container.Page(page =>
                {
                    page.Size(PageSizes.A4);
                    page.Margin(36);
                    page.DefaultTextStyle(t => t.FontSize(DefaultFontSize).FontFamily(DefaultFontFamily));

                    AddHeader(page, statement);
                    AddCoverContent(page, statement);
                    AddFooter(page, statement);
                });

                // ── Page 2: Transaction History ──────────────────────────────────
                container.Page(page =>
                {
                    page.Size(PageSizes.A4);
                    page.Margin(36);
                    page.DefaultTextStyle(t => t.FontSize(DefaultFontSize).FontFamily(DefaultFontFamily));

                    AddHeader(page, statement);
                    AddTransactionContent(page, statement);
                    AddFooter(page, statement);
                });

                // ── Page 3: Authentication & Compliance ──────────────────────────
                container.Page(page =>
                {
                    page.Size(PageSizes.A4);
                    page.Margin(36);
                    page.DefaultTextStyle(t => t.FontSize(DefaultFontSize).FontFamily(DefaultFontFamily));

                    AddHeader(page, statement);
                    AddAuthenticationContent(page, statement);
                    AddFooter(page, statement);
                });
            });

            return document.GeneratePdf();
        }

        // ── Shared header ──────────────────────────────────────────────────────

        private static void AddHeader(PageDescriptor page, ComprehensiveBankStatement statement)
        {
            page.Header().PaddingBottom(8).Row(row =>
            {
                row.RelativeItem().Column(col =>
                {
                    col.Item().Text("KORE COLLECTIVE (PTY) LTD")
                        .FontSize(16).Bold().FontColor(Colors.Blue.Darken3);
                    col.Item().Text($"Reg No: {statement.Branding.RegistrationNumber}")
                        .FontSize(8).FontColor(Colors.Grey.Darken1);
                    col.Item().Text(statement.Branding.Platform + " v" + statement.Branding.Version)
                        .FontSize(8).FontColor(Colors.Grey.Darken1);
                });

                row.ConstantItem(160).Column(col =>
                {
                    col.Item().Border(1).BorderColor(Colors.Blue.Medium)
                        .Background(Colors.Blue.Lighten4).Padding(6)
                        .Column(inner =>
                        {
                            inner.Item().Text("BANK STATEMENT").FontSize(11).Bold()
                                .AlignCenter().FontColor(Colors.Blue.Darken3);
                            inner.Item().Text(statement.Period.PeriodDescription)
                                .FontSize(7).AlignCenter().FontColor(Colors.Grey.Darken2);
                            inner.Item().Text($"ID: {statement.StatementId}")
                                .FontSize(6).AlignCenter().FontColor(Colors.Grey.Darken1);
                        });
                });
            });

            page.Header().PaddingBottom(4)
                .LineHorizontal(1.5f).LineColor(Colors.Blue.Darken2);
        }

        private static void AddFooter(PageDescriptor page, ComprehensiveBankStatement statement)
        {
            page.Footer()
                .PaddingTop(4)
                .BorderTop(0.5f).BorderColor(Colors.Grey.Lighten1)
                .Row(row =>
                {
                    row.RelativeItem().Text(
                        statement.Branding.ConfidentialityNotice)
                        .FontSize(6).FontColor(Colors.Grey.Medium).Italic();

                    row.ConstantItem(100).AlignRight()
                        .Text(text =>
                        {
                            text.Span("Page ").FontSize(7).FontColor(Colors.Grey.Darken1);
                            text.CurrentPageNumber().FontSize(7).FontColor(Colors.Grey.Darken1);
                            text.Span(" of ").FontSize(7).FontColor(Colors.Grey.Darken1);
                            text.TotalPages().FontSize(7).FontColor(Colors.Grey.Darken1);
                        });
                });
        }

        // ── Page 1 content ────────────────────────────────────────────────────

        private static void AddCoverContent(PageDescriptor page, ComprehensiveBankStatement statement)
        {
            page.Content().PaddingVertical(8).Column(col =>
            {
                // Title
                col.Item().PaddingBottom(12)
                    .Text(statement.Branding.StatementTitle)
                    .FontSize(14).Bold().AlignCenter().FontColor(Colors.Blue.Darken2);

                // Account Details
                col.Item().PaddingBottom(6)
                    .Text("ACCOUNT DETAILS").FontSize(11).Bold().FontColor(Colors.Blue.Darken2);
                col.Item().LineHorizontal(0.5f).LineColor(Colors.Blue.Lighten2);

                col.Item().PaddingTop(6).Table(table =>
                {
                    table.ColumnsDefinition(c =>
                    {
                        c.RelativeColumn(2);
                        c.RelativeColumn(3);
                        c.RelativeColumn(2);
                        c.RelativeColumn(3);
                    });

                    void LabelCell(ITableCellContainer cell, string text) =>
                        cell.Background(Colors.Grey.Lighten4).Padding(4)
                            .Text(text).Bold().FontSize(8);

                    void ValueCell(ITableCellContainer cell, string text) =>
                        cell.Padding(4).Text(text).FontSize(8);

                    LabelCell(table.Cell(), "Account Holder");
                    ValueCell(table.Cell(), statement.Account.AccountHolder);
                    LabelCell(table.Cell(), "Account Number");
                    ValueCell(table.Cell(), MaskAccount(statement.Account.AccountNumber));

                    LabelCell(table.Cell(), "Bank");
                    ValueCell(table.Cell(), statement.Account.BankName);
                    LabelCell(table.Cell(), "Branch Code");
                    ValueCell(table.Cell(), statement.Account.BranchCode);

                    LabelCell(table.Cell(), "SWIFT / BIC");
                    ValueCell(table.Cell(), statement.Account.SwiftCode);
                    LabelCell(table.Cell(), "Currency");
                    ValueCell(table.Cell(), statement.Account.Currency);

                    LabelCell(table.Cell(), "Account Type");
                    ValueCell(table.Cell(), statement.Account.AccountType);
                    LabelCell(table.Cell(), "KoreID");
                    ValueCell(table.Cell(), statement.Account.KoreId);
                });

                // Statement Period
                col.Item().PaddingTop(14).PaddingBottom(6)
                    .Text("STATEMENT PERIOD").FontSize(11).Bold().FontColor(Colors.Blue.Darken2);
                col.Item().LineHorizontal(0.5f).LineColor(Colors.Blue.Lighten2);

                col.Item().PaddingTop(6).Table(table =>
                {
                    table.ColumnsDefinition(c =>
                    {
                        c.RelativeColumn(2);
                        c.RelativeColumn(3);
                        c.RelativeColumn(2);
                        c.RelativeColumn(3);
                    });

                    void LabelCell(ITableCellContainer cell, string text) =>
                        cell.Background(Colors.Grey.Lighten4).Padding(4)
                            .Text(text).Bold().FontSize(8);

                    void ValueCell(ITableCellContainer cell, string text) =>
                        cell.Padding(4).Text(text).FontSize(8);

                    LabelCell(table.Cell(), "From Date");
                    ValueCell(table.Cell(), statement.Period.FromDate.ToString("dd MMM yyyy", CultureInfo.InvariantCulture));
                    LabelCell(table.Cell(), "To Date");
                    ValueCell(table.Cell(), statement.Period.ToDate.ToString("dd MMM yyyy", CultureInfo.InvariantCulture));

                    LabelCell(table.Cell(), "Total Days");
                    ValueCell(table.Cell(), statement.Period.TotalDays.ToString());
                    LabelCell(table.Cell(), "Generated At");
                    ValueCell(table.Cell(), statement.GeneratedAt.ToString("dd MMM yyyy HH:mm:ss UTC", CultureInfo.InvariantCulture));
                });

                // Balance Summary
                col.Item().PaddingTop(14).PaddingBottom(6)
                    .Text("BALANCE SUMMARY").FontSize(11).Bold().FontColor(Colors.Blue.Darken2);
                col.Item().LineHorizontal(0.5f).LineColor(Colors.Blue.Lighten2);

                col.Item().PaddingTop(6).Table(table =>
                {
                    table.ColumnsDefinition(c =>
                    {
                        c.RelativeColumn(2);
                        c.RelativeColumn(3);
                        c.RelativeColumn(2);
                        c.RelativeColumn(3);
                    });

                    void LabelCell(ITableCellContainer cell, string text) =>
                        cell.Background(Colors.Grey.Lighten4).Padding(4)
                            .Text(text).Bold().FontSize(8);

                    void AmountCell(ITableCellContainer cell, decimal amount, bool highlight = false)
                    {
                        var txt = $"{statement.BalanceSummary.Currency} {amount:N2}";
                        if (highlight)
                            cell.Background(Colors.Blue.Lighten5).Padding(4).Text(txt).Bold().FontSize(8).FontColor(Colors.Blue.Darken3);
                        else
                            cell.Padding(4).Text(txt).FontSize(8);
                    }

                    LabelCell(table.Cell(), "Opening Balance");
                    AmountCell(table.Cell(), statement.BalanceSummary.OpeningBalance);
                    LabelCell(table.Cell(), "Closing Balance");
                    AmountCell(table.Cell(), statement.BalanceSummary.ClosingBalance, highlight: true);

                    LabelCell(table.Cell(), "Available Balance");
                    AmountCell(table.Cell(), statement.BalanceSummary.AvailableBalance, highlight: true);
                    LabelCell(table.Cell(), "Booked Balance");
                    AmountCell(table.Cell(), statement.BalanceSummary.BookedBalance);
                });

                // Transaction Summary
                col.Item().PaddingTop(14).PaddingBottom(6)
                    .Text("TRANSACTION SUMMARY").FontSize(11).Bold().FontColor(Colors.Blue.Darken2);
                col.Item().LineHorizontal(0.5f).LineColor(Colors.Blue.Lighten2);

                col.Item().PaddingTop(6).Table(table =>
                {
                    table.ColumnsDefinition(c =>
                    {
                        c.RelativeColumn(2);
                        c.RelativeColumn(2);
                        c.RelativeColumn(2);
                        c.RelativeColumn(2);
                    });

                    void HeaderCell(ITableCellContainer cell, string text) =>
                        cell.Background(Colors.Blue.Darken2).Padding(5)
                            .Text(text).Bold().FontSize(8).FontColor(Colors.White);

                    void DataCell(ITableCellContainer cell, string text) =>
                        cell.BorderBottom(0.3f).BorderColor(Colors.Grey.Lighten2)
                            .Padding(4).Text(text).FontSize(8);

                    HeaderCell(table.Cell(), "Total Transactions");
                    HeaderCell(table.Cell(), "Total Credits");
                    HeaderCell(table.Cell(), "Total Debits");
                    HeaderCell(table.Cell(), "Net Amount");

                    DataCell(table.Cell(), statement.TransactionSummary.TotalTransactions.ToString());
                    DataCell(table.Cell(), $"{statement.BalanceSummary.Currency} {statement.TransactionSummary.TotalCreditAmount:N2} ({statement.TransactionSummary.TotalCredits})");
                    DataCell(table.Cell(), $"{statement.BalanceSummary.Currency} {statement.TransactionSummary.TotalDebitAmount:N2} ({statement.TransactionSummary.TotalDebits})");
                    DataCell(table.Cell(), $"{statement.BalanceSummary.Currency} {statement.TransactionSummary.NetAmount:N2}");
                });
            });
        }

        // ── Page 2 content ────────────────────────────────────────────────────

        private static void AddTransactionContent(PageDescriptor page, ComprehensiveBankStatement statement)
        {
            page.Content().PaddingVertical(8).Column(col =>
            {
                col.Item().PaddingBottom(10)
                    .Text("TRANSACTION HISTORY — 90 DAY PERIOD")
                    .FontSize(13).Bold().AlignCenter().FontColor(Colors.Blue.Darken2);

                col.Item().Table(table =>
                {
                    table.ColumnsDefinition(c =>
                    {
                        c.ConstantColumn(58);  // Date
                        c.RelativeColumn(3);   // Description / Reference
                        c.ConstantColumn(20);  // CR/DR
                        c.ConstantColumn(72);  // Amount
                        c.ConstantColumn(72);  // Running Balance
                        c.ConstantColumn(40);  // Status
                    });

                    // Table header
                    void HeaderCell(ITableCellContainer cell, string text) =>
                        cell.Background(Colors.Blue.Darken2).Padding(4)
                            .Text(text).Bold().FontSize(7.5f).FontColor(Colors.White).AlignCenter();

                    HeaderCell(table.Cell(), "Date");
                    HeaderCell(table.Cell(), "Description / Reference");
                    HeaderCell(table.Cell(), "C/D");
                    HeaderCell(table.Cell(), $"Amount ({statement.BalanceSummary.Currency})");
                    HeaderCell(table.Cell(), $"Balance ({statement.BalanceSummary.Currency})");
                    HeaderCell(table.Cell(), "Status");

                    if (statement.Transactions.Count == 0)
                    {
                        table.Cell().ColumnSpan(6).Padding(12)
                            .Text("No transactions in the selected period.")
                            .AlignCenter().FontSize(9).Italic().FontColor(Colors.Grey.Medium);
                    }
                    else
                    {
                        var rowEven = false;
                        foreach (var txn in statement.Transactions)
                        {
                            var bg = rowEven ? Colors.Grey.Lighten5 : Colors.White;
                            rowEven = !rowEven;
                            var isCredit = txn.CreditDebitIndicator == "CREDIT";
                            var amtColor = isCredit ? Colors.Green.Darken2 : Colors.Red.Darken2;
                            var description = string.IsNullOrEmpty(txn.RemittanceInformation)
                                ? txn.TransactionType
                                : txn.RemittanceInformation;
                            var refLine = txn.Reference ?? txn.TransactionId;

                            table.Cell().Background(bg).BorderBottom(0.2f).BorderColor(Colors.Grey.Lighten2)
                                .Padding(3).Text(txn.BookingDate.ToString("dd/MM/yy", CultureInfo.InvariantCulture))
                                .FontSize(7.5f);

                            table.Cell().Background(bg).BorderBottom(0.2f).BorderColor(Colors.Grey.Lighten2)
                                .Padding(3).Column(c2 =>
                                {
                                    c2.Item().Text(description).FontSize(7.5f);
                                    c2.Item().Text(refLine).FontSize(6.5f).FontColor(Colors.Grey.Medium);
                                });

                            table.Cell().Background(bg).BorderBottom(0.2f).BorderColor(Colors.Grey.Lighten2)
                                .Padding(3).Text(isCredit ? "CR" : "DR")
                                .FontSize(7.5f).Bold().FontColor(amtColor).AlignCenter();

                            table.Cell().Background(bg).BorderBottom(0.2f).BorderColor(Colors.Grey.Lighten2)
                                .Padding(3).Text(Math.Abs(txn.Amount).ToString("N2", CultureInfo.InvariantCulture))
                                .FontSize(7.5f).FontColor(amtColor).AlignRight();

                            table.Cell().Background(bg).BorderBottom(0.2f).BorderColor(Colors.Grey.Lighten2)
                                .Padding(3).Text(txn.RunningBalance.ToString("N2", CultureInfo.InvariantCulture))
                                .FontSize(7.5f).AlignRight();

                            table.Cell().Background(bg).BorderBottom(0.2f).BorderColor(Colors.Grey.Lighten2)
                                .Padding(3).Text(txn.Status).FontSize(6.5f).AlignCenter();
                        }
                    }
                });
            });
        }

        // ── Page 3 content ────────────────────────────────────────────────────

        private static void AddAuthenticationContent(PageDescriptor page, ComprehensiveBankStatement statement)
        {
            page.Content().PaddingVertical(8).Column(col =>
            {
                col.Item().PaddingBottom(10)
                    .Text("AUTHENTICATION & COMPLIANCE CERTIFICATION")
                    .FontSize(13).Bold().AlignCenter().FontColor(Colors.Blue.Darken2);

                // LICK Authentication
                if (statement.LickAuthentication.Enabled)
                {
                    col.Item().PaddingTop(8).PaddingBottom(4)
                        .Text($"LICK AUTHENTICATION — {statement.LickAuthentication.TotalVariantsAuthenticated} VARIANTS AUTHENTICATED")
                        .FontSize(10).Bold().FontColor(Colors.Blue.Darken2);
                    col.Item().LineHorizontal(0.5f).LineColor(Colors.Blue.Lighten2);

                    col.Item().PaddingTop(4).Table(table =>
                    {
                        table.ColumnsDefinition(c =>
                        {
                            c.RelativeColumn(3);
                            c.ConstantColumn(30);
                            c.RelativeColumn(5);
                            c.ConstantColumn(45);
                        });

                        void HeaderCell(ITableCellContainer cell, string text) =>
                            cell.Background(Colors.Blue.Darken2).Padding(3)
                                .Text(text).Bold().FontSize(7).FontColor(Colors.White);

                        HeaderCell(table.Cell(), "Variant");
                        HeaderCell(table.Cell(), "Level");
                        HeaderCell(table.Cell(), "Signature");
                        HeaderCell(table.Cell(), "Status");

                        foreach (var v in statement.LickAuthentication.Variants)
                        {
                            table.Cell().BorderBottom(0.2f).BorderColor(Colors.Grey.Lighten2).Padding(2)
                                .Text(v.VariantName).FontSize(7);
                            table.Cell().BorderBottom(0.2f).BorderColor(Colors.Grey.Lighten2).Padding(2)
                                .Text(v.Level.ToString()).FontSize(7).AlignCenter();
                            table.Cell().BorderBottom(0.2f).BorderColor(Colors.Grey.Lighten2).Padding(2)
                                .Text(Truncate(v.Signature, 40)).FontSize(6).FontColor(Colors.Grey.Darken1);
                            table.Cell().BorderBottom(0.2f).BorderColor(Colors.Grey.Lighten2).Padding(2)
                                .Text("✅ VALID").FontSize(7).FontColor(Colors.Green.Darken1).AlignCenter();
                        }
                    });
                }

                // UV Authentication
                if (statement.UvAuthentication.Enabled)
                {
                    col.Item().PaddingTop(10).PaddingBottom(4)
                        .Text($"UV AUTHENTICATION — {statement.UvAuthentication.TotalVariantsAuthenticated} VARIANTS | Scope: {statement.UvAuthentication.Scope}")
                        .FontSize(10).Bold().FontColor(Colors.Blue.Darken2);
                    col.Item().LineHorizontal(0.5f).LineColor(Colors.Blue.Lighten2);

                    col.Item().PaddingTop(4).Row(row =>
                    {
                        foreach (var v in statement.UvAuthentication.Variants)
                        {
                            row.RelativeItem().Border(0.5f).BorderColor(Colors.Blue.Lighten2)
                                .Background(Colors.Blue.Lighten5).Padding(4).Column(c2 =>
                                {
                                    c2.Item().Text(v.VariantName).FontSize(7.5f).Bold().FontColor(Colors.Blue.Darken2);
                                    c2.Item().Text($"Level: {v.Level}").FontSize(6.5f);
                                    c2.Item().Text($"Scope: {v.Scope}").FontSize(6.5f);
                                    c2.Item().Text("✅ VALID").FontSize(6.5f).FontColor(Colors.Green.Darken1);
                                });
                        }
                    });
                }

                // OmniVision
                if (statement.OmniVision.Enabled)
                {
                    col.Item().PaddingTop(10).PaddingBottom(4)
                        .Text($"OMNI-VISION — Scope: {statement.OmniVision.Scope} | Level: {statement.OmniVision.Level}")
                        .FontSize(10).Bold().FontColor(Colors.Blue.Darken2);
                    col.Item().LineHorizontal(0.5f).LineColor(Colors.Blue.Lighten2);

                    col.Item().PaddingTop(4).Row(row =>
                    {
                        foreach (var v in statement.OmniVision.Variants)
                        {
                            row.RelativeItem().Border(0.5f).BorderColor(Colors.Purple.Lighten2)
                                .Background(Colors.Purple.Lighten5).Padding(4).Column(c2 =>
                                {
                                    c2.Item().Text(v.Name).FontSize(7.5f).Bold().FontColor(Colors.Purple.Darken2);
                                    c2.Item().Text($"Scope: {v.Scope}").FontSize(6.5f);
                                    c2.Item().Text("✅ ACTIVE").FontSize(6.5f).FontColor(Colors.Green.Darken1);
                                });
                        }
                    });
                }

                // Quantum Handshake
                if (statement.QuantumHandshake.Enabled)
                {
                    col.Item().PaddingTop(10).PaddingBottom(4)
                        .Text("QUANTUM HANDSHAKE")
                        .FontSize(10).Bold().FontColor(Colors.Blue.Darken2);
                    col.Item().LineHorizontal(0.5f).LineColor(Colors.Blue.Lighten2);

                    col.Item().PaddingTop(4)
                        .Border(0.5f).BorderColor(Colors.Blue.Lighten2)
                        .Background(Colors.Blue.Lighten5).Padding(6)
                        .Column(qCol =>
                        {
                            qCol.Item().Row(r =>
                            {
                                r.RelativeItem().Column(left =>
                                {
                                    left.Item().Text($"Handshake ID: {statement.QuantumHandshake.HandshakeId}").FontSize(7.5f).Bold();
                                    left.Item().Text($"Algorithm: {statement.QuantumHandshake.Algorithm}").FontSize(7.5f);
                                    left.Item().Text($"Key Strength: {statement.QuantumHandshake.KeyStrength}-bit").FontSize(7.5f);
                                });
                                r.RelativeItem().Column(right =>
                                {
                                    right.Item().Text($"Status: {statement.QuantumHandshake.Status}").FontSize(7.5f).Bold().FontColor(Colors.Green.Darken1);
                                    right.Item().Text($"Valid Until: {statement.QuantumHandshake.ValidUntil:dd MMM yyyy HH:mm UTC}").FontSize(7.5f);
                                    right.Item().Text($"Sessions: {statement.QuantumHandshake.Sessions.Count}").FontSize(7.5f);
                                });
                            });

                            qCol.Item().PaddingTop(4).Text("Shared Secret Hash:").FontSize(7).Bold();
                            qCol.Item().Text(statement.QuantumHandshake.SharedSecretHash).FontSize(6.5f).FontColor(Colors.Grey.Darken1);

                            foreach (var session in statement.QuantumHandshake.Sessions)
                            {
                                qCol.Item().PaddingTop(4)
                                    .Border(0.3f).BorderColor(Colors.Grey.Lighten2).Padding(4)
                                    .Column(sCol =>
                                    {
                                        sCol.Item().Text($"Session: {session.SessionId}").FontSize(7).Bold();
                                        sCol.Item().Text($"{session.SourceNode} → {session.TargetNode}").FontSize(7);
                                        sCol.Item().Text($"Protocol: {session.Protocol} | Status: {session.Status}").FontSize(7).FontColor(Colors.Green.Darken1);
                                    });
                            }
                        });
                }

                // Compliance
                col.Item().PaddingTop(10).PaddingBottom(4)
                    .Text("REGULATORY COMPLIANCE").FontSize(10).Bold().FontColor(Colors.Blue.Darken2);
                col.Item().LineHorizontal(0.5f).LineColor(Colors.Blue.Lighten2);

                col.Item().PaddingTop(4).Table(table =>
                {
                    table.ColumnsDefinition(c =>
                    {
                        c.RelativeColumn(2);
                        c.RelativeColumn(3);
                        c.RelativeColumn(2);
                        c.RelativeColumn(3);
                    });

                    void LabelCell(ITableCellContainer cell, string text) =>
                        cell.Background(Colors.Grey.Lighten4).Padding(4)
                            .Text(text).Bold().FontSize(8);

                    void ValueCell(ITableCellContainer cell, string text, bool ok = true) =>
                        cell.Padding(4).Text(text).FontSize(8)
                            .FontColor(ok ? Colors.Green.Darken1 : Colors.Red.Darken1);

                    LabelCell(table.Cell(), "KYC Status");
                    ValueCell(table.Cell(), statement.Compliance.KycStatus);
                    LabelCell(table.Cell(), "AML Status");
                    ValueCell(table.Cell(), statement.Compliance.AmlStatus);

                    LabelCell(table.Cell(), "FATF");
                    ValueCell(table.Cell(), statement.Compliance.FatfCompliance);
                    LabelCell(table.Cell(), "SARB");
                    ValueCell(table.Cell(), statement.Compliance.SarbCompliance);

                    LabelCell(table.Cell(), "Basel III");
                    ValueCell(table.Cell(), statement.Compliance.BaselIiiCompliance);
                    LabelCell(table.Cell(), "Data Protection");
                    ValueCell(table.Cell(), statement.Compliance.DataProtection);

                    LabelCell(table.Cell(), "Certified By");
                    ValueCell(table.Cell(), statement.Compliance.CertifiedBy, ok: false);
                    LabelCell(table.Cell(), "Certificate No.");
                    ValueCell(table.Cell(), statement.Compliance.ComplianceCertificateNumber, ok: false);
                });

                // Digital Signature / Blockchain Anchor
                col.Item().PaddingTop(10).PaddingBottom(4)
                    .Text("DIGITAL SIGNATURE & BLOCKCHAIN ANCHOR").FontSize(10).Bold().FontColor(Colors.Blue.Darken2);
                col.Item().LineHorizontal(0.5f).LineColor(Colors.Blue.Lighten2);

                col.Item().PaddingTop(4)
                    .Border(0.5f).BorderColor(Colors.Green.Lighten2)
                    .Background(Colors.Green.Lighten5).Padding(6)
                    .Column(sigCol =>
                    {
                        sigCol.Item().Text("Digital Signature (SHA-256):").FontSize(7.5f).Bold();
                        sigCol.Item().Text(statement.Branding.DigitalSignature).FontSize(7).FontColor(Colors.Grey.Darken2);
                        sigCol.Item().PaddingTop(4).Text("Blockchain Anchor Hash (SHA-256):").FontSize(7.5f).Bold();
                        sigCol.Item().Text(statement.Branding.BlockchainAnchor).FontSize(7).FontColor(Colors.Grey.Darken2);
                        sigCol.Item().PaddingTop(4).Text($"Audit ID: {statement.AuditTrail.AuditId}").FontSize(7.5f);
                        sigCol.Item().Text($"Retention: {statement.AuditTrail.RetentionDays} days | Idempotency Key: {statement.AuditTrail.IdempotencyKey}").FontSize(7);
                    });
            });
        }

        // ── Helpers ────────────────────────────────────────────────────────────

        private static string MaskAccount(string? accountNumber)
        {
            if (string.IsNullOrEmpty(accountNumber) || accountNumber.Length <= 4)
                return accountNumber ?? string.Empty;
            return accountNumber[..4] + new string('*', accountNumber.Length - 4);
        }

        private static string Truncate(string value, int maxLength) =>
            value.Length <= maxLength ? value : value[..maxLength] + "…";
    }
}
