using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using KoreNet.AccountsOrchestrator.Module.Evidence;
using KoreNet.AccountsOrchestrator.Module.Interfaces;
using KoreNet.AccountsOrchestrator.Module.Models;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Options;

namespace KoreNet.AccountsOrchestrator.Module.Services;

public class EvidenceIngestionService : IEvidenceIngestionService
{
    private readonly ILogger<EvidenceIngestionService> _logger;
    private readonly IMT940Parser _mt940Parser;
    private readonly ICamt053Parser _camt053Parser;
    private readonly EvidenceIngestionPolicy _policy;

    public EvidenceIngestionService(
        ILogger<EvidenceIngestionService> logger,
        IMT940Parser mt940Parser,
        ICamt053Parser camt053Parser,
        IOptions<EvidenceIngestionPolicy> policy)
    {
        _logger = logger;
        _mt940Parser = mt940Parser;
        _camt053Parser = camt053Parser;
        _policy = policy.Value;
    }

    public async Task<ParsedEvidence> IngestEvidenceAsync(byte[] rawEvidence, EvidenceSourceType sourceType, string provenance, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Ingesting evidence of type {SourceType} from {Provenance}", sourceType, provenance);

        if (!_policy.AcceptedSources.Contains(sourceType))
        {
            throw new InvalidOperationException($"Evidence source type {sourceType} is not accepted");
        }

        var hash = await ComputeEvidenceHashAsync(rawEvidence, cancellationToken);
        var content = Encoding.UTF8.GetString(rawEvidence);

        var evidence = sourceType switch
        {
            EvidenceSourceType.MT940 => await ParseMT940Async(content, cancellationToken),
            EvidenceSourceType.MT950 => await ParseMT950Async(content, cancellationToken),
            EvidenceSourceType.ISO20022_CAMT_053 => await ParseCamt053Async(content, cancellationToken),
            EvidenceSourceType.ISO20022_CAMT_054 => await ParseCamt054Async(content, cancellationToken),
            EvidenceSourceType.BankPortalExport => await ParseBankPortalExportAsync(rawEvidence, "json", cancellationToken),
            EvidenceSourceType.OpenAPI_Response => await ParseOpenApiResponseAsync(content, cancellationToken),
            EvidenceSourceType.OfficialConfirmation => await ParseOfficialConfirmationAsync(content, cancellationToken),
            _ => throw new InvalidOperationException($"Unsupported evidence source type: {sourceType}")
        };

        evidence.RawHash = hash;
        evidence.Provenance = provenance;
        evidence.SourceType = sourceType;

        var isValid = await ValidateEvidenceAsync(evidence, cancellationToken);
        evidence.IsValid = isValid;

        if (!isValid && _policy.Verification.RejectIfMissingIdentifiers)
        {
            _logger.LogWarning("Evidence validation failed - missing required identifiers");
        }

        return evidence;
    }

    public Task<ParsedEvidence> ParseMT940Async(string rawMessage, CancellationToken cancellationToken = default)
    {
        var evidence = new ParsedEvidence { SourceType = EvidenceSourceType.MT940 };

        if (_mt940Parser.TryParse(rawMessage, out var statement, out var error))
        {
            evidence.IsValid = true;
            evidence.Identifiers.AccountNumbers.Add(statement!.AccountIdentification);
            
            foreach (var transaction in statement.Transactions)
            {
                evidence.Transactions.Add(new ExtractedTransaction
                {
                    TransactionId = transaction.Reference,
                    ValueDate = transaction.ValueDate,
                    BookingDate = transaction.EntryDate,
                    Amount = transaction.Amount,
                    DebitCredit = transaction.DebitCredit,
                    Reference = transaction.Reference,
                    Description = transaction.InformationToAccountOwner
                });
            }

            evidence.Balance = new ExtractedBalance
            {
                OpeningBalance = statement.OpeningBalance.Amount * (statement.OpeningBalance.DebitCredit == "D" ? -1 : 1),
                ClosingBalance = statement.ClosingBalance.Amount * (statement.ClosingBalance.DebitCredit == "D" ? -1 : 1),
                AvailableBalance = statement.ClosingAvailableBalance?.Amount,
                Currency = statement.ClosingBalance.Currency,
                AsOfDate = statement.ClosingBalance.Date
            };
        }
        else
        {
            evidence.IsValid = false;
            evidence.ValidationError = error;
        }

        return Task.FromResult(evidence); // Production: sync result wrapped
    }

    public Task<ParsedEvidence> ParseMT950Async(string rawMessage, CancellationToken cancellationToken = default)
    {
        return ParseMT940Async(rawMessage, cancellationToken);
    }

