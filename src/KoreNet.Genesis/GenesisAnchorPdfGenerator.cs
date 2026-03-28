using KoreNet.Genesis.Models;
using QuestPDF.Fluent;
using QuestPDF.Helpers;
using QuestPDF.Infrastructure;

namespace KoreNet.Genesis;

/// <summary>
/// PDF Generator for Genesis Anchor Certificates.
/// Generates formal verification documents with plain English verification steps.
/// Version: 7777.7.7 - Phase 1 Genesis Anchoring
/// </summary>
public static class GenesisAnchorPdfGenerator
{
    static GenesisAnchorPdfGenerator()
    {
        QuestPDF.Settings.License = LicenseType.Community;
    }

    /// <summary>
    /// Generates a PDF certificate for a genesis anchor.
    /// </summary>
    public static byte[] GenerateCertificate(GenesisAnchorJson anchor)
    {
        var document = Document.Create(container =>
        {
            container.Page(page =>
            {
                page.Size(PageSizes.A4);
                page.Margin(40);
                page.DefaultTextStyle(x => x.FontSize(10).FontFamily("Helvetica"));

                page.Header().Element(c => ComposeHeader(c, anchor));
                page.Content().Element(c => ComposeContent(c, anchor));
                page.Footer().Element(ComposeFooter);
            });
        });

        return document.GeneratePdf();
    }

    /// <summary>
    /// Generates a verification instructions PDF.
    /// </summary>
    public static byte[] GenerateVerificationInstructions(GenesisAnchorJson anchor)
    {
        var document = Document.Create(container =>
        {
            container.Page(page =>
            {
                page.Size(PageSizes.A4);
                page.Margin(40);
                page.DefaultTextStyle(x => x.FontSize(10).FontFamily("Helvetica"));

                page.Header().Element(c => ComposeVerificationHeader(c, anchor));
                page.Content().Element(c => ComposeVerificationContent(c, anchor));
                page.Footer().Element(ComposeFooter);
            });
        });

        return document.GeneratePdf();
    }

    private static void ComposeHeader(IContainer container, GenesisAnchorJson anchor)
    {
        container.Column(column =>
        {
            column.Item().BorderBottom(2).BorderColor(Colors.Blue.Darken3).PaddingBottom(10).Row(row =>
            {
                row.RelativeItem().Column(col =>
                {
                    col.Item().Text("KORENET GENESIS ANCHOR CERTIFICATE")
                        .FontSize(18).Bold().FontColor(Colors.Blue.Darken3);
                    col.Item().Text("Immutable Financial Genesis System")
                        .FontSize(12).FontColor(Colors.Grey.Darken1);
                });

                row.ConstantItem(120).AlignRight().Column(col =>
                {
                    col.Item().Text("Version 7777.7.7").FontSize(9).FontColor(Colors.Grey.Darken1);
                    col.Item().Text($"Epoch: {anchor.EpochId}").FontSize(8).FontColor(Colors.Grey.Medium);
                });
            });

            column.Item().PaddingTop(5).Text($"Generated: {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss} UTC")
                .FontSize(8).FontColor(Colors.Grey.Medium);
        });
    }

    private static void ComposeContent(IContainer container, GenesisAnchorJson anchor)
    {
        container.PaddingVertical(15).Column(column =>
        {
            column.Spacing(15);

            column.Item().Element(c => ComposeEpochSection(c, anchor));
            column.Item().Element(c => ComposeCryptographicSection(c, anchor));
            column.Item().Element(c => ComposeRegistrySection(c, anchor));
            column.Item().Element(c => ComposeChainSection(c, anchor));
            column.Item().Element(c => ComposeAuthenticationSection(c, anchor));
            column.Item().Element(c => ComposeVerificationSection(c, anchor));
        });
    }

