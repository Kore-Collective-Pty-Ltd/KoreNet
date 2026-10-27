using System.Security.Cryptography;
using System.Text;
using System.Text.Json;
using Common.Fabric.Audit;
using Common.Fabric.Logging;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;

namespace Sentinel.Persona.Module.Services;

public sealed class SentinelPersonaService : ISentinelPersonaService
{
    private static readonly JsonSerializerOptions _camelCase = new() { PropertyNamingPolicy = JsonNamingPolicy.CamelCase };
    private readonly ILogger<SentinelPersonaService> _logger;
    private readonly IAuditTrail _auditTrail;
    private readonly IStructuredLogger _structuredLogger;
    private readonly IHttpClientFactory _httpClientFactory;
    private readonly string _fabricApiEndpoint;
    private readonly string _lickHmacKey;

    public SentinelPersonaService(
        ILogger<SentinelPersonaService> logger,
        IAuditTrail auditTrail,
        IStructuredLogger structuredLogger,
        IHttpClientFactory httpClientFactory,
        IConfiguration configuration)
    {
        _logger = logger;
        _auditTrail = auditTrail;
        _structuredLogger = structuredLogger;
        _httpClientFactory = httpClientFactory;
        _fabricApiEndpoint = (configuration["Fabric:DataApiEndpoint"]
            ?? Environment.GetEnvironmentVariable("FABRIC_DATA_API_ENDPOINT"))
            ?? throw new InvalidOperationException("FABRIC_DATA_API_ENDPOINT or Fabric:DataApiEndpoint must be configured");
        _lickHmacKey = (configuration["Fabric:LickHmacKey"]
            ?? Environment.GetEnvironmentVariable("KORE_LICK_HMAC_KEY"))
            ?? throw new InvalidOperationException("KORE_LICK_HMAC_KEY or Fabric:LickHmacKey must be configured");
    }

    private string GenerateLickSignature(string body, string timestamp)
    {
        var canonical = body + "\n" + timestamp;
        using var hmac = new HMACSHA256(Encoding.UTF8.GetBytes(_lickHmacKey));
        var hash = hmac.ComputeHash(Encoding.UTF8.GetBytes(canonical));
        return BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant();
    }

    private async Task<JsonElement> FabricPostAsync(string endpoint, object payload, CancellationToken ct = default)
    {
        var client = _httpClientFactory.CreateClient("sentinel-persona");
        var body = JsonSerializer.Serialize(payload, _camelCase);
        var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
        var sig = GenerateLickSignature(body, timestamp);
        using var req = new HttpRequestMessage(HttpMethod.Post, $"{_fabricApiEndpoint}/{endpoint}")
        { Content = new StringContent(body, Encoding.UTF8, "application/json") };
        req.Headers.Add("x-lick-ts", timestamp);
        req.Headers.Add("x-lick-sig", sig);
        req.Headers.Add("x-sentinel-trace", Guid.NewGuid().ToString());
        using var resp = await client.SendAsync(req, ct);
        var content = await resp.Content.ReadAsStringAsync(ct);
        if (!resp.IsSuccessStatusCode)
        {
            _logger.LogError("Sentinel.Persona Fabric POST failed: {Endpoint} {Status} {Error}", endpoint, resp.StatusCode, content);
            throw new InvalidOperationException($"Fabric POST {endpoint} failed: {resp.StatusCode} — {content}");
        }
        return JsonSerializer.Deserialize<JsonElement>(content);
    }

    private async Task<JsonElement> FabricGetAsync(string endpoint, CancellationToken ct = default)
    {
        var client = _httpClientFactory.CreateClient("sentinel-persona");
        var timestamp = DateTimeOffset.UtcNow.ToUnixTimeMilliseconds().ToString();
        var sig = GenerateLickSignature("", timestamp);
        using var req = new HttpRequestMessage(HttpMethod.Get, $"{_fabricApiEndpoint}/{endpoint}");
        req.Headers.Add("x-lick-ts", timestamp);
        req.Headers.Add("x-lick-sig", sig);
        req.Headers.Add("x-sentinel-trace", Guid.NewGuid().ToString());
        using var resp = await client.SendAsync(req, ct);
        var content = await resp.Content.ReadAsStringAsync(ct);
        if (!resp.IsSuccessStatusCode)
        {
            _logger.LogError("Sentinel.Persona Fabric GET failed: {Endpoint} {Status} {Error}", endpoint, resp.StatusCode, content);
            throw new InvalidOperationException($"Fabric GET {endpoint} failed: {resp.StatusCode} — {content}");
        }
        return JsonSerializer.Deserialize<JsonElement>(content);
    }

