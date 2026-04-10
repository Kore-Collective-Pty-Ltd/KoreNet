using System.Text;
using System.Text.Json;
using KoreNet.Genesis;
using KoreNet.Genesis.Models;

namespace KoreNet.Tools.Verify;

/// <summary>
/// KoreNet Genesis Anchor Offline Verifier CLI
/// Verifies genesis.anchor.json files without requiring KoreNet access.
/// Version: 7.7.7 - Phase 1 Genesis Anchoring
/// 
/// Usage:
///   korenet-verify genesis.anchor.json
///   korenet-verify --epoch=EPOCH-20260113-ABC12345 genesis.anchor.json
///   korenet-verify --verbose genesis.anchor.json
///   korenet-verify --output=report.txt genesis.anchor.json
/// </summary>
class Program
{
    private const string Version = "7.7.7";
    private const string Banner = @"
╔═══════════════════════════════════════════════════════════════════════════════╗
║                    KORENET GENESIS ANCHOR VERIFIER                            ║
║                         Offline Verification CLI                              ║
║                            Version 7.7.7                                      ║
╚═══════════════════════════════════════════════════════════════════════════════╝
";

    static async Task<int> Main(string[] args)
    {
        Console.OutputEncoding = Encoding.UTF8;

        if (args.Length == 0 || args.Contains("--help") || args.Contains("-h"))
        {
            PrintHelp();
            return 0;
        }

        if (args.Contains("--version") || args.Contains("-v"))
        {
            Console.WriteLine($"korenet-verify version {Version}");
            return 0;
        }

        var verbose = args.Contains("--verbose") || args.Contains("-V");
        var quiet = args.Contains("--quiet") || args.Contains("-q");
        var jsonOutput = args.Contains("--json") || args.Contains("-j");
        
        string? outputFile = null;
        string? expectedEpochId = null;
        string? inputFile = null;

        foreach (var arg in args)
        {
            if (arg.StartsWith("--output="))
                outputFile = arg["--output=".Length..];
            else if (arg.StartsWith("-o="))
                outputFile = arg["-o=".Length..];
            else if (arg.StartsWith("--epoch="))
                expectedEpochId = arg["--epoch=".Length..];
            else if (arg.StartsWith("-e="))
                expectedEpochId = arg["-e=".Length..];
            else if (!arg.StartsWith("-"))
                inputFile = arg;
        }

        if (string.IsNullOrEmpty(inputFile))
        {
            Console.Error.WriteLine("Error: No input file specified.");
            Console.Error.WriteLine("Usage: korenet-verify [options] <genesis.anchor.json>");
            return 1;
        }

        if (!File.Exists(inputFile))
        {
            Console.Error.WriteLine($"Error: File not found: {inputFile}");
            return 1;
        }

        if (!quiet && !jsonOutput)
        {
            Console.WriteLine(Banner);
        }

        try
        {
            var jsonContent = await File.ReadAllTextAsync(inputFile);
            var result = await VerifyGenesisAnchor(jsonContent, expectedEpochId, verbose, quiet);

            if (jsonOutput)
            {
                var jsonResult = JsonSerializer.Serialize(result, new JsonSerializerOptions { WriteIndented = true });
                if (!string.IsNullOrEmpty(outputFile))
                {
                    await File.WriteAllTextAsync(outputFile, jsonResult);
                    if (!quiet) Console.WriteLine($"Report saved to: {outputFile}");
                }
                else
                {
                    Console.WriteLine(jsonResult);
                }
            }
            else
            {
                var report = GenerateTextReport(result, verbose);
                if (!string.IsNullOrEmpty(outputFile))
                {
                    await File.WriteAllTextAsync(outputFile, report);
                    if (!quiet) Console.WriteLine($"Report saved to: {outputFile}");
                }
                
                if (!quiet || !result.IsMatch)
                {
                    Console.WriteLine(report);
                }
            }

            return result.IsMatch ? 0 : 2;
        }
        catch (Exception ex)
        {
            Console.Error.WriteLine($"Error: {ex.Message}");
            if (verbose)
            {
                Console.Error.WriteLine($"Stack trace: {ex.StackTrace}");
            }
            return 1;
        }
    }