    private static void ComposeEpochSection(IContainer container, GenesisAnchorJson anchor)
    {
        container.Border(1).BorderColor(Colors.Grey.Lighten1).Padding(10).Column(column =>
        {
            column.Item().Text("EPOCH INFORMATION").FontSize(12).Bold().FontColor(Colors.Blue.Darken2);
            column.Item().PaddingTop(8).Table(table =>
            {
                table.ColumnsDefinition(columns =>
                {
                    columns.ConstantColumn(150);
                    columns.RelativeColumn();
                });

                table.Cell().Text("Epoch ID:").Bold();
                table.Cell().Text(anchor.EpochId).FontFamily("Courier");

                table.Cell().Text("Anchored At (UTC):").Bold();
                table.Cell().Text(anchor.AnchoredAtUtc.ToString("O"));

                table.Cell().Text("Total Opening Balance:").Bold();
                table.Cell().Text($"{anchor.TotalOpeningBalance:N2} {anchor.OpeningBalanceCurrency}");
            });
        });
    }

    private static void ComposeCryptographicSection(IContainer container, GenesisAnchorJson anchor)
    {
        container.Border(1).BorderColor(Colors.Grey.Lighten1).Padding(10).Column(column =>
        {
            column.Item().Text("CRYPTOGRAPHIC HASHES").FontSize(12).Bold().FontColor(Colors.Blue.Darken2);
            column.Item().PaddingTop(8).Table(table =>
            {
                table.ColumnsDefinition(columns =>
                {
                    columns.ConstantColumn(150);
                    columns.RelativeColumn();
                });

                table.Cell().Text("Genesis Hash:").Bold();
                table.Cell().Text(anchor.GenesisHash).FontFamily("Courier").FontSize(8);

                table.Cell().Text("Merkle Root:").Bold();
                table.Cell().Text(anchor.MerkleRoot).FontFamily("Courier").FontSize(8);

                table.Cell().Text("Ruleset Checksum:").Bold();
                table.Cell().Text(anchor.RulesetChecksum).FontFamily("Courier").FontSize(8);
            });
        });
    }

    private static void ComposeRegistrySection(IContainer container, GenesisAnchorJson anchor)
    {
        container.Border(1).BorderColor(Colors.Grey.Lighten1).Padding(10).Column(column =>
        {
            column.Item().Text("REGISTRY SUMMARY").FontSize(12).Bold().FontColor(Colors.Blue.Darken2);
            column.Item().PaddingTop(8).Table(table =>
            {
                table.ColumnsDefinition(columns =>
                {
                    columns.ConstantColumn(150);
                    columns.RelativeColumn();
                });

                table.Cell().Text("KoreID Count:").Bold();
                table.Cell().Text(anchor.KoreIdCount.ToString());

                table.Cell().Text("Vault Count:").Bold();
                table.Cell().Text(anchor.VaultCount.ToString());

                table.Cell().Text("Merkle Tree Depth:").Bold();
                table.Cell().Text(anchor.MerkleTree.Depth.ToString());

                table.Cell().Text("Merkle Leaf Count:").Bold();
                table.Cell().Text(anchor.MerkleTree.LeafCount.ToString());
            });
        });
    }

    private static void ComposeChainSection(IContainer container, GenesisAnchorJson anchor)
    {
        container.Border(1).BorderColor(Colors.Grey.Lighten1).Padding(10).Column(column =>
        {
            column.Item().Text("CHAIN LINK").FontSize(12).Bold().FontColor(Colors.Blue.Darken2);
            column.Item().PaddingTop(8).Table(table =>
            {
                table.ColumnsDefinition(columns =>
                {
                    columns.ConstantColumn(150);
                    columns.RelativeColumn();
                });

                table.Cell().Text("Previous Epoch:").Bold();
                table.Cell().Text(anchor.PreviousEpochId ?? "GENESIS (First Epoch)");

                table.Cell().Text("Previous Hash:").Bold();
                table.Cell().Text(anchor.PreviousGenesisHash ?? "N/A").FontFamily("Courier").FontSize(8);
            });
        });
    }

