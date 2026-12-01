p = "src/KoreNet.Sovereign/Engines/GenesisGlobalAuditEngine.cs"
s = open(p, encoding="utf-8").read()

# ctor + field
s = s.replace(
    """        public GenesisGlobalAuditEngine(
            ILogger<GenesisGlobalAuditEngine> logger,
            IConstitutionalEngine constitutionalEngine,
            IMonetaryGuardrailEngine guardrailEngine,
            ISovereignExemptionEngine exemptionEngine,
            IAmendmentEngine amendmentEngine)
        {
            _logger = logger;
            _constitutionalEngine = constitutionalEngine;
            _guardrailEngine = guardrailEngine;
            _exemptionEngine = exemptionEngine;
            _amendmentEngine = amendmentEngine;
""",
    """        public GenesisGlobalAuditEngine(
            ILogger<GenesisGlobalAuditEngine> logger,
            IConstitutionalEngine constitutionalEngine,
            IMonetaryGuardrailEngine guardrailEngine,
            ISovereignExemptionEngine exemptionEngine,
            IAmendmentEngine amendmentEngine,
            ISovereignAuditSink? auditSink = null)
        {
            _logger = logger;
            _constitutionalEngine = constitutionalEngine;
            _guardrailEngine = guardrailEngine;
            _exemptionEngine = exemptionEngine;
            _amendmentEngine = amendmentEngine;
            _auditSink = auditSink;
""")

s = s.replace(
    "        private readonly ConcurrentDictionary<string, GenesisAuditResult> _auditHistory;",
    "        private readonly ConcurrentDictionary<string, GenesisAuditResult> _auditHistory;\n        private readonly ISovereignAuditSink? _auditSink;")

# durable write at direct-history sites
s = s.replace(
    "                _auditHistory[auditId] = result;",
    "                _auditHistory[auditId] = result;\n                if (_auditSink != null) await _auditSink.RecordAsync(result, ct);")

# reads prefer the sink
s = s.replace(
    """        public Task<GenesisAuditResult?> GetAuditResultAsync(string auditId, CancellationToken ct = default)
        {
            _auditHistory.TryGetValue(auditId, out var result);
            return Task.FromResult(result);
        }
""",
    """        public async Task<GenesisAuditResult?> GetAuditResultAsync(string auditId, CancellationToken ct = default)
        {
            if (_auditSink != null)
                return await _auditSink.GetAsync(auditId, ct);

            _auditHistory.TryGetValue(auditId, out var result);
            return result;
        }
""")

s = s.replace(
    """        public Task<List<GenesisAuditResult>> GetAuditHistoryAsync(int limit, CancellationToken ct = default)
        {
            var results = _auditHistory.Values
                .OrderByDescending(a => a.StartTime)
                .Take(limit)
                .ToList();
            return Task.FromResult(results);
        }
""",
    """        public async Task<List<GenesisAuditResult>> GetAuditHistoryAsync(int limit, CancellationToken ct = default)
        {
            if (_auditSink != null)
                return await _auditSink.GetHistoryAsync(limit, ct);

            return _auditHistory.Values
                .OrderByDescending(a => a.StartTime)
                .Take(limit)
                .ToList();
        }
""")

# FinalizeAudit / FailAudit -> async, persist via sink
s = s.replace(
    """        private void FinalizeAudit(GenesisAuditResult result)
        {
            result.EndTime = DateTime.UtcNow;
            result.GenesisAnchorHash = ComputeAuditAnchorHash(result.AuditId, result);
            result.QuantumSignature = GenerateQuantumSignature(result.AuditId);
            _auditHistory[result.AuditId] = result;
""",
    """        private async Task FinalizeAuditAsync(GenesisAuditResult result, CancellationToken ct = default)
        {
            result.EndTime = DateTime.UtcNow;
            result.GenesisAnchorHash = ComputeAuditAnchorHash(result.AuditId, result);
            result.QuantumSignature = GenerateQuantumSignature(result.AuditId);
            _auditHistory[result.AuditId] = result;
            if (_auditSink != null) await _auditSink.RecordAsync(result, ct);
""")

s = s.replace(
    """        private GenesisAuditResult FailAudit(GenesisAuditResult result, Exception ex)
        {
            _logger.LogError(ex, "Audit {AuditId} failed", result.AuditId);
            result.OverallPass = false;
            result.EndTime = DateTime.UtcNow;
            result.Errors.Add($"Audit failed: {ex.Message}");
            _auditHistory[result.AuditId] = result;
            return result;
        }
""",
    """        private async Task<GenesisAuditResult> FailAuditAsync(GenesisAuditResult result, Exception ex, CancellationToken ct = default)
        {
            _logger.LogError(ex, "Audit {AuditId} failed", result.AuditId);
            result.OverallPass = false;
            result.EndTime = DateTime.UtcNow;
            result.Errors.Add($"Audit failed: {ex.Message}");
            _auditHistory[result.AuditId] = result;
            if (_auditSink != null) await _auditSink.RecordAsync(result, ct);
            return result;
        }
""")

# update callers of the renamed methods
s = s.replace("FinalizeAudit(result);", "await FinalizeAuditAsync(result, ct);")
s = s.replace("return FailAudit(result, ex);", "return await FailAuditAsync(result, ex, ct);")

open(p, "w", encoding="utf-8").write(s)
print("done")