    public async Task<ServiceResult> ProcessAsync(ServiceRequest request, CancellationToken cancellationToken = default)
    {
        await _structuredLogger.LogAsync("Sentinel.Persona.ProcessAsync", new { request.Operation }, LogLevel.Information);
        var result = await FabricPostAsync("personas/process",
            new { operation = request.Operation, parameters = request.Parameters }, cancellationToken);
        await _auditTrail.LogAsync("Sentinel.Persona.Operation", new { request.Operation, Success = true });
        return new ServiceResult(true, "Operation dispatched to Fabric",
            new Dictionary<string, object> { ["fabricResponse"] = result.ToString()!, ["timestamp"] = DateTime.UtcNow });
    }

    public async Task<ServiceResult> TrainPersonaAsync(string personaName, TrainingRequest request, CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Training persona via Fabric: {PersonaName}, Module: {Module}, All: {All}",
            personaName, request.ModuleName ?? "N/A", request.RunAllModules);
        var result = await FabricPostAsync("personas/train",
            new { personaName, moduleName = request.ModuleName, runAllModules = request.RunAllModules }, cancellationToken);
        await _auditTrail.LogAsync("Sentinel.Persona.TrainingDispatched", new { PersonaName = personaName });
        var success = result.TryGetProperty("success", out var s) && s.GetBoolean();
        var message = result.TryGetProperty("message", out var m) ? m.GetString() ?? "Training dispatched" : "Training dispatched";
        return new ServiceResult(success, message,
            new Dictionary<string, object> { ["personaName"] = personaName, ["fabricResponse"] = result.ToString()!, ["timestamp"] = DateTime.UtcNow });
    }

    public async Task<ServiceResult> TrainAllPersonasAsync(CancellationToken cancellationToken = default)
    {
        _logger.LogInformation("Training all personas via Fabric");
        var result = await FabricPostAsync("personas/train-all", new { }, cancellationToken);
        await _auditTrail.LogAsync("Sentinel.Persona.AllPersonasTrainingDispatched", new { });
        var success = result.TryGetProperty("success", out var s) && s.GetBoolean();
        var message = result.TryGetProperty("message", out var m) ? m.GetString() ?? "All personas training dispatched" : "All personas training dispatched";
        return new ServiceResult(success, message,
            new Dictionary<string, object> { ["fabricResponse"] = result.ToString()!, ["timestamp"] = DateTime.UtcNow });
    }

    public async Task<PersonaStatus> GetPersonaStatusAsync(string personaName, CancellationToken cancellationToken = default)
    {
        var result = await FabricGetAsync($"personas/status/{Uri.EscapeDataString(personaName)}", cancellationToken);
        var status = result.TryGetProperty("status", out var sv) ? sv.GetString() ?? "unknown" : "unknown";
        var completion = result.TryGetProperty("trainingCompletion", out var cv) ? cv.GetInt32() : 0;
        var lastStr = result.TryGetProperty("lastTrainingDate", out var dv) ? dv.GetString() : null;
        var lastTraining = DateTime.TryParse(lastStr, out var dt) ? dt : DateTime.MinValue;
        return new PersonaStatus(personaName, status, completion, lastTraining);
    }

    public Task<HealthCheckResult> GetHealthAsync() =>
        Task.FromResult(new HealthCheckResult(true, "7.7.7", DateTime.UtcNow));

    // ── Persona CRUD ──────────────────────────────────────────────────────────

    public async Task<Persona> CreatePersonaAsync(CreatePersonaRequest request)
    {
        _logger.LogInformation("Creating persona: {FullName}, Type: {Type}", request.FullName, request.PersonaType);
        var result = await FabricPostAsync("personas/create", new { request.FullName, request.PersonaType, request.Email, request.DateOfBirth, request.Nationality, request.Metadata });
        await _auditTrail.LogAsync("PersonaCreated", $"Persona created: {request.FullName}");
        return DeserializePersona(result);
    }

    public async Task<Persona> GetPersonaAsync(string personaId)
    {
        _logger.LogInformation("Getting persona: {PersonaId}", personaId);
        var result = await FabricGetAsync($"personas/{personaId}");
        return DeserializePersona(result);
    }

    public async Task<IEnumerable<Persona>> ListPersonasAsync(PersonaQuery query)
    {
        _logger.LogInformation("Listing personas: Type={Type}, Status={Status}", query.PersonaType, query.Status);
        var result = await FabricPostAsync("personas/list", new { query.PersonaType, query.Status, query.Limit, query.Offset });
        var personas = new List<Persona>();
        if (result.TryGetProperty("personas", out var arr) && arr.ValueKind == JsonValueKind.Array)
            foreach (var p in arr.EnumerateArray()) personas.Add(DeserializePersona(p));
        return personas;
    }

    public async Task<bool> UpdatePersonaAsync(string personaId, PersonaUpdate update)
    {
        _logger.LogInformation("Updating persona: {PersonaId}", personaId);
        await FabricPostAsync($"personas/{personaId}/update", new { update.FullName, update.Email, update.Metadata });
        await _auditTrail.LogAsync("PersonaUpdated", $"Persona {personaId} updated");
        return true;
    }

    public async Task<bool> DeletePersonaAsync(string personaId)
    {
        _logger.LogInformation("Deleting persona: {PersonaId}", personaId);
        await FabricPostAsync($"personas/{personaId}/delete", new { personaId });
        await _auditTrail.LogAsync("PersonaDeleted", $"Persona {personaId} deleted");
        return true;
    }

    public async Task<bool> ActivatePersonaAsync(string personaId)
    {
        _logger.LogInformation("Activating persona: {PersonaId}", personaId);
        await FabricPostAsync($"personas/{personaId}/activate", new { personaId });
        await _auditTrail.LogAsync("PersonaActivated", $"Persona {personaId} activated");
        return true;
    }

    public async Task<bool> DeactivatePersonaAsync(string personaId)
    {
        _logger.LogInformation("Deactivating persona: {PersonaId}", personaId);
        await FabricPostAsync($"personas/{personaId}/deactivate", new { personaId });
        await _auditTrail.LogAsync("PersonaDeactivated", $"Persona {personaId} deactivated");
        return true;
    }

    // ── Identity verification ─────────────────────────────────────────────────

    public async Task<VerificationResult> VerifyIdentityAsync(VerifyIdentityRequest request)
    {
        _logger.LogInformation("Verifying identity for persona: {PersonaId}", request.PersonaId);
        var result = await FabricPostAsync("personas/verify-identity", new { request.PersonaId, request.VerificationType, request.DocumentType, request.DocumentData });
        await _auditTrail.LogAsync("IdentityVerified", $"Identity verification initiated for {request.PersonaId}");
        return new VerificationResult(
            result.GetProperty("verificationId").GetString()!,
            result.TryGetProperty("status", out var st) ? st.GetString()! : "Pending",
            result.TryGetProperty("score", out var sc) ? sc.GetDecimal() : 0m,
            result.TryGetProperty("provider", out var pr) ? pr.GetString()! : "Fabric",
            DateTime.UtcNow);
    }

    public async Task<VerificationStatus> GetVerificationStatusAsync(string verificationId)
    {
        _logger.LogInformation("Getting verification status: {VerificationId}", verificationId);
        var result = await FabricGetAsync($"personas/verifications/{verificationId}/status");
        return new VerificationStatus(
            verificationId,
            result.GetProperty("status").GetString()!,
            result.TryGetProperty("completedAt", out var ca) ? ca.GetDateTime() : (DateTime?)null,
            result.TryGetProperty("failureReason", out var fr) ? fr.GetString() : null);
    }

    public async Task<IEnumerable<VerificationRecord>> GetVerificationHistoryAsync(string personaId)
    {
        _logger.LogInformation("Getting verification history: {PersonaId}", personaId);
        var result = await FabricGetAsync($"personas/{personaId}/verifications");
        var records = new List<VerificationRecord>();
        if (result.TryGetProperty("verifications", out var arr) && arr.ValueKind == JsonValueKind.Array)
            foreach (var v in arr.EnumerateArray())
                records.Add(new VerificationRecord(
                    v.GetProperty("verificationId").GetString()!,
                    v.GetProperty("type").GetString()!,
                    v.GetProperty("status").GetString()!,
                    v.GetProperty("timestamp").GetDateTime(),
                    v.TryGetProperty("provider", out var pr) ? pr.GetString()! : "Fabric"));
        return records;
    }

    public async Task<bool> RequestReVerificationAsync(string personaId, string reason)
    {
        _logger.LogInformation("Requesting re-verification: {PersonaId}", personaId);
        await FabricPostAsync($"personas/{personaId}/reverify", new { personaId, reason });
        await _auditTrail.LogAsync("ReVerificationRequested", $"Re-verification requested for {personaId}: {reason}");
        return true;
    }

    // ── KYC ───────────────────────────────────────────────────────────────────

    public async Task<KYCResult> PerformKYCAsync(KYCRequest request)
    {
        _logger.LogInformation("Performing KYC for persona: {PersonaId}", request.PersonaId);
        var result = await FabricPostAsync("personas/kyc/perform", new { request.PersonaId, request.Level, request.Documents, request.Provider });
        await _auditTrail.LogAsync("KYCPerformed", $"KYC performed for {request.PersonaId}, level: {request.Level}");
        return new KYCResult(
            result.GetProperty("kycId").GetString()!,
            result.TryGetProperty("status", out var st) ? st.GetString()! : "Pending",
            result.TryGetProperty("level", out var lv) ? lv.GetString()! : request.Level,
            result.TryGetProperty("score", out var sc) ? sc.GetDecimal() : 0m,
            DateTime.UtcNow);
    }

    public async Task<KYCStatus> GetKYCStatusAsync(string personaId)
    {
        _logger.LogInformation("Getting KYC status: {PersonaId}", personaId);
        var result = await FabricGetAsync($"personas/{personaId}/kyc/status");
        return new KYCStatus(
            personaId,
            result.GetProperty("status").GetString()!,
            result.TryGetProperty("level", out var lv) ? lv.GetString()! : "Unknown",
            result.TryGetProperty("lastChecked", out var lc) ? lc.GetDateTime() : DateTime.UtcNow,
            result.TryGetProperty("expiresAt", out var ea) ? ea.GetDateTime() : (DateTime?)null);
    }

    // ── AML ───────────────────────────────────────────────────────────────────

    public async Task<AMLScreeningResult> PerformAMLScreeningAsync(string personaId)
    {
        _logger.LogInformation("Performing AML screening: {PersonaId}", personaId);
        var result = await FabricPostAsync("personas/aml/screen", new { personaId });
        await _auditTrail.LogAsync("AMLScreeningPerformed", $"AML screening performed for {personaId}");
        return new AMLScreeningResult(
            result.GetProperty("screeningId").GetString()!,
            personaId,
            result.TryGetProperty("status", out var st) ? st.GetString()! : "Clear",
            result.TryGetProperty("matchCount", out var mc) ? mc.GetInt32() : 0,
            result.TryGetProperty("riskLevel", out var rl) ? rl.GetString()! : "Low",
            DateTime.UtcNow);
    }

    public async Task<IEnumerable<AMLAlert>> GetAMLAlertsAsync(string personaId)
    {
        _logger.LogInformation("Getting AML alerts: {PersonaId}", personaId);
        var result = await FabricGetAsync($"personas/{personaId}/aml/alerts");
        var alerts = new List<AMLAlert>();
        if (result.TryGetProperty("alerts", out var arr) && arr.ValueKind == JsonValueKind.Array)
            foreach (var a in arr.EnumerateArray())
                alerts.Add(new AMLAlert(
                    a.GetProperty("alertId").GetString()!,
                    a.GetProperty("type").GetString()!,
                    a.GetProperty("severity").GetString()!,
                    a.GetProperty("description").GetString()!,
                    a.GetProperty("status").GetString()!,
                    a.GetProperty("timestamp").GetDateTime()));
        return alerts;
    }

    public async Task<bool> ResolveAMLAlertAsync(string alertId, AMLResolution resolution)
    {
        _logger.LogInformation("Resolving AML alert: {AlertId}", alertId);
        await FabricPostAsync("personas/aml/resolve", new { alertId, resolution.Decision, resolution.Notes, resolution.ResolvedBy });
        await _auditTrail.LogAsync("AMLAlertResolved", $"AML alert {alertId} resolved: {resolution.Decision}");
        return true;
    }

    // ── Risk ──────────────────────────────────────────────────────────────────

    public async Task<RiskProfile> GetRiskProfileAsync(string personaId)
    {
        _logger.LogInformation("Getting risk profile: {PersonaId}", personaId);
        var result = await FabricGetAsync($"personas/{personaId}/risk");
        return new RiskProfile(
            personaId,
            result.GetProperty("riskScore").GetDecimal(),
            result.GetProperty("riskLevel").GetString()!,
            result.TryGetProperty("lastAssessed", out var la) ? la.GetDateTime() : DateTime.UtcNow);
    }

    public async Task<RiskProfile> UpdateRiskProfileAsync(string personaId, RiskAssessment assessment)
    {
        _logger.LogInformation("Updating risk profile: {PersonaId}", personaId);
        var result = await FabricPostAsync($"personas/{personaId}/risk/update", new { assessment.RiskScore, assessment.RiskLevel, assessment.Factors, assessment.AssessedBy });
        await _auditTrail.LogAsync("RiskProfileUpdated", $"Risk profile updated for {personaId}: {assessment.RiskLevel}");
        return new RiskProfile(personaId, result.GetProperty("riskScore").GetDecimal(), result.GetProperty("riskLevel").GetString()!, DateTime.UtcNow);
    }

    public async Task<IEnumerable<RiskFactor>> GetRiskFactorsAsync(string personaId)
    {
        _logger.LogInformation("Getting risk factors: {PersonaId}", personaId);
        var result = await FabricGetAsync($"personas/{personaId}/risk/factors");
        var factors = new List<RiskFactor>();
        if (result.TryGetProperty("factors", out var arr) && arr.ValueKind == JsonValueKind.Array)
            foreach (var f in arr.EnumerateArray())
                factors.Add(new RiskFactor(
                    f.GetProperty("factorId").GetString()!,
                    f.GetProperty("type").GetString()!,
                    f.GetProperty("description").GetString()!,
                    f.GetProperty("impact").GetDecimal(),
                    f.TryGetProperty("addedAt", out var aa) ? aa.GetDateTime() : DateTime.UtcNow));
        return factors;
    }

    public async Task<bool> AddRiskFactorAsync(string personaId, RiskFactor factor)
    {
        _logger.LogInformation("Adding risk factor: {PersonaId}, Type: {Type}", personaId, factor.Type);
        await FabricPostAsync($"personas/{personaId}/risk/factors/add", new { factor.Type, factor.Description, factor.Impact });
        await _auditTrail.LogAsync("RiskFactorAdded", $"Risk factor added to {personaId}: {factor.Type}");
        return true;
    }

    public async Task<bool> RemoveRiskFactorAsync(string personaId, string factorId)
    {
        _logger.LogInformation("Removing risk factor: {PersonaId}, FactorId: {FactorId}", personaId, factorId);
        await FabricPostAsync($"personas/{personaId}/risk/factors/remove", new { factorId });
        await _auditTrail.LogAsync("RiskFactorRemoved", $"Risk factor {factorId} removed from {personaId}");
        return true;
    }

    // ── Documents ─────────────────────────────────────────────────────────────

    public async Task<Document> UploadDocumentAsync(string personaId, UploadDocumentRequest request)
    {
        _logger.LogInformation("Uploading document for persona: {PersonaId}, Type: {DocType}", personaId, request.DocumentType);
        var result = await FabricPostAsync($"personas/{personaId}/documents/upload", new { request.DocumentType, request.FileName, request.ContentType, request.DataBase64 });
        await _auditTrail.LogAsync("DocumentUploaded", $"Document uploaded for {personaId}: {request.DocumentType}");
        return DeserializeDocument(result);
    }

    public async Task<Document> GetDocumentAsync(string documentId)
    {
        _logger.LogInformation("Getting document: {DocumentId}", documentId);
        var result = await FabricGetAsync($"personas/documents/{documentId}");
        return DeserializeDocument(result);
    }

    public async Task<IEnumerable<Document>> GetPersonaDocumentsAsync(string personaId)
    {
        _logger.LogInformation("Getting persona documents: {PersonaId}", personaId);
        var result = await FabricGetAsync($"personas/{personaId}/documents");
        var docs = new List<Document>();
        if (result.TryGetProperty("documents", out var arr) && arr.ValueKind == JsonValueKind.Array)
            foreach (var d in arr.EnumerateArray()) docs.Add(DeserializeDocument(d));
        return docs;
    }

    public async Task<bool> VerifyDocumentAsync(string documentId)
    {
        _logger.LogInformation("Verifying document: {DocumentId}", documentId);
        await FabricPostAsync($"personas/documents/{documentId}/verify", new { documentId });
        await _auditTrail.LogAsync("DocumentVerified", $"Document {documentId} verified");
        return true;
    }

    public async Task<bool> RejectDocumentAsync(string documentId, string reason)
    {
        _logger.LogInformation("Rejecting document: {DocumentId}", documentId);
        await FabricPostAsync($"personas/documents/{documentId}/reject", new { documentId, reason });
        await _auditTrail.LogAsync("DocumentRejected", $"Document {documentId} rejected: {reason}");
        return true;
    }

    public async Task<bool> DeleteDocumentAsync(string documentId)
    {
        _logger.LogInformation("Deleting document: {DocumentId}", documentId);
        await FabricPostAsync($"personas/documents/{documentId}/delete", new { documentId });
        await _auditTrail.LogAsync("DocumentDeleted", $"Document {documentId} deleted");
        return true;
    }

    // ── Watchlist ─────────────────────────────────────────────────────────────

    public async Task<bool> AddToWatchlistAsync(string personaId, WatchlistEntry entry)
    {
        _logger.LogInformation("Adding persona to watchlist: {PersonaId}, List: {ListName}", personaId, entry.ListName);
        await FabricPostAsync($"personas/{personaId}/watchlist/add", new { entry.ListName, entry.Reason, entry.ExpiresAt });
        await _auditTrail.LogAsync("WatchlistAdded", $"Persona {personaId} added to watchlist: {entry.ListName}");
        return true;
    }

    public async Task<bool> RemoveFromWatchlistAsync(string personaId, string watchlistId)
    {
        _logger.LogInformation("Removing from watchlist: {PersonaId}, WatchlistId: {WatchlistId}", personaId, watchlistId);
        await FabricPostAsync($"personas/{personaId}/watchlist/remove", new { watchlistId });
        await _auditTrail.LogAsync("WatchlistRemoved", $"Persona {personaId} removed from watchlist {watchlistId}");
        return true;
    }

    public async Task<IEnumerable<WatchlistEntry>> GetWatchlistEntriesAsync(string personaId)
    {
        _logger.LogInformation("Getting watchlist entries: {PersonaId}", personaId);
        var result = await FabricGetAsync($"personas/{personaId}/watchlist");
        var entries = new List<WatchlistEntry>();
        if (result.TryGetProperty("entries", out var arr) && arr.ValueKind == JsonValueKind.Array)
            foreach (var e in arr.EnumerateArray())
                entries.Add(new WatchlistEntry(
                    e.GetProperty("watchlistId").GetString()!,
                    e.GetProperty("listName").GetString()!,
                    e.GetProperty("reason").GetString()!,
                    e.TryGetProperty("addedAt", out var aa) ? aa.GetDateTime() : DateTime.UtcNow,
                    e.TryGetProperty("expiresAt", out var ea) ? ea.GetDateTime() : (DateTime?)null));
        return entries;
    }

    public async Task<WatchlistScreeningResult> ScreenAgainstWatchlistsAsync(string personaId)
    {
        _logger.LogInformation("Screening against watchlists: {PersonaId}", personaId);
        var result = await FabricPostAsync("personas/watchlist/screen", new { personaId });
        await _auditTrail.LogAsync("WatchlistScreening", $"Watchlist screening performed for {personaId}");
        return new WatchlistScreeningResult(
            result.GetProperty("screeningId").GetString()!,
            personaId,
            result.TryGetProperty("matchCount", out var mc) ? mc.GetInt32() : 0,
            result.TryGetProperty("status", out var st) ? st.GetString()! : "Clear",
            DateTime.UtcNow);
    }

    // ── Audit & Compliance ────────────────────────────────────────────────────

    public async Task<IEnumerable<AuditEvent>> GetAuditEventsAsync(string personaId, AuditQuery query)
    {
        _logger.LogInformation("Getting audit events: {PersonaId}", personaId);
        var result = await FabricPostAsync($"personas/{personaId}/audit", new { query.From, query.To, query.EventType, query.Limit });
        var events = new List<AuditEvent>();
        if (result.TryGetProperty("events", out var arr) && arr.ValueKind == JsonValueKind.Array)
            foreach (var e in arr.EnumerateArray())
                events.Add(new AuditEvent(
                    e.GetProperty("eventId").GetString()!,
                    e.GetProperty("eventType").GetString()!,
                    e.GetProperty("description").GetString()!,
                    e.GetProperty("timestamp").GetDateTime(),
                    e.TryGetProperty("performedBy", out var pb) ? pb.GetString()! : "System"));
        return events;
    }

    public async Task<ComplianceReport> GenerateComplianceReportAsync(string personaId)
    {
        _logger.LogInformation("Generating compliance report: {PersonaId}", personaId);
        var result = await FabricPostAsync($"personas/{personaId}/compliance/report", new { personaId });
        return new ComplianceReport(
            result.GetProperty("reportId").GetString()!,
            personaId,
            result.TryGetProperty("kycStatus", out var ks) ? ks.GetString()! : "Unknown",
            result.TryGetProperty("amlStatus", out var ast) ? ast.GetString()! : "Unknown",
            result.TryGetProperty("riskLevel", out var rl) ? rl.GetString()! : "Unknown",
            result.TryGetProperty("issueCount", out var ic) ? ic.GetInt32() : 0,
            DateTime.UtcNow);
    }

    public async Task<IEnumerable<ComplianceIssue>> GetComplianceIssuesAsync(string personaId)
    {
        _logger.LogInformation("Getting compliance issues: {PersonaId}", personaId);
        var result = await FabricGetAsync($"personas/{personaId}/compliance/issues");
        var issues = new List<ComplianceIssue>();
        if (result.TryGetProperty("issues", out var arr) && arr.ValueKind == JsonValueKind.Array)
            foreach (var i in arr.EnumerateArray())
                issues.Add(new ComplianceIssue(
                    i.GetProperty("issueId").GetString()!,
                    i.GetProperty("type").GetString()!,
                    i.GetProperty("severity").GetString()!,
                    i.GetProperty("description").GetString()!,
                    i.GetProperty("status").GetString()!,
                    i.TryGetProperty("detectedAt", out var da) ? da.GetDateTime() : DateTime.UtcNow));
        return issues;
    }

    // ── Private helpers ───────────────────────────────────────────────────────

    private static Persona DeserializePersona(JsonElement el) => new(
        el.GetProperty("personaId").GetString()!,
        el.TryGetProperty("fullName", out var fn) ? fn.GetString()! : "",
        el.TryGetProperty("personaType", out var pt) ? pt.GetString()! : "Individual",
        el.TryGetProperty("email", out var em) ? em.GetString() : null,
        el.TryGetProperty("status", out var st) ? st.GetString()! : "Active",
        el.TryGetProperty("kycLevel", out var kl) ? kl.GetString()! : "None",
        el.TryGetProperty("riskLevel", out var rl) ? rl.GetString()! : "Unknown",
        el.TryGetProperty("createdAt", out var ca) ? ca.GetDateTime() : DateTime.UtcNow);

    private static Document DeserializeDocument(JsonElement el) => new(
        el.GetProperty("documentId").GetString()!,
        el.TryGetProperty("documentType", out var dt) ? dt.GetString()! : "Unknown",
        el.TryGetProperty("fileName", out var fn) ? fn.GetString()! : "",
        el.TryGetProperty("status", out var st) ? st.GetString()! : "Uploaded",
        el.TryGetProperty("uploadedAt", out var ua) ? ua.GetDateTime() : DateTime.UtcNow,
        el.TryGetProperty("verifiedAt", out var va) ? va.GetDateTime() : (DateTime?)null);
}