    public Task<ParsedEvidence> ParseCamt053Async(string rawXml, CancellationToken cancellationToken = default)
    {
        var evidence = new ParsedEvidence { SourceType = EvidenceSourceType.ISO20022_CAMT_053 };

        if (_camt053Parser.TryParse(rawXml, out var document, out var error))
        {
            evidence.IsValid = true;

            foreach (var statement in document!.Statements)
            {
                if (!string.IsNullOrEmpty(statement.Account.IBAN))
                {
                    evidence.Identifiers.IBANs.Add(statement.Account.IBAN);
                }
                if (!string.IsNullOrEmpty(statement.Account.OtherId))
                {
                    evidence.Identifiers.AccountNumbers.Add(statement.Account.OtherId);
                }

                foreach (var entry in statement.Entries)
                {
                    foreach (var txDetails in entry.TransactionDetails)
                    {
                        evidence.Transactions.Add(new ExtractedTransaction
                        {
                            TransactionId = txDetails.TransactionId ?? txDetails.EndToEndId ?? entry.EntryReference ?? string.Empty,
                            ValueDate = entry.ValueDate,
                            BookingDate = entry.BookingDate,
                            Amount = txDetails.Amount ?? entry.Amount,
                            Currency = txDetails.Currency ?? entry.Currency,
                            DebitCredit = entry.CreditDebitIndicator,
                            Reference = txDetails.EndToEndId,
                            Description = txDetails.RemittanceInformation,
                            CounterpartyName = entry.CreditDebitIndicator == "CRDT" 
                                ? txDetails.Debtor?.Name 
                                : txDetails.Creditor?.Name,
                            CounterpartyAccount = entry.CreditDebitIndicator == "CRDT"
                                ? txDetails.Debtor?.IBAN ?? txDetails.Debtor?.OtherId
                                : txDetails.Creditor?.IBAN ?? txDetails.Creditor?.OtherId
                        });
                    }
                }

                var openingBalance = statement.Balances.FirstOrDefault(b => b.Type == "OPBD");
                var closingBalance = statement.Balances.FirstOrDefault(b => b.Type == "CLBD");
                var availableBalance = statement.Balances.FirstOrDefault(b => b.Type == "CLAV");

                if (closingBalance != null)
                {
                    evidence.Balance = new ExtractedBalance
                    {
                        OpeningBalance = openingBalance?.Amount ?? 0,
                        ClosingBalance = closingBalance.Amount,
                        AvailableBalance = availableBalance?.Amount,
                        Currency = closingBalance.Currency,
                        AsOfDate = closingBalance.Date
                    };
                }
            }
        }
        else
        {
            evidence.IsValid = false;
            evidence.ValidationError = error;
        }

        return Task.FromResult(evidence); // Production: sync result wrapped
    }

    public Task<ParsedEvidence> ParseCamt054Async(string rawXml, CancellationToken cancellationToken = default)
    {
        return ParseCamt053Async(rawXml, cancellationToken);
    }

    public Task<ParsedEvidence> ParseBankPortalExportAsync(byte[] exportData, string format, CancellationToken cancellationToken = default)
    {
        var evidence = new ParsedEvidence { SourceType = EvidenceSourceType.BankPortalExport };

        try
        {
            var content = Encoding.UTF8.GetString(exportData);
            var json = JsonDocument.Parse(content);
            
            if (json.RootElement.TryGetProperty("accountNumber", out var accountNumber))
            {
                evidence.Identifiers.AccountNumbers.Add(accountNumber.GetString() ?? string.Empty);
            }
            if (json.RootElement.TryGetProperty("iban", out var iban))
            {
                evidence.Identifiers.IBANs.Add(iban.GetString() ?? string.Empty);
            }
            if (json.RootElement.TryGetProperty("cif", out var cif))
            {
                evidence.Identifiers.CIF = cif.GetString();
            }

            evidence.IsValid = true;
        }
        catch (Exception ex)
        {
            evidence.IsValid = false;
            evidence.ValidationError = ex.Message;
        }

        return Task.FromResult(evidence); // Production: sync result wrapped
    }

    public Task<ParsedEvidence> ParseOpenApiResponseAsync(string jsonResponse, CancellationToken cancellationToken = default)
    {
        var evidence = new ParsedEvidence { SourceType = EvidenceSourceType.OpenAPI_Response };

        try
        {
            var json = JsonDocument.Parse(jsonResponse);
            
            ExtractIdentifiersFromJson(json.RootElement, evidence.Identifiers);
            evidence.IsValid = true;
        }
        catch (Exception ex)
        {
            evidence.IsValid = false;
            evidence.ValidationError = ex.Message;
        }

        return Task.FromResult(evidence); // Production: sync result wrapped
    }

    private Task<ParsedEvidence> ParseOfficialConfirmationAsync(string content, CancellationToken cancellationToken = default)
    {
        var evidence = new ParsedEvidence { SourceType = EvidenceSourceType.OfficialConfirmation };

        try
        {
            if (content.TrimStart().StartsWith("{") || content.TrimStart().StartsWith("["))
            {
                var json = JsonDocument.Parse(content);
                ExtractIdentifiersFromJson(json.RootElement, evidence.Identifiers);
            }
            
            evidence.IsValid = true;
        }
        catch (Exception ex)
        {
            evidence.IsValid = false;
            evidence.ValidationError = ex.Message;
        }

        return Task.FromResult(evidence); // Production: sync result wrapped
    }

