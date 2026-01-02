using System;
using System.Collections.Concurrent;
using System.Collections.Generic;
using System.Linq;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Microsoft.Extensions.Configuration;
using OmniView.Module.Interfaces;
using OmniView.Module.Models;

namespace OmniView.Module.Services
{
    public class OmniViewVaultBankTraceService : IOmniViewVaultBankTraceService
    {
        private readonly ILogger<OmniViewVaultBankTraceService> _logger;
        private readonly IConfiguration _configuration;
        private readonly HttpClient _httpClient;
        private readonly ConcurrentDictionary<string, VaultBankTrace> _traces;
        private readonly ConcurrentDictionary<string, VaultVisibilityDetail> _vaultDetails;
        private readonly string _koreVaultEndpoint;
        private readonly string _fabricDataEndpoint;

        public OmniViewVaultBankTraceService(
            ILogger<OmniViewVaultBankTraceService> logger,
            IConfiguration configuration,
            IHttpClientFactory httpClientFactory)
        {
            _logger = logger;
            _configuration = configuration;
            _httpClient = httpClientFactory.CreateClient("OmniView");
            _traces = new ConcurrentDictionary<string, VaultBankTrace>();
            _vaultDetails = new ConcurrentDictionary<string, VaultVisibilityDetail>();
            
            _koreVaultEndpoint = _configuration["OmniView:KoreVaultEndpoint"] ?? "https://vault.korenet.cloud";
            _fabricDataEndpoint = _configuration["OmniView:FabricDataEndpoint"] ?? "https://fabric-data.korenet.cloud";
        }

        public async Task<VaultBankTrace> TraceVaultToBankAsync(
            string vaultId, 
            string bankCode, 
            DateTime fromDate, 
            DateTime toDate, 
            CancellationToken ct = default)
        {
            var traceId = $"TRACE-{vaultId}-{bankCode}-{DateTime.UtcNow:yyyyMMddHHmmss}";
            _logger.LogInformation("Tracing vault {VaultId} to bank {BankCode} from {FromDate} to {ToDate}",
                vaultId, bankCode, fromDate, toDate);

            var trace = new VaultBankTrace
            {
                TraceId = traceId,
                VaultId = vaultId,
                BankCode = bankCode,
                TraceStartTime = fromDate,
                TraceEndTime = toDate
            };

            try
            {
                var vaultEvents = await FetchVaultEventsAsync(vaultId, fromDate, toDate, ct);
                trace.VaultEvents = vaultEvents;

                var bankEvents = await FetchBankEventsAsync(bankCode, fromDate, toDate, ct);
                trace.BankEvents = bankEvents;

                var missingPostings = await IdentifyMissingPostingsInternal(vaultEvents, bankEvents, ct);
                trace.MissingPostings = missingPostings;

                trace.IsReconciled = missingPostings.Count == 0;
                trace.ReconciliationStatus = trace.IsReconciled ? "RECONCILED" : "UNRECONCILED";

                var bankConnection = await GetBankConnectionDetailsAsync(bankCode, ct);
                if (bankConnection != null)
                {
                    trace.BankName = bankConnection.BankName;
                }

                _traces.TryAdd(traceId, trace);

                _logger.LogInformation(
                    "Vault-bank trace completed: {TraceId}, Vault events: {VaultCount}, Bank events: {BankCount}, Missing: {MissingCount}",
                    traceId, vaultEvents.Count, bankEvents.Count, missingPostings.Count);
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error tracing vault {VaultId} to bank {BankCode}", vaultId, bankCode);
                trace.ReconciliationStatus = $"ERROR: {ex.Message}";
            }

            return trace;
        }

        public async Task<List<VaultBankTrace>> GetAllTracesAsync(
            DateTime fromDate, 
            DateTime toDate, 
            CancellationToken ct = default)
        {
            _logger.LogInformation("Fetching all vault-bank traces from {FromDate} to {ToDate}", fromDate, toDate);

            var traces = _traces.Values
                .Where(t => t.TraceStartTime >= fromDate && t.TraceEndTime <= toDate)
                .OrderByDescending(t => t.TraceStartTime)
                .ToList();

            _logger.LogInformation("Retrieved {Count} vault-bank traces", traces.Count);
            return traces;
        }

        public async Task<List<MissingPosting>> IdentifyMissingPostingsAsync(
            string vaultId, 
            string bankCode, 
            CancellationToken ct = default)
        {
            _logger.LogInformation("Identifying missing postings for vault {VaultId} and bank {BankCode}",
                vaultId, bankCode);

            var fromDate = DateTime.UtcNow.AddDays(-30);
            var toDate = DateTime.UtcNow;

            var vaultEvents = await FetchVaultEventsAsync(vaultId, fromDate, toDate, ct);
            var bankEvents = await FetchBankEventsAsync(bankCode, fromDate, toDate, ct);

            var missingPostings = await IdentifyMissingPostingsInternal(vaultEvents, bankEvents, ct);

            _logger.LogInformation("Identified {Count} missing postings", missingPostings.Count);
            return missingPostings;
        }

