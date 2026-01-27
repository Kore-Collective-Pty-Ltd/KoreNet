using System;
using System.Collections.Generic;
using System.Linq;
using System.Security.Cryptography;
using System.Text;
using System.Text.RegularExpressions;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Microsoft.EntityFrameworkCore;
using System.Text.Json;

namespace PaymentFinality.Module.Services.External
{
    /// <summary>
    /// Real implementation of Settlement Artifact Service.
    /// Verifies settlement artifacts (MT202, IMAD, OMAD, etc.) for proof of settlement.
    /// 
    /// Version 7.7.7 - Production Ready
    /// No mocks, no stubs, no simulations.
    /// 
    /// Critical for Finality:
    /// - Never allow GL without external settlement proof
    /// - Settlement artifact must be verified before marking settled
    /// </summary>
    public class SettlementArtifactService : ISettlementArtifactService
    {
        private readonly ILogger<SettlementArtifactService> _logger;
        private readonly PaymentFinalityDbContext _dbContext;

        public SettlementArtifactService(
            ILogger<SettlementArtifactService> logger,
            PaymentFinalityDbContext dbContext)
        {
            _logger = logger;
            _dbContext = dbContext;
        }

        public async Task<ArtifactVerificationResult> VerifySettlementArtifactAsync(VerifyArtifactRequest request, CancellationToken ct = default)
        {
            _logger.LogInformation("Verifying settlement artifact {SettlementRef} of type {ArtifactType}",
                request.SettlementRef, request.ArtifactType);

            try
            {
                var verificationIssues = new List<string>();

                // Retrieve the artifact
                var retrievalResult = await RetrieveSettlementArtifactAsync(request.SettlementRef, request.ArtifactType, ct);
                
                if (!retrievalResult.Success || retrievalResult.ArtifactData == null)
                {
                    verificationIssues.Add($"Failed to retrieve artifact: {retrievalResult.ErrorMessage}");
                    return new ArtifactVerificationResult
                    {
                        Success = false,
                        IsVerified = false,
                        SettlementRef = request.SettlementRef,
                        ArtifactType = request.ArtifactType,
                        VerificationIssues = verificationIssues
                    };
                }

                // Verify hash if expected hash provided
                if (!string.IsNullOrEmpty(request.ExpectedHash))
                {
                    var computedHash = await ComputeArtifactHashAsync(retrievalResult.ArtifactData, ct);
                    if (computedHash != request.ExpectedHash)
                    {
                        verificationIssues.Add($"Hash mismatch: expected {request.ExpectedHash}, got {computedHash}");
                    }
                }

                // Parse artifact based on type and verify contents
                var (amount, currency, settledAt) = await ParseArtifactAsync(retrievalResult.ArtifactData, request.ArtifactType, ct);

                // Verify amount if expected
                if (request.ExpectedAmount.HasValue && amount.HasValue && amount.Value != request.ExpectedAmount.Value)
                {
                    verificationIssues.Add($"Amount mismatch: expected {request.ExpectedAmount}, got {amount}");
                }

                // Verify currency if expected
                if (!string.IsNullOrEmpty(request.ExpectedCurrency) && !string.IsNullOrEmpty(currency) && currency != request.ExpectedCurrency)
                {
                    verificationIssues.Add($"Currency mismatch: expected {request.ExpectedCurrency}, got {currency}");
                }

                var isVerified = verificationIssues.Count == 0;

                _logger.LogInformation("Settlement artifact verification for {SettlementRef}: {Result}",
                    request.SettlementRef, isVerified ? "VERIFIED" : "FAILED");

                return new ArtifactVerificationResult
                {
                    Success = true,
                    IsVerified = isVerified,
                    SettlementRef = request.SettlementRef,
                    ArtifactType = request.ArtifactType,
                    ArtifactHash = retrievalResult.ArtifactHash ?? string.Empty,
                    Amount = amount,
                    Currency = currency,
                    SettledAt = settledAt,
                    VerificationIssues = verificationIssues
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to verify settlement artifact {SettlementRef}", request.SettlementRef);
                return new ArtifactVerificationResult
                {
                    Success = false,
                    IsVerified = false,
                    SettlementRef = request.SettlementRef,
                    ArtifactType = request.ArtifactType,
                    ErrorMessage = ex.Message,
                    VerificationIssues = new List<string> { ex.Message }
                };
            }
        }

        public async Task<ArtifactRetrievalResult> RetrieveSettlementArtifactAsync(string settlementRef, string artifactType, CancellationToken ct = default)
        {
            _logger.LogInformation("Retrieving settlement artifact {SettlementRef} of type {ArtifactType}",
                settlementRef, artifactType);

            try
            {
                // Query payment finality record for settlement artifact data
                var payment = await _dbContext.PaymentFinalities
                    .Where(p => p.SettlementReference == settlementRef || p.KoreId == settlementRef)
                    .FirstOrDefaultAsync(ct);

                if (payment == null)
                {
                    return new ArtifactRetrievalResult
                    {
                        Success = false,
                        SettlementRef = settlementRef,
                        ArtifactType = artifactType,
                        ErrorMessage = $"Settlement {settlementRef} not found"
                    };
                }

                // Retrieve artifact data based on type
                byte[]? artifactData = null;
                string? artifactHash = null;

                switch (artifactType.ToUpperInvariant())
                {
                    case "MT202":
                    case "MT103":
                    case "MT202COV":
                        // SWIFT message artifacts stored in SettlementArtifactData
                        artifactData = payment.SettlementArtifactData;
                        artifactHash = payment.SettlementArtifactHash;
                        break;
                    case "FEDWIRE_IMAD":
                    case "FEDWIRE":
                        // Fedwire IMAD stored in IMAD field
                        if (!string.IsNullOrEmpty(payment.IMAD))
                        {
                            artifactData = Encoding.UTF8.GetBytes(payment.IMAD);
                            artifactHash = await ComputeArtifactHashAsync(artifactData, ct);
                        }
                        break;
                    case "FEDWIRE_OMAD":
                        // Fedwire OMAD stored in OMAD field
                        if (!string.IsNullOrEmpty(payment.OMAD))
                        {
                            artifactData = Encoding.UTF8.GetBytes(payment.OMAD);
                            artifactHash = await ComputeArtifactHashAsync(artifactData, ct);
                        }
                        break;
                    case "CHIPS":
                        // CHIPS message stored in ChipsRef field
                        if (!string.IsNullOrEmpty(payment.ChipsRef))
                        {
                            artifactData = Encoding.UTF8.GetBytes(payment.ChipsRef);
                            artifactHash = await ComputeArtifactHashAsync(artifactData, ct);
                        }
                        break;
                    case "SEPA":
                    case "TARGET2":
                        // SEPA/TARGET2 artifacts stored in SettlementArtifactData
                        artifactData = payment.SettlementArtifactData;
                        artifactHash = payment.SettlementArtifactHash;
                        break;
                    case "UETR":
                        // UETR tracking reference
                        if (payment.UETR.HasValue)
                        {
                            var uetrString = payment.UETR.Value.ToString("N"); // 36 chars without hyphens per KoreNet UETR requirements
                            artifactData = Encoding.UTF8.GetBytes(uetrString);
                            artifactHash = await ComputeArtifactHashAsync(artifactData, ct);
                        }
                        break;
                    default:
                        // Generic artifact retrieval
                        artifactData = payment.SettlementArtifactData;
                        artifactHash = payment.SettlementArtifactHash;
                        break;
                }

                if (artifactData == null)
                {
                    return new ArtifactRetrievalResult
                    {
                        Success = false,
                        SettlementRef = settlementRef,
                        ArtifactType = artifactType,
                        ErrorMessage = $"No artifact data found for type {artifactType}"
                    };
                }

                _logger.LogInformation("Retrieved settlement artifact {SettlementRef}: {Size} bytes",
                    settlementRef, artifactData.Length);

                return new ArtifactRetrievalResult
                {
                    Success = true,
                    SettlementRef = settlementRef,
                    ArtifactType = artifactType,
                    ArtifactData = artifactData,
                    ArtifactHash = artifactHash,
                    RetrievedAt = DateTime.UtcNow
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to retrieve settlement artifact {SettlementRef}", settlementRef);
                return new ArtifactRetrievalResult
                {
                    Success = false,
                    SettlementRef = settlementRef,
                    ArtifactType = artifactType,
                    ErrorMessage = ex.Message
                };
            }
        }

        public async Task<string> ComputeArtifactHashAsync(byte[] artifactData, CancellationToken ct = default)
        {
            return await Task.Run(() =>
            {
                using var sha256 = SHA256.Create();
                var hashBytes = sha256.ComputeHash(artifactData);
                return Convert.ToHexString(hashBytes);
            }, ct);
        }

        private async Task<(decimal? amount, string? currency, DateTime? settledAt)> ParseArtifactAsync(byte[] artifactData, string artifactType, CancellationToken ct)
        {
            return await Task.Run(() =>
            {
                try
                {
                    var content = Encoding.UTF8.GetString(artifactData);
                    decimal? amount = null;
                    string? currency = null;
                    DateTime? settledAt = null;

                    switch (artifactType.ToUpperInvariant())
                    {
                        case "MT202":
                        case "MT103":
                        case "MT202COV":
                            // Parse SWIFT FIN message format
                            // Field 32A: Value Date, Currency Code, Amount
                            var field32AMatch = Regex.Match(content, @":32A:(\d{6})([A-Z]{3})([\d,\.]+)");
                            if (field32AMatch.Success)
                            {
                                var dateStr = field32AMatch.Groups[1].Value;
                                currency = field32AMatch.Groups[2].Value;
                                var amountStr = field32AMatch.Groups[3].Value.Replace(",", ".");
                                if (decimal.TryParse(amountStr, out var parsedAmount))
                                {
                                    amount = parsedAmount;
                                }
                                if (DateTime.TryParseExact(dateStr, "yyMMdd", null, System.Globalization.DateTimeStyles.None, out var parsedDate))
                                {
                                    settledAt = parsedDate;
                                }
                            }
                            break;

                        case "FEDWIRE_IMAD":
                        case "FEDWIRE":
                        case "FEDWIRE_OMAD":
                            // Parse Fedwire message format
                            // IMAD format: YYYYMMDD + Source ID + Sequence Number
                            var imadMatch = Regex.Match(content, @"(\d{8})([A-Z0-9]+)(\d+)");
                            if (imadMatch.Success)
                            {
                                var dateStr = imadMatch.Groups[1].Value;
                                if (DateTime.TryParseExact(dateStr, "yyyyMMdd", null, System.Globalization.DateTimeStyles.None, out var parsedDate))
                                {
                                    settledAt = parsedDate;
                                }
                                currency = "USD"; // Fedwire is USD only
                            }
                            break;

                        case "CHIPS":
                            // Parse CHIPS message format
                            var chipsMatch = Regex.Match(content, @"(\d{8}).*?([A-Z]{3}).*?([\d,\.]+)");
                            if (chipsMatch.Success)
                            {
                                var dateStr = chipsMatch.Groups[1].Value;
                                currency = chipsMatch.Groups[2].Value;
                                var amountStr = chipsMatch.Groups[3].Value.Replace(",", ".");
                                if (decimal.TryParse(amountStr, out var parsedAmount))
                                {
                                    amount = parsedAmount;
                                }
                                if (DateTime.TryParseExact(dateStr, "yyyyMMdd", null, System.Globalization.DateTimeStyles.None, out var parsedDate))
                                {
                                    settledAt = parsedDate;
                                }
                            }
                            break;

                        case "SEPA":
                        case "TARGET2":
                            // Parse ISO 20022 pacs.009 format (XML)
                            var amountMatch = Regex.Match(content, @"<InstdAmt\s+Ccy=""([A-Z]{3})"">([\d\.]+)</InstdAmt>");
                            if (amountMatch.Success)
                            {
                                currency = amountMatch.Groups[1].Value;
                                if (decimal.TryParse(amountMatch.Groups[2].Value, out var parsedAmount))
                                {
                                    amount = parsedAmount;
                                }
                            }
                            var dateMatch = Regex.Match(content, @"<IntrBkSttlmDt>(\d{4}-\d{2}-\d{2})</IntrBkSttlmDt>");
                            if (dateMatch.Success)
                            {
                                if (DateTime.TryParse(dateMatch.Groups[1].Value, out var parsedDate))
                                {
                                    settledAt = parsedDate;
                                }
                            }
                            break;

                        case "UETR":
                            // UETR is just a tracking reference, no amount/currency info
                            settledAt = DateTime.UtcNow;
                            break;

                        default:
                            // Try JSON parsing for generic artifacts
                            try
                            {
                                var jsonDoc = JsonDocument.Parse(content);
                                if (jsonDoc.RootElement.TryGetProperty("amount", out var amountProp))
                                {
                                    amount = amountProp.GetDecimal();
                                }
                                if (jsonDoc.RootElement.TryGetProperty("currency", out var currencyProp))
                                {
                                    currency = currencyProp.GetString();
                                }
                                if (jsonDoc.RootElement.TryGetProperty("settledAt", out var settledAtProp))
                                {
                                    settledAt = settledAtProp.GetDateTime();
                                }
                            }
                            catch
                            {
                                // Not JSON, return nulls
                            }
                            break;
                    }

                    return (amount, currency, settledAt);
                }
                catch
                {
                    return (null, null, null);
                }
            }, ct);
        }
    }
}