    private static void ComposeAuthenticationSection(IContainer container, GenesisAnchorJson anchor)
    {
        container.Border(1).BorderColor(Colors.Grey.Lighten1).Padding(10).Column(column =>
        {
            column.Item().Text("LICK AUTHENTICATION").FontSize(12).Bold().FontColor(Colors.Blue.Darken2);
            column.Item().PaddingTop(8).Table(table =>
            {
                table.ColumnsDefinition(columns =>
                {
                    columns.ConstantColumn(150);
                    columns.RelativeColumn();
                });

                table.Cell().Text("Signature:").Bold();
                var sigDisplay = anchor.LickSignature.Length > 64 
                    ? anchor.LickSignature[..64] + "..." 
                    : anchor.LickSignature;
                table.Cell().Text(sigDisplay).FontFamily("Courier").FontSize(8);

                table.Cell().Text("Timestamp:").Bold();
                table.Cell().Text(anchor.LickTimestamp);
            });
        });
    }

    private static void ComposeVerificationSection(IContainer container, GenesisAnchorJson anchor)
    {
        container.Border(1).BorderColor(Colors.Green.Darken1).Background(Colors.Green.Lighten5).Padding(10).Column(column =>
        {
            column.Item().Text("OFFLINE VERIFICATION").FontSize(12).Bold().FontColor(Colors.Green.Darken3);
            column.Item().PaddingTop(8).Text("This certificate is cryptographically verifiable offline using the KoreNet CLI tool:")
                .FontSize(9);
            column.Item().PaddingTop(5).Background(Colors.Grey.Lighten4).Padding(8)
                .Text($"korenet-verify genesis.anchor.json").FontFamily("Courier").FontSize(10);
            column.Item().PaddingTop(5).Text("Expected Result: MATCH or MISMATCH with detailed discrepancy report")
                .FontSize(9).Italic();
        });
    }

    private static void ComposeVerificationHeader(IContainer container, GenesisAnchorJson anchor)
    {
        container.Column(column =>
        {
            column.Item().BorderBottom(2).BorderColor(Colors.Green.Darken3).PaddingBottom(10).Row(row =>
            {
                row.RelativeItem().Column(col =>
                {
                    col.Item().Text("GENESIS ANCHOR VERIFICATION GUIDE")
                        .FontSize(18).Bold().FontColor(Colors.Green.Darken3);
                    col.Item().Text("Plain English Verification Steps")
                        .FontSize(12).FontColor(Colors.Grey.Darken1);
                });

                row.ConstantItem(120).AlignRight().Column(col =>
                {
                    col.Item().Text($"Epoch: {anchor.EpochId}").FontSize(9).FontColor(Colors.Grey.Darken1);
                });
            });
        });
    }

    private static void ComposeVerificationContent(IContainer container, GenesisAnchorJson anchor)
    {
        container.PaddingVertical(15).Column(column =>
        {
            column.Spacing(15);

            column.Item().Text("VERIFICATION STEPS").FontSize(14).Bold().FontColor(Colors.Green.Darken2);

            column.Item().Element(c => ComposeStep1(c, anchor));
            column.Item().Element(c => ComposeStep2(c, anchor));
            column.Item().Element(c => ComposeStep3(c, anchor));
            column.Item().Element(c => ComposeStep4(c, anchor));
            column.Item().Element(c => ComposeCLISection(c, anchor));
        });
    }