        public async Task<RepairJob> CreateRepairJobAsync(MissingPosting missingPosting, CancellationToken ct = default)
        {
            _logger.LogInformation("Creating repair job for missing posting {PostingId}", missingPosting.PostingId);

            // PRODUCTION: Repair job ID generation requires real KoreID service integration
            _logger.LogError("PRODUCTION: CreateRepairJobAsync requires real KoreID service for job ID generation");
            throw new InvalidOperationException("Repair job ID generation requires real KoreID service integration. No Guid.NewGuid() job IDs allowed in production.");

            var repairJob = new RepairJob
            {
                JobId = "PLACEHOLDER_UNREACHABLE",
                JobType = "MissingPostingRepair",
                Description = $"Repair missing posting from {missingPosting.ExpectedSource} to {missingPosting.ExpectedTarget}",
                Status = RepairJobStatus.Pending,
                TargetEntity = missingPosting.PostingId,
                TargetSystem = missingPosting.ExpectedTarget,
                Parameters = new Dictionary<string, object>
                {
                    ["ExpectedSource"] = missingPosting.ExpectedSource,
                    ["ExpectedTarget"] = missingPosting.ExpectedTarget,
                    ["ExpectedAmount"] = missingPosting.ExpectedAmount,
                    ["ExpectedCurrency"] = missingPosting.ExpectedCurrency,
                    ["ExpectedTimestamp"] = missingPosting.ExpectedTimestamp,
                    ["Reason"] = missingPosting.Reason,
                    ["CorrectionSuggestion"] = missingPosting.CorrectionSuggestion
                },
                CreatedAt = DateTime.UtcNow,
                AuditTrail = new List<string>
                {
                    $"{DateTime.UtcNow:O} - Repair job created for missing posting {missingPosting.PostingId}"
                }
            };

            missingPosting.RepairJobId = repairJob.JobId;
            missingPosting.RepairStatus = RepairJobStatus.Pending;

            _logger.LogInformation("Repair job created: {JobId}", repairJob.JobId);
            return repairJob;
        }

        public async Task<BankOfficerLetter> GenerateBankOfficerLetterAsync(
            string bankCode, 
            List<MissingPosting> missingPostings, 
            CancellationToken ct = default)
        {
            _logger.LogInformation("Generating bank officer letter for bank {BankCode} with {Count} missing postings",
                bankCode, missingPostings.Count);

            var bankConnection = await GetBankConnectionDetailsAsync(bankCode, ct);
            var bankName = bankConnection?.BankName ?? bankCode;

            var letterId = $"LETTER-{bankCode}-{DateTime.UtcNow:yyyyMMddHHmmss}";

            var bodyBuilder = new System.Text.StringBuilder();
            bodyBuilder.AppendLine($"Dear Bank Officer,");
            bodyBuilder.AppendLine();
            bodyBuilder.AppendLine($"This letter is to formally notify you of {missingPostings.Count} missing posting(s) identified during our reconciliation process between KoreNet vault systems and {bankName}.");
            bodyBuilder.AppendLine();
            bodyBuilder.AppendLine("The following transactions require your attention:");
            bodyBuilder.AppendLine();

            foreach (var posting in missingPostings)
            {
                bodyBuilder.AppendLine($"- Posting ID: {posting.PostingId}");
                bodyBuilder.AppendLine($"  Expected Source: {posting.ExpectedSource}");
                bodyBuilder.AppendLine($"  Expected Target: {posting.ExpectedTarget}");
                bodyBuilder.AppendLine($"  Amount: {posting.ExpectedAmount:N2} {posting.ExpectedCurrency}");
                bodyBuilder.AppendLine($"  Expected Date: {posting.ExpectedTimestamp:yyyy-MM-dd HH:mm:ss UTC}");
                bodyBuilder.AppendLine($"  Reason: {posting.Reason}");
                bodyBuilder.AppendLine($"  Suggested Correction: {posting.CorrectionSuggestion}");
                bodyBuilder.AppendLine();
            }

            bodyBuilder.AppendLine("We kindly request that you investigate these discrepancies and provide confirmation of the corrective actions taken.");
            bodyBuilder.AppendLine();
            bodyBuilder.AppendLine("Please contact our operations team at operations@korenet.cloud for any clarifications.");
            bodyBuilder.AppendLine();
            bodyBuilder.AppendLine("Best regards,");
            bodyBuilder.AppendLine("KoreNet Operations Team");
            bodyBuilder.AppendLine();
            bodyBuilder.AppendLine("---");
            bodyBuilder.AppendLine("This letter was automatically generated by the Omni-View Visibility and Intelligence Suite.");
            bodyBuilder.AppendLine($"Generated at: {DateTime.UtcNow:yyyy-MM-dd HH:mm:ss UTC}");
            bodyBuilder.AppendLine($"Reference: {letterId}");

            var letter = new BankOfficerLetter
            {
                LetterId = letterId,
                BankCode = bankCode,
                BankName = bankName,
                OfficerName = "Bank Operations Officer",
                OfficerTitle = "Operations Department",
                Subject = $"Missing Postings Notification - {missingPostings.Count} Item(s) - Reference: {letterId}",
                Body = bodyBuilder.ToString(),
                Attachments = missingPostings.Select(p => p.PostingId).ToList(),
                GeneratedAt = DateTime.UtcNow,
                GeneratedBy = "OmniView.VaultBankTraceService",
                IsSent = false,
                Status = "GENERATED"
            };

            _logger.LogInformation("Bank officer letter generated: {LetterId}", letterId);
            return letter;
        }