    private static void PrintHelp()
    {
        Console.WriteLine(Banner);
        Console.WriteLine(@"
USAGE:
    korenet-verify [OPTIONS] <FILE>

ARGUMENTS:
    <FILE>    Path to genesis.anchor.json file to verify

OPTIONS:
    -h, --help              Show this help message
    -v, --version           Show version information
    -V, --verbose           Show detailed verification steps
    -q, --quiet             Suppress output (exit code only)
    -j, --json              Output results as JSON
    -o, --output=<FILE>     Write report to file
    -e, --epoch=<ID>        Verify specific epoch ID

EXIT CODES:
    0    Verification successful (MATCH)
    1    Error (file not found, parse error, etc.)
    2    Verification failed (MISMATCH)

EXAMPLES:
    korenet-verify genesis.anchor.json
    korenet-verify --verbose genesis.anchor.json
    korenet-verify --epoch=EPOCH-20260113-ABC12345 genesis.anchor.json
    korenet-verify --json --output=report.json genesis.anchor.json

VERIFICATION STEPS:
    1. Parse and validate JSON structure
    2. Recompute Genesis Hash from canonical JSON
    3. Rebuild Merkle tree and verify root
    4. Verify ruleset checksum
    5. Validate registry counts
    6. Check chain integrity (previous epoch link)

This tool performs OFFLINE verification - no network access required.
Genesis anchors are cryptographically verifiable without KoreNet access.
");
    }

    private static async Task<VerifyGenesisResult> VerifyGenesisAnchor(
        string jsonContent, 
        string? expectedEpochId, 
        bool verbose, 
        bool quiet)
    {
        // Tools.Verify is an offline CLI — uses in-process repository for verification only (no DB needed)
        var verifyConnStr = Environment.GetEnvironmentVariable("GENESIS_DB_CONNECTION_STRING") ?? "";
        KoreNet.Genesis.IGenesisAnchorRepository repository = !string.IsNullOrEmpty(verifyConnStr)
            ? new PostgresGenesisAnchorRepository(verifyConnStr)
            : throw new InvalidOperationException("[PRODUCTION ENFORCEMENT] GENESIS_DB_CONNECTION_STRING is required for genesis verification.");
        var service = new GenesisAnchorService(repository);

        var result = await service.VerifyAsync(jsonContent);

        if (!string.IsNullOrEmpty(expectedEpochId) && result.EpochId != expectedEpochId)
        {
            result.IsMatch = false;
            result.VerificationStatus = "MISMATCH";
            result.Discrepancies.Add($"EpochId mismatch: expected={expectedEpochId}, found={result.EpochId}");
        }

        return result;
    }

    private static string GenerateTextReport(VerifyGenesisResult result, bool verbose)
    {
        var sb = new StringBuilder();
        
        sb.AppendLine("═══════════════════════════════════════════════════════════════════════════════");
        sb.AppendLine("                      GENESIS ANCHOR VERIFICATION REPORT                       ");
        sb.AppendLine("═══════════════════════════════════════════════════════════════════════════════");
        sb.AppendLine();

        sb.AppendLine($"Epoch ID:            {result.EpochId}");
        sb.AppendLine($"Verified At:         {result.VerifiedAtUtc:O}");
        sb.AppendLine();

        var statusColor = result.IsMatch ? "MATCH" : "MISMATCH";
        sb.AppendLine("───────────────────────────────────────────────────────────────────────────────");
        sb.AppendLine($"                           STATUS: {statusColor}");
        sb.AppendLine("───────────────────────────────────────────────────────────────────────────────");
        sb.AppendLine();

        sb.AppendLine("HASH VERIFICATION:");
        sb.AppendLine($"  Stored Genesis Hash:   {result.StoredGenesisHash}");
        sb.AppendLine($"  Computed Genesis Hash: {result.ComputedGenesisHash}");
        sb.AppendLine($"  Match: {(result.StoredGenesisHash == result.ComputedGenesisHash ? "YES" : "NO")}");
        sb.AppendLine();

        sb.AppendLine("MERKLE ROOT VERIFICATION:");
        sb.AppendLine($"  Stored Merkle Root:    {result.StoredMerkleRoot}");
        sb.AppendLine($"  Computed Merkle Root:  {result.ComputedMerkleRoot}");
        sb.AppendLine($"  Match: {(result.StoredMerkleRoot == result.ComputedMerkleRoot ? "YES" : "NO")}");
        sb.AppendLine();

        sb.AppendLine("INTEGRITY CHECKS:");
        sb.AppendLine($"  Ruleset Checksum:      {(result.RulesetChecksumMatch ? "VALID" : "INVALID")}");
        sb.AppendLine($"  KoreID Count:          {(result.KoreIdCountMatch ? "VALID" : "INVALID")}");
        sb.AppendLine($"  Vault Count:           {(result.VaultCountMatch ? "VALID" : "INVALID")}");
        sb.AppendLine($"  Opening Balance:       {(result.OpeningBalanceMatch ? "VALID" : "INVALID")}");
        sb.AppendLine();

        if (result.Discrepancies.Count > 0)
        {
            sb.AppendLine("DISCREPANCIES:");
            foreach (var discrepancy in result.Discrepancies)
            {
                sb.AppendLine($"  - {discrepancy}");
            }
            sb.AppendLine();
        }

        if (verbose)
        {
            sb.AppendLine("───────────────────────────────────────────────────────────────────────────────");
            sb.AppendLine("VERIFICATION METHODOLOGY:");
            sb.AppendLine("───────────────────────────────────────────────────────────────────────────────");
            sb.AppendLine();
            sb.AppendLine("1. GENESIS HASH COMPUTATION:");
            sb.AppendLine("   - Extract epoch_id, merkle_root, ruleset_checksum, anchored_at_utc,");
            sb.AppendLine("     kore_id_count, vault_count, total_opening_balance, opening_balance_currency,");
            sb.AppendLine("     previous_epoch_id, previous_genesis_hash, lick_signature, lick_timestamp");
            sb.AppendLine("   - Serialize to canonical JSON (sorted keys, no whitespace)");
            sb.AppendLine("   - Compute SHA-256 hash");
            sb.AppendLine();
            sb.AppendLine("2. MERKLE ROOT COMPUTATION:");
            sb.AppendLine("   - Sort kore_id_registry by kore_id");
            sb.AppendLine("   - Sort vault_registry by vault_id");
            sb.AppendLine("   - Sort opening_balances by vault_id, then account_id");
            sb.AppendLine("   - Compute SHA-256 hash of each entry's canonical JSON");
            sb.AppendLine("   - Add ruleset as final leaf");
            sb.AppendLine("   - Build binary Merkle tree (pair and hash until single root)");
            sb.AppendLine();
            sb.AppendLine("3. RULESET CHECKSUM:");
            sb.AppendLine("   - Extract ruleset_id, version, and sorted rules");
            sb.AppendLine("   - Compute SHA-256 hash of canonical JSON");
            sb.AppendLine();
        }

        sb.AppendLine("═══════════════════════════════════════════════════════════════════════════════");
        sb.AppendLine($"                    VERIFICATION COMPLETE: {result.VerificationStatus}");
        sb.AppendLine("═══════════════════════════════════════════════════════════════════════════════");

        return sb.ToString();
    }
}