    private static void ComposeStep1(IContainer container, GenesisAnchorJson anchor)
    {
        container.Border(1).BorderColor(Colors.Grey.Lighten1).Padding(10).Column(column =>
        {
            column.Item().Text("STEP 1: HASH VERIFICATION").FontSize(11).Bold().FontColor(Colors.Blue.Darken2);
            column.Item().PaddingTop(8).Text(
                "To verify the Genesis Hash, follow these steps:").FontSize(10);
            
            column.Item().PaddingTop(5).PaddingLeft(15).Column(steps =>
            {
                steps.Item().Text("1. Parse the genesis.anchor.json file").FontSize(9);
                steps.Item().Text("2. Extract all fields EXCEPT 'genesis_hash'").FontSize(9);
                steps.Item().Text("3. Serialize to canonical JSON (no whitespace, keys sorted alphabetically)").FontSize(9);
                steps.Item().Text("4. Compute SHA-256 hash of the canonical JSON").FontSize(9);
                steps.Item().Text("5. Compare with the stored genesis_hash value").FontSize(9);
            });

            column.Item().PaddingTop(8).Text($"Expected Genesis Hash:").Bold().FontSize(9);
            column.Item().Background(Colors.Grey.Lighten4).Padding(5)
                .Text(anchor.GenesisHash).FontFamily("Courier").FontSize(8);
        });
    }

    private static void ComposeStep2(IContainer container, GenesisAnchorJson anchor)
    {
        container.Border(1).BorderColor(Colors.Grey.Lighten1).Padding(10).Column(column =>
        {
            column.Item().Text("STEP 2: MERKLE ROOT VERIFICATION").FontSize(11).Bold().FontColor(Colors.Blue.Darken2);
            column.Item().PaddingTop(8).Text(
                "To verify the Merkle Root, follow these steps:").FontSize(10);
            
            column.Item().PaddingTop(5).PaddingLeft(15).Column(steps =>
            {
                steps.Item().Text("1. Extract kore_id_registry, vault_registry, opening_balances, and ruleset").FontSize(9);
                steps.Item().Text("2. Sort each collection by its primary key (kore_id, vault_id, etc.)").FontSize(9);
                steps.Item().Text("3. Compute SHA-256 hash of each entry's canonical JSON").FontSize(9);
                steps.Item().Text("4. Build Merkle tree from leaf hashes (pair and hash until single root)").FontSize(9);
                steps.Item().Text("5. Compare computed root with stored merkle_root").FontSize(9);
            });

            column.Item().PaddingTop(8).Text($"Expected Merkle Root:").Bold().FontSize(9);
            column.Item().Background(Colors.Grey.Lighten4).Padding(5)
                .Text(anchor.MerkleRoot).FontFamily("Courier").FontSize(8);
        });
    }

    private static void ComposeStep3(IContainer container, GenesisAnchorJson anchor)
    {
        container.Border(1).BorderColor(Colors.Grey.Lighten1).Padding(10).Column(column =>
        {
            column.Item().Text("STEP 3: CHAIN VERIFICATION").FontSize(11).Bold().FontColor(Colors.Blue.Darken2);
            column.Item().PaddingTop(8).Text(
                "To verify the epoch chain integrity:").FontSize(10);
            
            column.Item().PaddingTop(5).PaddingLeft(15).Column(steps =>
            {
                steps.Item().Text("1. If previous_epoch_id exists, locate that epoch's anchor file").FontSize(9);
                steps.Item().Text("2. Verify previous_genesis_hash matches the previous epoch's genesis_hash").FontSize(9);
                steps.Item().Text("3. Repeat for all epochs back to the genesis (first) epoch").FontSize(9);
            });

            var previousEpochDisplay = anchor.PreviousEpochId ?? "GENESIS (First Epoch)";
            column.Item().PaddingTop(8).Text($"Previous Epoch ID: {previousEpochDisplay}")
                .FontSize(9);
        });
    }