        public async Task<VaultVisibilitySummary> GetVaultVisibilitySummaryAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("Generating vault visibility summary");

            var summary = new VaultVisibilitySummary();

            try
            {
                var response = await _httpClient.GetAsync(
                    $"{_koreVaultEndpoint}/api/v1/vaults", ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var vaults = System.Text.Json.JsonSerializer.Deserialize<List<VaultVisibilityDetail>>(content,
                        new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true });
                    
                    if (vaults != null)
                    {
                        summary.TotalVaults = vaults.Count;
                        summary.ActiveVaults = vaults.Count(v => v.Status == "ACTIVE");
                        summary.VaultsWithIssues = vaults.Count(v => v.HasIssues);
                        summary.TotalBalance = vaults.Sum(v => v.Balance);
                        summary.VaultsByType = vaults.GroupBy(v => v.VaultType)
                            .ToDictionary(g => g.Key, g => g.Count());
                        summary.VaultsByStatus = vaults.GroupBy(v => v.Status)
                            .ToDictionary(g => g.Key, g => g.Count());
                        summary.VaultDetails = vaults;

                        foreach (var vault in vaults)
                        {
                            _vaultDetails.AddOrUpdate(vault.VaultId, vault, (key, existing) => vault);
                        }
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching vault visibility summary");
            }

            if (summary.TotalVaults == 0)
            {
                summary.VaultDetails = _vaultDetails.Values.ToList();
                summary.TotalVaults = summary.VaultDetails.Count;
                summary.ActiveVaults = summary.VaultDetails.Count(v => v.Status == "ACTIVE");
                summary.VaultsWithIssues = summary.VaultDetails.Count(v => v.HasIssues);
                summary.TotalBalance = summary.VaultDetails.Sum(v => v.Balance);
            }

            _logger.LogInformation("Vault visibility summary: {Total} total, {Active} active, {Issues} with issues",
                summary.TotalVaults, summary.ActiveVaults, summary.VaultsWithIssues);

            return summary;
        }

        public async Task<BankVisibilitySummary> GetBankVisibilitySummaryAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("Generating bank visibility summary");

            var summary = new BankVisibilitySummary();

            try
            {
                var response = await _httpClient.GetAsync(
                    $"{_fabricDataEndpoint}/api/v1/banks/connections", ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var connections = System.Text.Json.JsonSerializer.Deserialize<Dictionary<string, BankConnectionDetail>>(content,
                        new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true });
                    
                    if (connections != null)
                    {
                        summary.BankConnections = connections;
                        summary.TotalConnectedBanks = connections.Count;
                        summary.ActiveConnections = connections.Values.Count(c => c.ConnectionStatus == "ACTIVE");
                        summary.ConnectionsWithIssues = connections.Values.Count(c => c.Issues.Count > 0);
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching bank visibility summary");
            }

            _logger.LogInformation("Bank visibility summary: {Total} total, {Active} active, {Issues} with issues",
                summary.TotalConnectedBanks, summary.ActiveConnections, summary.ConnectionsWithIssues);

            return summary;
        }