    private void ExtractIdentifiersFromJson(JsonElement element, ExtractedIdentifiers identifiers)
    {
        if (element.ValueKind == JsonValueKind.Object)
        {
            foreach (var property in element.EnumerateObject())
            {
                var name = property.Name.ToLowerInvariant();
                
                if (name.Contains("accountnumber") || name.Contains("account_number"))
                {
                    identifiers.AccountNumbers.Add(property.Value.GetString() ?? string.Empty);
                }
                else if (name.Contains("iban"))
                {
                    identifiers.IBANs.Add(property.Value.GetString() ?? string.Empty);
                }
                else if (name == "cif" || name.Contains("customerid") || name.Contains("customer_id"))
                {
                    identifiers.CIF = property.Value.GetString();
                }
                else if (name.Contains("mandateid") || name.Contains("mandate_id"))
                {
                    identifiers.MandateIds.Add(property.Value.GetString() ?? string.Empty);
                }
                else if (name.Contains("beneficiaryid") || name.Contains("beneficiary_id"))
                {
                    identifiers.BeneficiaryIds.Add(property.Value.GetString() ?? string.Empty);
                }
                else if (name.Contains("facilityid") || name.Contains("facility_id"))
                {
                    identifiers.FacilityIds.Add(property.Value.GetString() ?? string.Empty);
                }
                else if (property.Value.ValueKind == JsonValueKind.Object || property.Value.ValueKind == JsonValueKind.Array)
                {
                    ExtractIdentifiersFromJson(property.Value, identifiers);
                }
            }
        }
        else if (element.ValueKind == JsonValueKind.Array)
        {
            foreach (var item in element.EnumerateArray())
            {
                ExtractIdentifiersFromJson(item, identifiers);
            }
        }
    }

    public Task<bool> ValidateEvidenceAsync(ParsedEvidence evidence, CancellationToken cancellationToken = default)
    {
        if (_policy.Verification.RequireHash && string.IsNullOrEmpty(evidence.RawHash))
        {
            evidence.ValidationError = "Evidence hash is required";
            return Task.FromResult(false); // Production: sync result wrapped
        }

        if (_policy.Verification.RequireProvenance && string.IsNullOrEmpty(evidence.Provenance))
        {
            evidence.ValidationError = "Evidence provenance is required";
            return Task.FromResult(false); // Production: sync result wrapped
        }

        if (_policy.Extraction.AccountIdentifiersRequired)
        {
            if (evidence.Identifiers.AccountNumbers.Count == 0 && evidence.Identifiers.IBANs.Count == 0)
            {
                evidence.ValidationError = "Account identifiers are required";
                return Task.FromResult(false); // Production: sync result wrapped
            }
        }

        return Task.FromResult(true); // Production: sync result wrapped
    }

    public Task<string> ComputeEvidenceHashAsync(byte[] rawEvidence, CancellationToken cancellationToken = default)
    {
        using var sha256 = SHA256.Create();
        var hash = sha256.ComputeHash(rawEvidence);
        return Task.FromResult(Convert.ToHexString(hash).ToLowerInvariant());
    }

    public Task<BankConfirmation> ExtractBankConfirmationAsync(ParsedEvidence evidence, CancellationToken cancellationToken = default)
    {
        var confirmation = new BankConfirmation
        {
            SourceType = evidence.SourceType,
            ReceivedAt = DateTime.UtcNow,
            CIF = evidence.Identifiers.CIF,
            CustomerProfileId = evidence.Identifiers.CustomerProfileId,
            RawEvidenceHash = evidence.RawHash,
            Provenance = evidence.Provenance
        };

        foreach (var accountNumber in evidence.Identifiers.AccountNumbers)
        {
            confirmation.ConfirmedAccounts.Add(new ConfirmedAccount
            {
                AccountNumber = accountNumber,
                Status = "CONFIRMED"
            });
        }

        foreach (var iban in evidence.Identifiers.IBANs)
        {
            var existing = confirmation.ConfirmedAccounts.FirstOrDefault(a => a.IBAN == iban);
            if (existing == null)
            {
                confirmation.ConfirmedAccounts.Add(new ConfirmedAccount
                {
                    IBAN = iban,
                    Status = "CONFIRMED"
                });
            }
        }

        foreach (var mandateId in evidence.Identifiers.MandateIds)
        {
            confirmation.ConfirmedMandates.Add(new ConfirmedMandate
            {
                MandateId = mandateId,
                Status = "CONFIRMED"
            });
        }

        foreach (var beneficiaryId in evidence.Identifiers.BeneficiaryIds)
        {
            confirmation.ConfirmedBeneficiaries.Add(new ConfirmedBeneficiary
            {
                BeneficiaryId = beneficiaryId,
                Status = "CONFIRMED"
            });
        }

        foreach (var facilityId in evidence.Identifiers.FacilityIds)
        {
            confirmation.ConfirmedFacilities.Add(new ConfirmedFacility
            {
                FacilityId = facilityId,
                Status = "CONFIRMED"
            });
        }

        return Task.FromResult(confirmation); // Production: sync result wrapped
    }
}