    private static void ComposeStep4(IContainer container, GenesisAnchorJson anchor)
    {
        container.Border(1).BorderColor(Colors.Grey.Lighten1).Padding(10).Column(column =>
        {
            column.Item().Text("STEP 4: LICK SIGNATURE VERIFICATION").FontSize(11).Bold().FontColor(Colors.Blue.Darken2);
            column.Item().PaddingTop(8).Text(
                "To verify the LICK authentication signature:").FontSize(10);
            
            column.Item().PaddingTop(5).PaddingLeft(15).Column(steps =>
            {
                steps.Item().Text("1. Reconstruct the signing payload:").FontSize(9);
                steps.Item().PaddingLeft(10).Text($"   {{epoch_id}}:{{merkle_root}}:{{ruleset_checksum}}:{{lick_timestamp}}")
                    .FontFamily("Courier").FontSize(8);
                steps.Item().Text("2. Verify HMAC-SHA256 signature using KoreNet public key").FontSize(9);
                steps.Item().Text("3. Confirm timestamp is within acceptable range").FontSize(9);
            });

            column.Item().PaddingTop(8).Text($"LICK Timestamp: {anchor.LickTimestamp}").FontSize(9);
        });
    }

    private static void ComposeCLISection(IContainer container, GenesisAnchorJson anchor)
    {
        container.Border(2).BorderColor(Colors.Green.Darken2).Background(Colors.Green.Lighten5).Padding(15).Column(column =>
        {
            column.Item().Text("AUTOMATED VERIFICATION").FontSize(12).Bold().FontColor(Colors.Green.Darken3);
            column.Item().PaddingTop(10).Text(
                "For automated offline verification, use the KoreNet CLI tool:").FontSize(10);
            
            column.Item().PaddingTop(10).Background(Colors.Grey.Darken4).Padding(10).Column(cli =>
            {
                cli.Item().Text("# Verify a genesis anchor file").FontColor(Colors.Grey.Lighten2).FontSize(9);
                cli.Item().Text($"korenet-verify genesis.anchor.json").FontColor(Colors.Green.Lighten1).FontFamily("Courier").FontSize(10);
                cli.Item().PaddingTop(5).Text("# Or specify the epoch ID").FontColor(Colors.Grey.Lighten2).FontSize(9);
                cli.Item().Text($"korenet-verify --epoch={anchor.EpochId} genesis.anchor.json")
                    .FontColor(Colors.Green.Lighten1).FontFamily("Courier").FontSize(10);
            });

            column.Item().PaddingTop(10).Text("Expected Output:").Bold().FontSize(10);
            column.Item().PaddingTop(5).Background(Colors.White).Border(1).BorderColor(Colors.Grey.Lighten1).Padding(8).Column(output =>
            {
                output.Item().Text("GENESIS ANCHOR VERIFICATION").FontFamily("Courier").FontSize(9).Bold();
                output.Item().Text($"Epoch ID: {anchor.EpochId}").FontFamily("Courier").FontSize(9);
                output.Item().Text("Status: MATCH").FontFamily("Courier").FontSize(9).FontColor(Colors.Green.Darken2);
                output.Item().Text("All cryptographic hashes verified successfully.").FontFamily("Courier").FontSize(9);
            });
        });
    }

    private static void ComposeFooter(IContainer container)
    {
        container.BorderTop(1).BorderColor(Colors.Grey.Lighten1).PaddingTop(10).Row(row =>
        {
            row.RelativeItem().Text(text =>
            {
                text.Span("KoreNet Genesis Anchoring System").FontSize(8).FontColor(Colors.Grey.Medium);
                text.Span(" | ").FontSize(8).FontColor(Colors.Grey.Lighten1);
                text.Span("Version 7777.7.7").FontSize(8).FontColor(Colors.Grey.Medium);
                text.Span(" | ").FontSize(8).FontColor(Colors.Grey.Lighten1);
                text.Span("Kore Collective Pty Ltd").FontSize(8).FontColor(Colors.Grey.Medium);
            });

            row.ConstantItem(100).AlignRight().Text(text =>
            {
                text.Span("Page ").FontSize(8).FontColor(Colors.Grey.Medium);
                text.CurrentPageNumber().FontSize(8).FontColor(Colors.Grey.Medium);
                text.Span(" of ").FontSize(8).FontColor(Colors.Grey.Medium);
                text.TotalPages().FontSize(8).FontColor(Colors.Grey.Medium);
            });
        });
    }
}