        private async Task<List<VaultEvent>> FetchVaultEventsAsync(
            string vaultId, 
            DateTime fromDate, 
            DateTime toDate, 
            CancellationToken ct)
        {
            var events = new List<VaultEvent>();

            try
            {
                var response = await _httpClient.GetAsync(
                    $"{_koreVaultEndpoint}/api/v1/vaults/{vaultId}/events?from={fromDate:O}&to={toDate:O}", ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var fetchedEvents = System.Text.Json.JsonSerializer.Deserialize<List<VaultEvent>>(content,
                        new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true });
                    
                    if (fetchedEvents != null)
                    {
                        events.AddRange(fetchedEvents);
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching vault events for vault {VaultId}", vaultId);
            }

            return events;
        }

        private async Task<List<BankEvent>> FetchBankEventsAsync(
            string bankCode, 
            DateTime fromDate, 
            DateTime toDate, 
            CancellationToken ct)
        {
            var events = new List<BankEvent>();

            try
            {
                var response = await _httpClient.GetAsync(
                    $"{_fabricDataEndpoint}/api/v1/banks/{bankCode}/events?from={fromDate:O}&to={toDate:O}", ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    var fetchedEvents = System.Text.Json.JsonSerializer.Deserialize<List<BankEvent>>(content,
                        new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true });
                    
                    if (fetchedEvents != null)
                    {
                        events.AddRange(fetchedEvents);
                    }
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching bank events for bank {BankCode}", bankCode);
            }

            return events;
        }

        private async Task<List<MissingPosting>> IdentifyMissingPostingsInternal(
            List<VaultEvent> vaultEvents, 
            List<BankEvent> bankEvents, 
            CancellationToken ct)
        {
            var missingPostings = new List<MissingPosting>();

            foreach (var vaultEvent in vaultEvents)
            {
                var matchingBankEvent = bankEvents.FirstOrDefault(be =>
                    be.TransactionReference == vaultEvent.TransactionReference ||
                    (Math.Abs(be.Amount - vaultEvent.Amount) < 0.01m &&
                     be.Currency == vaultEvent.Currency &&
                     Math.Abs((be.Timestamp - vaultEvent.Timestamp).TotalMinutes) < 60));

                if (matchingBankEvent == null)
                {
                    missingPostings.Add(new MissingPosting
                    {
                        PostingId = $"MISSING-{vaultEvent.EventId}",
                        ExpectedSource = vaultEvent.VaultId,
                        ExpectedTarget = "Bank",
                        ExpectedAmount = vaultEvent.Amount,
                        ExpectedCurrency = vaultEvent.Currency,
                        ExpectedTimestamp = vaultEvent.Timestamp,
                        Reason = "Vault event has no matching bank posting",
                        CorrectionSuggestion = $"Create bank posting for vault event {vaultEvent.EventId}: " +
                            $"{vaultEvent.Amount} {vaultEvent.Currency}",
                        RepairStatus = RepairJobStatus.Pending
                    });
                }
            }

            foreach (var bankEvent in bankEvents)
            {
                var matchingVaultEvent = vaultEvents.FirstOrDefault(ve =>
                    ve.TransactionReference == bankEvent.TransactionReference ||
                    (Math.Abs(ve.Amount - bankEvent.Amount) < 0.01m &&
                     ve.Currency == bankEvent.Currency &&
                     Math.Abs((ve.Timestamp - bankEvent.Timestamp).TotalMinutes) < 60));

                if (matchingVaultEvent == null)
                {
                    missingPostings.Add(new MissingPosting
                    {
                        PostingId = $"MISSING-{bankEvent.EventId}",
                        ExpectedSource = "Bank",
                        ExpectedTarget = "Vault",
                        ExpectedAmount = bankEvent.Amount,
                        ExpectedCurrency = bankEvent.Currency,
                        ExpectedTimestamp = bankEvent.Timestamp,
                        Reason = "Bank event has no matching vault posting",
                        CorrectionSuggestion = $"Create vault posting for bank event {bankEvent.EventId}: " +
                            $"{bankEvent.Amount} {bankEvent.Currency}",
                        RepairStatus = RepairJobStatus.Pending
                    });
                }
            }

            return missingPostings;
        }

        private async Task<BankConnectionDetail?> GetBankConnectionDetailsAsync(string bankCode, CancellationToken ct)
        {
            try
            {
                var response = await _httpClient.GetAsync(
                    $"{_fabricDataEndpoint}/api/v1/banks/{bankCode}", ct);
                
                if (response.IsSuccessStatusCode)
                {
                    var content = await response.Content.ReadAsStringAsync(ct);
                    return System.Text.Json.JsonSerializer.Deserialize<BankConnectionDetail>(content,
                        new System.Text.Json.JsonSerializerOptions { PropertyNameCaseInsensitive = true });
                }
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Error fetching bank connection details for {BankCode}", bankCode);
            }

            return null;
        }
    }
}
