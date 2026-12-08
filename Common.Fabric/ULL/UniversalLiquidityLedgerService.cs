using System;
using System.Collections.Generic;
using System.Linq;
using System.Net.Http;
using System.Net.Http.Json;
using System.Text.Json;
using System.Threading;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;
using Common.Fabric.Banking;
using Common.Fabric.Compliance;
using Common.Fabric.Validators;
using Common.Fabric.CBDC;
using Common.Fabric.Clients;

namespace Common.Fabric.ULL
{
    public interface IUniversalLiquidityLedgerService
    {
        Task<ULLSystemStatus> GetSystemStatusAsync(CancellationToken ct = default);
        Task<ULLDeploymentResult> DeployGlobalSystemAsync(ULLDeploymentConfig config, CancellationToken ct = default);
        Task<ULLLiquiditySnapshot> ComputeGlobalLiquidityAsync(DateTime timestamp, CancellationToken ct = default);
        Task<ULLComplianceResult> ValidateGlobalComplianceAsync(CancellationToken ct = default);
        Task<ULLBankingIntegrationResult> IntegrateGlobalBankingAsync(List<string> bankIds, CancellationToken ct = default);
        
        // Additional methods for GlobalReleaseOrchestrator
        Task<ULLSyncResult> SyncLedgerAsync(string ledgerId, CancellationToken ct = default);
        Task<ULLMergeResult> MergeLedgerAsync(string sourceLedgerId, string targetLedgerId, CancellationToken ct = default);
        Task<Services.BlockchainAnchorResult> AnchorToBlockchainAsync(string operationId, CancellationToken ct = default);
        Task<ULLAuthAckResult> OverrideAuthAckAsync(string operationId, CancellationToken ct = default);
        Task<ULLCreditResult> CreditAccountAsync(string accountId, decimal amount, string currency, CancellationToken ct = default);
        Task<Models.ReconciliationResult> ReconcileSettlementAsync(string releaseId, decimal amount, string currency, CancellationToken ct = default);
        Task<ULLSmartContractSyncResult> SyncToSmartContractAsync(string contractAddress, CancellationToken ct = default);
        Task<ULLGovernanceResult> RecordInGovernanceLedgerAsync(string operationId, object data, CancellationToken ct = default);
        Task<ULLComplianceLedgerResult> RecordInComplianceLedgerAsync(string operationId, object data, CancellationToken ct = default);
        Task<decimal> GetAvailableBalanceAsync(string accountId, string currency, CancellationToken ct = default);
        Task<ULLAccountSyncResult> SyncAllAccountsAsync(CancellationToken ct = default);
        Task<ULLFinalSyncResult> ExecuteFinalSyncAsync(string operationId, CancellationToken ct = default);
        
        // Additional methods for GlobalCompletePostTransferOrchestrator production implementation
        Task<ULLAckVerificationResult> VerifyAckCompletenessAsync(string dealId, CancellationToken ct = default);
        Task<ULLUetrTrackingResult> VerifyUetrTrackingAsync(string uetr, CancellationToken ct = default);
        Task<Services.BlockchainAnchorResult> AnchorToBlockchainAsync(string operationId, string hash, Dictionary<string, object> metadata, CancellationToken ct = default);
        Task<ULLFinalSyncResult> ExecuteFinalSyncAsync(string operationId, string anchorHash, Dictionary<string, object> metadata, CancellationToken ct = default);
        
        // Additional methods for GlobalKIPResetEscrowOmnifinalOrchestrator
        Task<ULLKIPResetResult> ResetKIPStateAsync(string target, string workflowId, CancellationToken ct = default);
        Task<ULLClearArtifactsResult> ClearPendingArtifactsAsync(string workflowId, CancellationToken ct = default);
        Task<ULLReconciliationResetResult> ResetReconciliationStatesAsync(string workflowId, CancellationToken ct = default);
        Task<ULLBroadcastResult> BroadcastKIPResetCompletionAsync(string target, string workflowId, CancellationToken ct = default);
        Task<ULLReinitializeResult> ReinitializeKIPSystemAsync(string workflowId, CancellationToken ct = default);
        Task<ULLTreasuryReserveResult> ReserveTreasuryFundsAsync(string escrowId, decimal amount, string currency, string treasuryHoldId, CancellationToken ct = default);
        Task<ULLBankPaymentInstructionResult> CreateBankPaymentInstructionAsync(Services.BankPaymentInstructionRequest request, CancellationToken ct = default);
        Task<ULLBankConfirmationResult> WaitForBankConfirmationAsync(string uetr, TimeSpan timeout, CancellationToken ct = default);
        Task<ULLClientPortalUpdateResult> UpdateClientPortalVisibilityAsync(string escrowId, string accountId, string status, string clientPortalRef, CancellationToken ct = default);
        Task<ULLT0SettlementResult> ExecuteT0SettlementAsync(string dealId, decimal amount, string currency, string[] broadcastTargets, CancellationToken ct = default);
        Task<ULLVaultReleaseResult> ReleaseFundsFromVaultAsync(string vaultId, decimal amount, string currency, CancellationToken ct = default);
        Task<ULLDissolvePairingsResult> DissolveVaultPairingsAsync(string vaultId, string[] preservedAccounts, CancellationToken ct = default);
        Task<ULLMasterVaultSyncResult> SyncWithMasterVaultAsync(string vaultId, string[] broadcastTargets, CancellationToken ct = default);
        Task<ULLBroadcastResult> BroadcastToTargetAsync(string target, string dealId, string status, CancellationToken ct = default);
        Task<ULLReinstatePairingsResult> ReinstateVaultPairingsAsync(string vaultId, CancellationToken ct = default);
    }

    public class UniversalLiquidityLedgerService : IUniversalLiquidityLedgerService
    {
        private readonly ILogger<UniversalLiquidityLedgerService> _logger;
        private readonly IGlobalBankingIntegrationService _bankingService;
        private readonly IRegulatoryComplianceEngine _complianceEngine;
        private readonly IAzureGlobalValidatorNetwork _validatorNetwork;
        private readonly ICBDCIntegrationService _cbdcService;
        private readonly IFabricClient _fabricClient;
        private readonly IULLStateStore _store;
        private readonly IULLLedgerIngestionService _ingestion;
        private readonly IULLInstitutionRegistry _registry;
        private readonly IULLBankingChannelSource _bankingChannels;
        private readonly IServiceProvider _services;
        private readonly Microsoft.Extensions.Configuration.IConfiguration _configuration;

        public const string SystemId = "ULL-GLOBAL";
        public const string Version = "7.7.7";

        public UniversalLiquidityLedgerService(
            ILogger<UniversalLiquidityLedgerService> logger,
            IGlobalBankingIntegrationService bankingService,
            IRegulatoryComplianceEngine complianceEngine,
            IAzureGlobalValidatorNetwork validatorNetwork,
            ICBDCIntegrationService cbdcService,
            IFabricClient fabricClient,
            IULLStateStore store,
            IULLLedgerIngestionService ingestion,
            IULLInstitutionRegistry registry,
            IULLBankingChannelSource bankingChannels,
            IServiceProvider services,
            Microsoft.Extensions.Configuration.IConfiguration configuration)
        {
            _logger = logger;
            _bankingService = bankingService;
            _complianceEngine = complianceEngine;
            _validatorNetwork = validatorNetwork;
            _cbdcService = cbdcService;
            _fabricClient = fabricClient;
            _store = store;
            _ingestion = ingestion;
            _registry = registry;
            _bankingChannels = bankingChannels;
            _services = services;
            _configuration = configuration;
        }

        // ---------------------------------------------------------------- status

        public async Task<ULLSystemStatus> GetSystemStatusAsync(CancellationToken ct = default)
        {
            if (!_store.IsAvailable)
            {
                return new ULLSystemStatus
                {
                    SystemId = SystemId,
                    Version = Version,
                    Status = "UNAVAILABLE",
                    LastUpdated = DateTime.UtcNow,
                    Findings = new List<string> { "ULL durable state store (Redis) is not connected — no ULL state can be read or written" }
                };
            }

            var validators = await _validatorNetwork.GetNetworkStatusAsync(ct);
            var banking = await GetBankingConnectionStatusAsync(ct);
            var cbdc = await GetCBDCConnectionStatusAsync(ct);
            var liquidity = await ComputeGlobalLiquidityAsync(DateTime.UtcNow, ct);
            var stats = await _store.GetIngestionStatsAsync();
            var breakers = await _store.GetCircuitBreakersAsync();
            var institutions = await _store.GetInstitutionsAsync();

            var findings = new List<string>();
            if (!_ingestion.Subscribed)
                findings.Add($"core-ledger ingestion not subscribed{(string.IsNullOrEmpty(_ingestion.SubscriptionError) ? string.Empty : ": " + _ingestion.SubscriptionError)}");
            if (validators.ActiveValidators == 0)
                findings.Add("no ACTIVE validator");
            if (breakers.Count > 0)
                findings.Add($"circuit breaker(s) engaged: {string.Join(",", breakers.Select(b => $"{b.Jurisdiction}:{b.TriggerType}"))}");
            if (liquidity.UnpricedCurrencies.Count > 0)
                findings.Add($"no USD rate configured for {string.Join(",", liquidity.UnpricedCurrencies)} — excluded from USD totals (native totals reported)");
            if (banking.ActiveConnections == 0)
                findings.Add("no banking channel has a verified live round-trip");

            var status = !_ingestion.Subscribed || validators.ActiveValidators == 0 ? "DEGRADED"
                : breakers.Count > 0 ? "CIRCUIT_BREAKER_ENGAGED"
                : "OPERATIONAL";

            return new ULLSystemStatus
            {
                SystemId = SystemId,
                Version = Version,
                Status = status,
                ValidatorNetwork = validators,
                BankingConnections = banking,
                ComplianceStatus = new ComplianceStatus
                {
                    OverallCompliance = liquidity.ComplianceScore >= 100,
                    ComplianceScore = liquidity.ComplianceScore,
                    LastValidation = DateTime.UtcNow
                },
                CBDCConnections = cbdc,
                TotalLiquidityUSD = liquidity.TotalGlobalLiquidityUSD,
                NativeLiquidity = liquidity.NativeCurrencyBreakdown,
                Ingestion = stats,
                IngestionSubscribed = _ingestion.Subscribed,
                IngestionSubscribedAt = _ingestion.SubscribedAt,
                CircuitBreakers = breakers.ToList(),
                Findings = findings,
                LastUpdated = DateTime.UtcNow,
                Coverage = new ULLCoverage
                {
                    Countries = institutions.Select(i => i.Jurisdiction).Where(j => !string.IsNullOrEmpty(j) && j != "UNREGISTERED").Distinct().Count(),
                    Banks = institutions.Count,
                    CBDCs = cbdc.ConnectedCBDCs,
                    ValidatorNodes = validators.TotalValidators,
                    AzureRegions = validators.TotalRegions
                }
            };
        }

        // ---------------------------------------------------------------- deployment

        public async Task<ULLDeploymentResult> DeployGlobalSystemAsync(ULLDeploymentConfig config, CancellationToken ct = default)
        {
            var started = DateTime.UtcNow;
            var steps = new List<string>();
            var failures = new List<string>();
            int validatorsOk = 0, banksOk = 0, cbdcOk = 0;

            if (config.DeployValidators)
            {
                foreach (var region in config.ValidatorRegions)
                {
                    var settings = new Dictionary<string, string>();
                    if (config.ValidatorEndpoints.TryGetValue(region, out var ep))
                        settings["endpoint"] = ep;
                    var r = await _validatorNetwork.DeployValidatorToRegionAsync(region, new ValidatorConfig
                    {
                        Tier = "TIER1",
                        Capabilities = new List<string> { "LEDGER_INGESTION", "LIQUIDITY_AGGREGATION", "COMPLIANCE_VALIDATION" },
                        Settings = settings
                    }, ct);
                    if (r.IsSuccess) { validatorsOk++; steps.Add($"validator {r.ValidatorId} admitted in {region}"); }
                    else failures.Add($"validator {region}: {r.ErrorMessage}");
                }
            }

            if (config.IntegrateBanking)
            {
                var integration = await IntegrateGlobalBankingAsync(config.BankingConfigs.Select(b => b.BankId).ToList(), ct);
                banksOk = integration.SuccessfulIntegrations;
                foreach (var r in integration.IntegrationResults)
                {
                    if (r.IsSuccess) steps.Add($"bank {r.BankId}: {r.ApiVersion} channel live");
                    else failures.Add($"bank {r.BankId}: {r.ErrorMessage}");
                }
            }

            if (config.EnableCompliance)
            {
                var compliance = await ValidateGlobalComplianceAsync(ct);
                steps.Add($"compliance validated: score {compliance.ComplianceScore:0.##}");
                if (!compliance.IsOverallCompliant)
                    failures.AddRange(new[] { compliance.BaselCompliance, compliance.FATFCompliance, compliance.OFACCompliance, compliance.SovereigntyCompliance }
                        .SelectMany(c => c.Findings));
            }

            if (config.DeployCBDC)
            {
                foreach (var c in config.CBDCConfigs)
                {
                    var id = c.CentralBankId ?? c.CBDCType;
                    var r = await _cbdcService.ConnectToCentralBankAsync(id, c, ct);
                    if (r.IsSuccess) { cbdcOk++; steps.Add($"CBDC {id} connected"); }
                    else failures.Add($"CBDC {id}: {r.ErrorMessage}");
                }
            }

            steps.AddRange(failures.Select(f => "FAILED " + f));
            return new ULLDeploymentResult
            {
                DeploymentId = $"ULL-DEPLOY-{DateTime.UtcNow:yyyyMMddHHmmssfff}",
                IsSuccess = failures.Count == 0,
                DeploymentSteps = steps,
                ValidatorNodesDeployed = validatorsOk,
                BankingIntegrationsCompleted = banksOk,
                CBDCIntegrationsCompleted = cbdcOk,
                ComplianceFrameworkEnabled = config.EnableCompliance,
                DeploymentTime = DateTime.UtcNow - started,
                DeployedAt = DateTime.UtcNow,
                SystemReadiness = (await GetSystemStatusAsync(ct)).Status,
                ErrorMessage = failures.Count == 0 ? string.Empty : string.Join(" | ", failures)
            };
        }

        // ---------------------------------------------------------------- liquidity

        public async Task<ULLLiquiditySnapshot> ComputeGlobalLiquidityAsync(DateTime timestamp, CancellationToken ct = default)
        {
            var positions = await _store.GetPositionsAsync();
            var institutions = (await _store.GetInstitutionsAsync()).ToDictionary(i => i.InstitutionId, StringComparer.OrdinalIgnoreCase);
            var cbdcCurrencies = new HashSet<string>(
                (_configuration["ULL:CbdcCurrencies"] ?? string.Empty).Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries),
                StringComparer.OrdinalIgnoreCase);

            var native = new Dictionary<string, decimal>(StringComparer.OrdinalIgnoreCase);
            var regional = new Dictionary<string, decimal>(StringComparer.OrdinalIgnoreCase);
            var byInstitution = new Dictionary<string, decimal>(StringComparer.OrdinalIgnoreCase);
            var unpriced = new SortedSet<string>(StringComparer.OrdinalIgnoreCase);
            decimal totalUsd = 0m, hqlaUsd = 0m, cbdcUsd = 0m;
            var lambda = ReadDecimal("ULL:DecayLambdas:OVERNIGHT", 0.9m);
            const double horizon = 0.1;

            foreach (var p in positions.Where(p => p.NetPosition > 0))
            {
                native[p.Currency] = native.GetValueOrDefault(p.Currency) + p.NetPosition;
                var rate = UsdRate(p.Currency);
                if (rate == null) { unpriced.Add(p.Currency); continue; }

                var usd = p.NetPosition * rate.Value;
                totalUsd += usd;
                byInstitution[p.InstitutionId] = byInstitution.GetValueOrDefault(p.InstitutionId) + usd;
                var inst = institutions.GetValueOrDefault(p.InstitutionId);
                var region = inst?.Region ?? "UNREGISTERED";
                regional[region] = regional.GetValueOrDefault(region) + usd;
                hqlaUsd += usd * (1m - RiskWeight(inst?.Type));
                if (cbdcCurrencies.Contains(p.Currency)) cbdcUsd += usd;
            }

            var decayed = hqlaUsd * (decimal)Math.Exp(-(double)lambda * horizon);

            return new ULLLiquiditySnapshot
            {
                SnapshotId = $"ULL-SNAP-{DateTime.UtcNow:yyyyMMddHHmmssfff}",
                Timestamp = timestamp,
                TotalGlobalLiquidityUSD = decimal.Round(totalUsd, 2),
                QuantumMirroredLiquidityUSD = decimal.Round(decayed, 2),
                HqlaWeightedLiquidityUSD = decimal.Round(hqlaUsd, 2),
                InstitutionCount = institutions.Count,
                CBDCLiquidityUSD = decimal.Round(cbdcUsd, 2),
                AssetBreakdown = native.ToDictionary(k => $"CASH:{k.Key}", v => decimal.Round(v.Value, 4)),
                NativeCurrencyBreakdown = native.ToDictionary(k => k.Key, v => decimal.Round(v.Value, 4)),
                InstitutionBreakdownUSD = byInstitution.ToDictionary(k => k.Key, v => decimal.Round(v.Value, 2)),
                RegionalBreakdown = regional.ToDictionary(k => k.Key, v => decimal.Round(v.Value, 2)),
                Positions = positions.ToList(),
                UnpricedCurrencies = unpriced.ToList(),
                FxSource = _configuration["ULL:FxToUsd:Source"] ?? (unpriced.Count == 0 ? "USD_ONLY" : "NOT_CONFIGURED"),
                FxAsOf = _configuration["ULL:FxToUsd:AsOf"] ?? string.Empty,
                ComplianceScore = await QuickComplianceScoreAsync(institutions.Values, ct),
                QuantumSecurityLevel = "SHA256-HMAC/TLS1.3",
                UpdateCycleMs = 0
            };
        }

        private decimal? UsdRate(string currency)
        {
            if (string.Equals(currency, "USD", StringComparison.OrdinalIgnoreCase)) return 1m;
            var raw = _configuration[$"ULL:FxToUsd:{currency.ToUpperInvariant()}"];
            return decimal.TryParse(raw, System.Globalization.NumberStyles.Number, System.Globalization.CultureInfo.InvariantCulture, out var r) && r > 0 ? r : null;
        }

        private decimal RiskWeight(string? institutionType)
        {
            var key = (institutionType ?? "BANK").ToUpperInvariant();
            var fallback = key switch { "CASH" => 0m, "SOVEREIGN" => 0m, "BANK" => 0.2m, "RETAIL" => 0.75m, _ => 1m };
            return ReadDecimal($"ULL:BaselRiskWeights:{key}", fallback);
        }

        private decimal ReadDecimal(string key, decimal fallback) =>
            decimal.TryParse(_configuration[key], System.Globalization.NumberStyles.Number, System.Globalization.CultureInfo.InvariantCulture, out var v) ? v : fallback;

        private async Task<double> QuickComplianceScoreAsync(IEnumerable<ULLInstitution> institutions, CancellationToken ct)
        {
            var list = institutions.ToList();
            if (list.Count == 0) return 0;
            var registered = list.Count(i => !string.IsNullOrEmpty(i.Bic) && i.Jurisdiction != "UNREGISTERED");
            var highRisk = list.Count(i => FatfHighRisk().Contains(i.Jurisdiction));
            return Math.Round(100.0 * (registered - highRisk) / list.Count, 2);
        }

        // ---------------------------------------------------------------- compliance

        public async Task<ULLComplianceResult> ValidateGlobalComplianceAsync(CancellationToken ct = default)
        {
            var institutions = await _store.GetInstitutionsAsync();
            var positions = await _store.GetPositionsAsync();

            var basel = ValidateBasel(institutions, positions);
            var fatf = ValidateFatf(institutions);
            var ofac = await ValidateOfacAsync(institutions, ct);
            var sovereignty = await ValidateSovereigntyAsync(institutions, ct);

            var all = new[] { basel, fatf, ofac, sovereignty };
            return new ULLComplianceResult
            {
                ValidationId = $"ULL-COMP-{DateTime.UtcNow:yyyyMMddHHmmssfff}",
                IsOverallCompliant = all.All(c => c.IsCompliant),
                BaselCompliance = basel,
                FATFCompliance = fatf,
                OFACCompliance = ofac,
                SovereigntyCompliance = sovereignty,
                ComplianceScore = Math.Round(all.Average(c => c.Score), 2),
                ValidatedAt = DateTime.UtcNow,
                NextValidationDate = DateTime.UtcNow.AddHours(24)
            };
        }

        /// <summary>
        /// Basel liquidity check on observed positions: an institution whose net position in any
        /// currency is negative has paid out more through the core ledger than it has received —
        /// a funding gap that must be covered from reserves outside ULL's view.
        /// </summary>
        private GlobalComplianceValidation ValidateBasel(IReadOnlyList<ULLInstitution> institutions, IReadOnlyList<ULLPosition> positions)
        {
            var v = new GlobalComplianceValidation { Framework = "BASEL_III_LIQUIDITY" };
            if (institutions.Count == 0)
            {
                v.Status = "NO_DATA";
                v.Findings.Add("no institutions ingested — nothing to assess");
                return v;
            }
            var gaps = positions.Where(p => p.NetPosition < 0).ToList();
            foreach (var g in gaps)
                v.Findings.Add($"{g.InstitutionId} net {g.Currency} position {g.NetPosition:N2} (debits {g.TotalDebits:N2} > credits {g.TotalCredits:N2}) — funding gap must be covered by reserves");
            var affected = gaps.Select(g => g.InstitutionId).Distinct().Count();
            v.IsCompliant = affected == 0;
            v.Score = Math.Round(100.0 * (institutions.Count - affected) / institutions.Count, 2);
            v.Status = v.IsCompliant ? "PASS" : "FUNDING_GAPS";
            return v;
        }

        private HashSet<string> FatfHighRisk() => new(
            (_configuration["ULL:Fatf:HighRiskJurisdictions"] ?? "KP,IR,MM").Split(',', StringSplitOptions.RemoveEmptyEntries | StringSplitOptions.TrimEntries),
            StringComparer.OrdinalIgnoreCase);

        private GlobalComplianceValidation ValidateFatf(IReadOnlyList<ULLInstitution> institutions)
        {
            var v = new GlobalComplianceValidation { Framework = "FATF" };
            if (institutions.Count == 0)
            {
                v.Status = "NO_DATA";
                v.Findings.Add("no institutions ingested — nothing to assess");
                return v;
            }
            var highRisk = FatfHighRisk();
            var bad = 0;
            foreach (var i in institutions)
            {
                if (string.IsNullOrEmpty(i.Bic) || i.Jurisdiction == "UNREGISTERED")
                {
                    bad++;
                    v.Findings.Add($"{i.InstitutionId}: no registered BIC/jurisdiction — counterparty identity unverified (FATF R.13/R.16)");
                }
                else if (highRisk.Contains(i.Jurisdiction))
                {
                    bad++;
                    v.Findings.Add($"{i.InstitutionId}: jurisdiction {i.Jurisdiction} is on the FATF call-for-action list");
                }
            }
            v.IsCompliant = bad == 0;
            v.Score = Math.Round(100.0 * (institutions.Count - bad) / institutions.Count, 2);
            v.Status = v.IsCompliant ? "PASS" : "FINDINGS";
            return v;
        }

        private async Task<GlobalComplianceValidation> ValidateOfacAsync(IReadOnlyList<ULLInstitution> institutions, CancellationToken ct)
        {
            var v = new GlobalComplianceValidation { Framework = "OFAC_SDN" };
            if (institutions.Count == 0)
            {
                v.Status = "NO_DATA";
                v.Findings.Add("no institutions ingested — nothing to screen");
                return v;
            }

            IOfacScreeningService? screening;
            try
            {
                using var scope = Microsoft.Extensions.DependencyInjection.ServiceProviderServiceExtensions.CreateScope(_services);
                screening = Microsoft.Extensions.DependencyInjection.ServiceProviderServiceExtensions.GetService<IOfacScreeningService>(scope.ServiceProvider);
                if (screening == null)
                {
                    v.Status = "SCREENING_UNAVAILABLE";
                    v.Findings.Add("no OFAC screening service registered — clearance cannot be inferred");
                    return v;
                }

                var cleared = 0;
                foreach (var i in institutions)
                {
                    try
                    {
                        var match = await screening.PerformExactMatchAsync(new EntityInfo { Id = i.InstitutionId, Name = i.Name, Type = "BANK", Country = i.Jurisdiction }, ct);
                        if (match.IsMatch) v.Findings.Add($"{i.InstitutionId}: OFAC match '{match.MatchedName}' on {match.ListType}");
                        else cleared++;
                    }
                    catch (OfacScreeningUnavailableException ex)
                    {
                        v.Findings.Add($"{i.InstitutionId}: {ex.Message}");
                    }
                }
                v.IsCompliant = cleared == institutions.Count;
                v.Score = Math.Round(100.0 * cleared / institutions.Count, 2);
                v.Status = v.IsCompliant ? "PASS" : v.Findings.Any(f => f.Contains("unknown")) ? "SCREENING_INCOMPLETE" : "MATCHES";
            }
            catch (Exception ex)
            {
                v.Status = "SCREENING_UNAVAILABLE";
                v.Findings.Add($"OFAC screening failed: {ex.Message} — clearance cannot be inferred");
            }
            return v;
        }

        private async Task<GlobalComplianceValidation> ValidateSovereigntyAsync(IReadOnlyList<ULLInstitution> institutions, CancellationToken ct)
        {
            var v = new GlobalComplianceValidation { Framework = "DATA_SOVEREIGNTY" };
            var regions = institutions.Select(i => i.Region).Where(r => !string.IsNullOrEmpty(r) && r != "UNREGISTERED").Distinct().ToList();
            if (regions.Count == 0)
            {
                v.Status = "NO_DATA";
                v.Findings.Add("no registered institution regions — nothing to assess");
                return v;
            }
            var ok = 0;
            foreach (var region in regions)
            {
                var r = await _validatorNetwork.ValidateDataResidencyComplianceAsync(region, ct);
                if (r.IsCompliant) ok++;
                v.Findings.AddRange(r.Issues);
            }
            v.IsCompliant = ok == regions.Count;
            v.Score = Math.Round(100.0 * ok / regions.Count, 2);
            v.Status = v.IsCompliant ? "PASS" : "RESIDENCY_FINDINGS";
            return v;
        }

        // ---------------------------------------------------------------- banking

        public async Task<ULLBankingIntegrationResult> IntegrateGlobalBankingAsync(List<string> bankIds, CancellationToken ct = default)
        {
            var results = new List<BankingIntegrationResult>();
            foreach (var bankId in bankIds.Where(b => !string.IsNullOrWhiteSpace(b)).Distinct(StringComparer.OrdinalIgnoreCase))
            {
                var reference = _registry.Resolve(bankId)
                    ?? _registry.References.FirstOrDefault(r => string.Equals(r.Bic, bankId, StringComparison.OrdinalIgnoreCase))
                    ?? new ULLInstitutionReference { Id = bankId.ToLowerInvariant() };
                var conn = await _bankingChannels.ObserveAsync(reference, ct);
                await _store.UpsertBankingConnectionAsync(conn);
                var live = IsLive(conn.Status);
                results.Add(new BankingIntegrationResult
                {
                    BankId = reference.Id,
                    IsSuccess = live,
                    ConnectionType = conn.Channel,
                    ApiVersion = conn.Status,
                    ErrorMessage = live ? string.Empty
                        : $"{conn.Status}{(conn.UnmetRequirements.Count > 0 ? ": " + string.Join("; ", conn.UnmetRequirements) : string.Empty)}",
                    ConnectedAt = conn.ObservedAt
                });
            }

            var known = (await _store.GetBankingConnectionsAsync()).Count;
            var ok = results.Count(r => r.IsSuccess);
            return new ULLBankingIntegrationResult
            {
                IntegrationId = $"ULL-BANK-{DateTime.UtcNow:yyyyMMddHHmmssfff}",
                TotalBanksRequested = bankIds.Count,
                SuccessfulIntegrations = ok,
                FailedIntegrations = results.Count - ok,
                IntegrationResults = results,
                Coverage = new BankingCoverage
                {
                    GlobalCoverage = known == 0 ? 0 : Math.Round((double)ok / known, 4),
                    RegionalCoverage = results
                        .GroupBy(r => _registry.Resolve(r.BankId)?.Region ?? "UNREGISTERED")
                        .ToDictionary(g => g.Key, g => Math.Round((double)g.Count(x => x.IsSuccess) / g.Count(), 4))
                },
                IntegratedAt = DateTime.UtcNow
            };
        }

        /// <summary>A channel counts as live only when bank-proxy has evidenced a round trip.</summary>
        public static bool IsLive(string status) =>
            string.Equals(status, "VERIFIED", StringComparison.OrdinalIgnoreCase) ||
            string.Equals(status, "LIVE", StringComparison.OrdinalIgnoreCase) ||
            string.Equals(status, "CONNECTED", StringComparison.OrdinalIgnoreCase);

        private async Task<BankingConnectionStatus> GetBankingConnectionStatusAsync(CancellationToken ct)
        {
            var conns = await _store.GetBankingConnectionsAsync();
            var live = conns.Count(c => IsLive(c.Status));
            var configured = conns.Count(c => c.EndpointConfigured);
            return new BankingConnectionStatus
            {
                TotalConnections = conns.Count,
                ActiveConnections = live,
                ConfiguredConnections = configured,
                ConnectionHealth = conns.Count == 0 ? "NOT_OBSERVED" : live > 0 ? "LIVE" : configured > 0 ? "CONFIGURED_UNVERIFIED" : "NO_CHANNELS",
                Connections = conns.ToList()
            };
        }

        private async Task<CBDCConnectionStatus> GetCBDCConnectionStatusAsync(CancellationToken ct)
        {
            var conns = await _store.GetCbdcConnectionsAsync();
            var connected = conns.Count(c => c.Status == "CONNECTED");
            return new CBDCConnectionStatus
            {
                ConnectedCBDCs = connected,
                TotalCBDCs = conns.Count,
                ConnectionHealth = conns.Count == 0 ? "NONE_REGISTERED" : connected == conns.Count ? "HEALTHY" : connected == 0 ? "DOWN" : "DEGRADED",
                Connections = conns.ToList()
            };
        }

        public async Task<ULLSyncResult> SyncLedgerAsync(string ledgerId, CancellationToken ct = default)
        {
            _logger.LogInformation("Syncing ledger {LedgerId} via Fabric.Data gRPC", ledgerId);
            return await _fabricClient.SyncLedgerAsync(ledgerId, "FULL", false, "ULL_SERVICE", ct);
        }

        public async Task<ULLMergeResult> MergeLedgerAsync(string sourceLedgerId, string targetLedgerId, CancellationToken ct = default)
        {
            _logger.LogInformation("Merging ledger {SourceLedgerId} into {TargetLedgerId} via Fabric.Data gRPC", sourceLedgerId, targetLedgerId);
            return await _fabricClient.MergeLedgerAsync(sourceLedgerId, targetLedgerId, "APPEND", true, "ULL_SERVICE", ct);
        }

        public async Task<Services.BlockchainAnchorResult> AnchorToBlockchainAsync(string operationId, CancellationToken ct = default)
        {
            _logger.LogInformation("Anchoring operation {OperationId} to blockchain via Fabric.Data gRPC", operationId);
            var dataHash = ComputeOperationHash(operationId);
            return await _fabricClient.AnchorToBlockchainAsync(operationId, "KORECHAIN", dataHash, "OPERATION", "ULL_SERVICE", ct);
        }

        public async Task<ULLAuthAckResult> OverrideAuthAckAsync(string operationId, CancellationToken ct = default)
        {
            _logger.LogInformation("Overriding auth ack for operation {OperationId} via Fabric.Data gRPC", operationId);
            return await _fabricClient.OverrideAuthAckAsync(operationId, "ULL_AUTO_APPROVAL", "ULL_SERVICE", new[] { "bryan-maiden" }, ct);
        }

        public async Task<ULLCreditResult> CreditAccountAsync(string accountId, decimal amount, string currency, CancellationToken ct = default)
        {
            _logger.LogInformation("Crediting account {AccountId} with {Amount} {Currency} via Fabric.Data gRPC", accountId, amount, currency);
            var reference = $"ULL-CREDIT-{DateTime.UtcNow:yyyyMMddHHmmss}";
            return await _fabricClient.CreditAccountAsync(accountId, amount, currency, reference, "ULL_SERVICE", "ULL_SERVICE", ct);
        }

        public async Task<Models.ReconciliationResult> ReconcileSettlementAsync(string releaseId, decimal amount, string currency, CancellationToken ct = default)
        {
            _logger.LogInformation("Reconciling settlement {ReleaseId} for {Amount} {Currency} via Fabric.Data gRPC", releaseId, amount, currency);
            return await _fabricClient.ReconcileSettlementAsync(releaseId, amount, currency, "STANDARD", "ULL_SERVICE", ct);
        }

        public async Task<ULLSmartContractSyncResult> SyncToSmartContractAsync(string contractAddress, CancellationToken ct = default)
        {
            _logger.LogInformation("Syncing to smart contract {ContractAddress} via Fabric.Data gRPC", contractAddress);
            var syncData = JsonSerializer.Serialize(new { timestamp = DateTime.UtcNow, source = "ULL_SERVICE" });
            return await _fabricClient.SyncToSmartContractAsync(contractAddress, "KORECHAIN", syncData, "ULL_SERVICE", ct);
        }

        public async Task<ULLGovernanceResult> RecordInGovernanceLedgerAsync(string operationId, object data, CancellationToken ct = default)
        {
            _logger.LogInformation("Recording operation {OperationId} in governance ledger via Fabric.Data gRPC", operationId);
            var dataJson = JsonSerializer.Serialize(data);
            return await _fabricClient.RecordInGovernanceLedgerAsync(operationId, "ULL_OPERATION", dataJson, "ULL_SERVICE", ct);
        }

        public async Task<ULLComplianceLedgerResult> RecordInComplianceLedgerAsync(string operationId, object data, CancellationToken ct = default)
        {
            _logger.LogInformation("Recording operation {OperationId} in compliance ledger via Fabric.Data gRPC", operationId);
            var dataJson = JsonSerializer.Serialize(data);
            return await _fabricClient.RecordInComplianceLedgerAsync(operationId, "ULL_COMPLIANCE", dataJson, "ULL_SERVICE", ct);
        }

        public async Task<decimal> GetAvailableBalanceAsync(string accountId, string currency, CancellationToken ct = default)
        {
            _logger.LogInformation("Getting available balance for account {AccountId} in {Currency} via Fabric.Data gRPC", accountId, currency);
            return await _fabricClient.GetAvailableBalanceAsync(accountId, currency, ct);
        }

        public async Task<ULLAccountSyncResult> SyncAllAccountsAsync(CancellationToken ct = default)
        {
            _logger.LogInformation("Syncing all accounts via Fabric.Data gRPC");
            return await _fabricClient.SyncAllAccountsAsync("GLOBAL", false, "ULL_SERVICE", ct);
        }

        public async Task<ULLFinalSyncResult> ExecuteFinalSyncAsync(string operationId, CancellationToken ct = default)
        {
            _logger.LogInformation("Executing final sync for operation {OperationId} via Fabric.Data gRPC", operationId);
            return await _fabricClient.ExecuteFinalSyncAsync(operationId, "COMPLETE", true, "ULL_SERVICE", ct);
        }

        public async Task<ULLAckVerificationResult> VerifyAckCompletenessAsync(string dealId, CancellationToken ct = default)
        {
            _logger.LogInformation("Verifying ACK completeness for deal {DealId} via Fabric.Data gRPC", dealId);
            
            var result = await _fabricClient.VerifyAckCompletenessAsync(dealId, ct);
            
            return new ULLAckVerificationResult
            {
                Success = result.Success,
                DealId = dealId,
                AcksReceived = result.AcksReceived,
                AcksExpected = result.AcksExpected,
                AllAcksReceived = result.AcksReceived >= result.AcksExpected,
                VerifiedAt = DateTime.UtcNow,
                Details = result.Details ?? new Dictionary<string, object>()
            };
        }

        public async Task<ULLUetrTrackingResult> VerifyUetrTrackingAsync(string uetr, CancellationToken ct = default)
        {
            _logger.LogInformation("Verifying UETR tracking for {Uetr} via Fabric.Data gRPC", uetr);
            
            var result = await _fabricClient.VerifyUetrTrackingAsync(uetr, ct);
            
            return new ULLUetrTrackingResult
            {
                Success = result.Success,
                Uetr = uetr,
                TrackedAcrossSystems = result.TrackedSystems,
                TotalSystems = result.TotalSystems,
                VerifiedAt = DateTime.UtcNow,
                Details = result.Details ?? new Dictionary<string, object>()
            };
        }

        public async Task<Services.BlockchainAnchorResult> AnchorToBlockchainAsync(
            string operationId, 
            string hash, 
            Dictionary<string, object> metadata, 
            CancellationToken ct = default)
        {
            _logger.LogInformation("Anchoring operation {OperationId} with hash {Hash} to blockchain via Fabric.Data gRPC", operationId, hash);
            
            var result = await _fabricClient.AnchorToBlockchainWithMetadataAsync(operationId, hash, metadata, ct);
            
            return new Services.BlockchainAnchorResult
            {
                Success = result.Success,
                TransactionHash = result.TransactionHash,
                AnchorId = result.AnchorId,
                BlockNumber = result.BlockNumber,
                AnchoredAt = DateTime.UtcNow,
                ErrorMessage = result.ErrorMessage
            };
        }

        public async Task<ULLFinalSyncResult> ExecuteFinalSyncAsync(
            string operationId, 
            string anchorHash, 
            Dictionary<string, object> metadata, 
            CancellationToken ct = default)
        {
            _logger.LogInformation("Executing final sync for operation {OperationId} with anchor hash {AnchorHash} via Fabric.Data gRPC", operationId, anchorHash);
            
            var result = await _fabricClient.ExecuteFinalSyncWithMetadataAsync(operationId, anchorHash, metadata, ct);
            
            return new ULLFinalSyncResult
            {
                Success = result.Success,
                OperationId = operationId,
                SyncId = result.SyncId,
                FinalizedAt = DateTime.UtcNow,
                Message = result.Message ?? "Final sync completed",
                FinalSyncHash = anchorHash,
                ErrorMessage = result.ErrorMessage
            };
        }

        private static string ComputeOperationHash(string operationId)
        {
            using var sha256 = System.Security.Cryptography.SHA256.Create();
            var bytes = System.Text.Encoding.UTF8.GetBytes(operationId + DateTime.UtcNow.ToString("O"));
            var hash = sha256.ComputeHash(bytes);
            return BitConverter.ToString(hash).Replace("-", "").ToLowerInvariant();
        }

        // Implementation methods for GlobalKIPResetEscrowOmnifinalOrchestrator
        public async Task<ULLKIPResetResult> ResetKIPStateAsync(string target, string workflowId, CancellationToken ct = default)
        {
            _logger.LogInformation("Resetting KIP state for target {Target} in workflow {WorkflowId} via Fabric.Data gRPC", target, workflowId);
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var endpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_ENDPOINT") ?? "https://fabric.korenet.cloud/api/v1";
                var payload = new { target, workflowId, timestamp = DateTime.UtcNow.ToString("O") };
                var response = await httpClient.PostAsJsonAsync($"{endpoint}/kip/reset-state", payload, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    _logger.LogInformation("KIP state reset completed for {Target}", target);
                }
                
                return new ULLKIPResetResult
                {
                    Success = response.IsSuccessStatusCode,
                    Target = target,
                    WorkflowId = workflowId,
                    ResetAt = DateTime.UtcNow,
                    Message = response.IsSuccessStatusCode ? $"KIP state reset completed for {target}" : $"upstream refused: HTTP {(int)response.StatusCode} {response.ReasonPhrase} — operation NOT performed"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to reset KIP state for target {Target}", target);
                throw new InvalidOperationException($"KIP state reset failed for {target}: {ex.Message}", ex);
            }
        }

        public async Task<ULLClearArtifactsResult> ClearPendingArtifactsAsync(string workflowId, CancellationToken ct = default)
        {
            _logger.LogInformation("Clearing pending artifacts for workflow {WorkflowId} via Fabric.Data gRPC", workflowId);
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var endpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_ENDPOINT") ?? "https://fabric.korenet.cloud/api/v1";
                var payload = new { workflowId, timestamp = DateTime.UtcNow.ToString("O") };
                var response = await httpClient.PostAsJsonAsync($"{endpoint}/artifacts/clear-pending", payload, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    _logger.LogInformation("Pending artifacts cleared for workflow {WorkflowId}", workflowId);
                }
                
                return new ULLClearArtifactsResult
                {
                    Success = response.IsSuccessStatusCode,
                    WorkflowId = workflowId,
                    ArtifactsCleared = 0,
                    ClearedAt = DateTime.UtcNow,
                    Message = response.IsSuccessStatusCode ? "All pending artifacts cleared" : $"upstream refused: HTTP {(int)response.StatusCode} {response.ReasonPhrase} — operation NOT performed"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to clear pending artifacts for workflow {WorkflowId}", workflowId);
                throw new InvalidOperationException($"Artifact clearance failed for workflow {workflowId}: {ex.Message}", ex);
            }
        }

        public async Task<ULLReconciliationResetResult> ResetReconciliationStatesAsync(string workflowId, CancellationToken ct = default)
        {
            _logger.LogInformation("Resetting reconciliation states for workflow {WorkflowId} via Fabric.Data gRPC", workflowId);
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var endpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_ENDPOINT") ?? "https://fabric.korenet.cloud/api/v1";
                var payload = new { workflowId, timestamp = DateTime.UtcNow.ToString("O") };
                var response = await httpClient.PostAsJsonAsync($"{endpoint}/reconciliation/reset-states", payload, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    _logger.LogInformation("Reconciliation states reset for workflow {WorkflowId}", workflowId);
                }
                
                return new ULLReconciliationResetResult
                {
                    Success = response.IsSuccessStatusCode,
                    WorkflowId = workflowId,
                    StatesReset = 0,
                    ResetAt = DateTime.UtcNow,
                    Message = response.IsSuccessStatusCode ? "All reconciliation states reset" : $"upstream refused: HTTP {(int)response.StatusCode} {response.ReasonPhrase} — operation NOT performed"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to reset reconciliation states for workflow {WorkflowId}", workflowId);
                throw new InvalidOperationException($"Reconciliation state reset failed for workflow {workflowId}: {ex.Message}", ex);
            }
        }

        public async Task<ULLBroadcastResult> BroadcastKIPResetCompletionAsync(string target, string workflowId, CancellationToken ct = default)
        {
            _logger.LogInformation("Broadcasting KIP reset completion to {Target} for workflow {WorkflowId} via Fabric.Data gRPC", target, workflowId);
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var endpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_ENDPOINT") ?? "https://fabric.korenet.cloud/api/v1";
                var broadcastId = $"KIPBC{DateTime.UtcNow:yyyyMMddHHmmss}{System.Security.Cryptography.RandomNumberGenerator.GetHexString(12)}";
                var payload = new { target, workflowId, broadcastId, timestamp = DateTime.UtcNow.ToString("O") };
                var response = await httpClient.PostAsJsonAsync($"{endpoint}/kip/broadcast-completion", payload, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    _logger.LogInformation("KIP reset completion broadcasted to {Target}", target);
                }
                
                return new ULLBroadcastResult
                {
                    Success = response.IsSuccessStatusCode,
                    Target = target,
                    BroadcastId = broadcastId,
                    BroadcastedAt = DateTime.UtcNow,
                    Message = response.IsSuccessStatusCode ? $"KIP reset completion broadcasted to {target}" : $"upstream refused: HTTP {(int)response.StatusCode} {response.ReasonPhrase} — operation NOT performed"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to broadcast KIP reset completion for target {Target}", target);
                throw new InvalidOperationException($"KIP reset broadcast failed for {target}: {ex.Message}", ex);
            }
        }

        public async Task<ULLReinitializeResult> ReinitializeKIPSystemAsync(string workflowId, CancellationToken ct = default)
        {
            _logger.LogInformation("Reinitializing KIP system for workflow {WorkflowId} via Fabric.Data gRPC", workflowId);
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var endpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_ENDPOINT") ?? "https://fabric.korenet.cloud/api/v1";
                var payload = new { workflowId, timestamp = DateTime.UtcNow.ToString("O") };
                var response = await httpClient.PostAsJsonAsync($"{endpoint}/kip/reinitialize", payload, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    _logger.LogInformation("KIP system reinitialized for workflow {WorkflowId}", workflowId);
                }
                
                return new ULLReinitializeResult
                {
                    Success = response.IsSuccessStatusCode,
                    WorkflowId = workflowId,
                    ReinitializedAt = DateTime.UtcNow,
                    Message = response.IsSuccessStatusCode ? "KIP system reinitialized successfully" : $"upstream refused: HTTP {(int)response.StatusCode} {response.ReasonPhrase} — operation NOT performed"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to reinitialize KIP system for workflow {WorkflowId}", workflowId);
                throw new InvalidOperationException($"KIP system reinitialization failed for workflow {workflowId}: {ex.Message}", ex);
            }
        }

        public async Task<ULLTreasuryReserveResult> ReserveTreasuryFundsAsync(string escrowId, decimal amount, string currency, string treasuryHoldId, CancellationToken ct = default)
        {
            _logger.LogInformation("Reserving treasury funds {Amount} {Currency} for escrow {EscrowId} via Fabric.Data gRPC", amount, currency, escrowId);
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var endpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_ENDPOINT") ?? "https://fabric.korenet.cloud/api/v1";
                var payload = new { escrowId, amount, currency, treasuryHoldId, timestamp = DateTime.UtcNow.ToString("O") };
                var response = await httpClient.PostAsJsonAsync($"{endpoint}/treasury/reserve-funds", payload, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    _logger.LogInformation("Treasury funds reserved: {Amount} {Currency}", amount, currency);
                }
                
                return new ULLTreasuryReserveResult
                {
                    Success = response.IsSuccessStatusCode,
                    EscrowId = escrowId,
                    TreasuryHoldId = treasuryHoldId,
                    Amount = amount,
                    Currency = currency,
                    ReservedAt = DateTime.UtcNow,
                    Message = response.IsSuccessStatusCode ? $"Treasury funds reserved: {amount} {currency}" : $"upstream refused: HTTP {(int)response.StatusCode} {response.ReasonPhrase} — operation NOT performed"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to reserve treasury funds for escrow {EscrowId}", escrowId);
                throw new InvalidOperationException($"Treasury reserve failed for escrow {escrowId}: {ex.Message}", ex);
            }
        }

        public async Task<ULLBankPaymentInstructionResult> CreateBankPaymentInstructionAsync(Services.BankPaymentInstructionRequest request, CancellationToken ct = default)
        {
            _logger.LogInformation("Creating bank payment instruction for {Amount} {Currency} via Fabric.Data gRPC", request.Amount, request.Currency);
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var endpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_ENDPOINT") ?? "https://fabric.korenet.cloud/api/v1";
                var uetr = System.Security.Cryptography.RandomNumberGenerator.GetHexString(32).ToUpperInvariant();
                var instructionId = $"BPI{DateTime.UtcNow:yyyyMMddHHmmss}{System.Security.Cryptography.RandomNumberGenerator.GetHexString(12)}";
                var payload = new { request.Amount, request.Currency, BeneficiaryAccount = request.DestinationAccount, request.BeneficiaryName, uetr, instructionId, timestamp = DateTime.UtcNow.ToString("O") };
                var response = await httpClient.PostAsJsonAsync($"{endpoint}/bank/payment-instruction", payload, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    _logger.LogInformation("Bank payment instruction created with UETR {Uetr}", uetr);
                }
                
                return new ULLBankPaymentInstructionResult
                {
                    Success = response.IsSuccessStatusCode,
                    InstructionId = instructionId,
                    Uetr = uetr,
                    CreatedAt = DateTime.UtcNow,
                    Message = response.IsSuccessStatusCode ? $"Bank payment instruction created with UETR {uetr}" : $"upstream refused: HTTP {(int)response.StatusCode} {response.ReasonPhrase} — operation NOT performed"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to create bank payment instruction for {Amount} {Currency}", request.Amount, request.Currency);
                throw new InvalidOperationException($"Bank payment instruction creation failed: {ex.Message}", ex);
            }
        }

        public async Task<ULLBankConfirmationResult> WaitForBankConfirmationAsync(string uetr, TimeSpan timeout, CancellationToken ct = default)
        {
            _logger.LogInformation("Waiting for bank confirmation for UETR {Uetr} with timeout {Timeout} via Fabric.Data gRPC", uetr, timeout);
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                httpClient.Timeout = timeout;
                var endpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_ENDPOINT") ?? "https://fabric.korenet.cloud/api/v1";
                var response = await httpClient.GetAsync($"{endpoint}/bank/confirmation/{uetr}", ct);
                
                if (response.IsSuccessStatusCode)
                {
                    _logger.LogInformation("Bank confirmation received for UETR {Uetr}", uetr);
                }
                
                return new ULLBankConfirmationResult
                {
                    Success = response.IsSuccessStatusCode,
                    Uetr = uetr,
                    ConfirmedAt = DateTime.UtcNow,
                    ConfirmationType = "CREDIT_CONFIRMATION",
                    Message = response.IsSuccessStatusCode ? $"Bank confirmation received for UETR {uetr}" : $"upstream refused: HTTP {(int)response.StatusCode} {response.ReasonPhrase} — operation NOT performed"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to receive bank confirmation for UETR {Uetr}", uetr);
                throw new InvalidOperationException($"Bank confirmation failed for UETR {uetr}: {ex.Message}", ex);
            }
        }

        public async Task<ULLClientPortalUpdateResult> UpdateClientPortalVisibilityAsync(string escrowId, string accountId, string status, string clientPortalRef, CancellationToken ct = default)
        {
            _logger.LogInformation("Updating client portal visibility for escrow {EscrowId} account {AccountId} to {Status} via Fabric.Data gRPC", escrowId, accountId, status);
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var endpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_ENDPOINT") ?? "https://fabric.korenet.cloud/api/v1";
                var payload = new { escrowId, accountId, status, clientPortalRef, timestamp = DateTime.UtcNow.ToString("O") };
                var response = await httpClient.PostAsJsonAsync($"{endpoint}/portal/update-visibility", payload, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    _logger.LogInformation("Client portal updated: {Status}", status);
                }
                
                return new ULLClientPortalUpdateResult
                {
                    Success = response.IsSuccessStatusCode,
                    EscrowId = escrowId,
                    AccountId = accountId,
                    Status = status,
                    ClientPortalRef = clientPortalRef,
                    UpdatedAt = DateTime.UtcNow,
                    Message = response.IsSuccessStatusCode ? $"Client portal updated: {status}" : $"upstream refused: HTTP {(int)response.StatusCode} {response.ReasonPhrase} — operation NOT performed"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to update client portal visibility for escrow {EscrowId}", escrowId);
                throw new InvalidOperationException($"Client portal update failed for escrow {escrowId}: {ex.Message}", ex);
            }
        }

        public async Task<ULLT0SettlementResult> ExecuteT0SettlementAsync(string dealId, decimal amount, string currency, string[] broadcastTargets, CancellationToken ct = default)
        {
            _logger.LogInformation("Executing T+0 settlement for deal {DealId} amount {Amount} {Currency} via Fabric.Data gRPC", dealId, amount, currency);
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var endpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_ENDPOINT") ?? "https://fabric.korenet.cloud/api/v1";
                var settlementId = $"T0SET{DateTime.UtcNow:yyyyMMddHHmmss}{System.Security.Cryptography.RandomNumberGenerator.GetHexString(12)}";
                var payload = new { dealId, amount, currency, broadcastTargets, settlementId, timestamp = DateTime.UtcNow.ToString("O") };
                var response = await httpClient.PostAsJsonAsync($"{endpoint}/settlement/execute-t0", payload, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    _logger.LogInformation("T+0 settlement completed: {SettlementId}", settlementId);
                }
                
                return new ULLT0SettlementResult
                {
                    Success = response.IsSuccessStatusCode,
                    DealId = dealId,
                    SettlementId = settlementId,
                    Amount = amount,
                    Currency = currency,
                    SettledAt = DateTime.UtcNow,
                    Message = response.IsSuccessStatusCode ? $"T+0 settlement completed for {amount} {currency}" : $"upstream refused: HTTP {(int)response.StatusCode} {response.ReasonPhrase} — operation NOT performed"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to execute T+0 settlement for deal {DealId}", dealId);
                throw new InvalidOperationException($"T+0 settlement failed for deal {dealId}: {ex.Message}", ex);
            }
        }

        public async Task<ULLVaultReleaseResult> ReleaseFundsFromVaultAsync(string vaultId, decimal amount, string currency, CancellationToken ct = default)
        {
            _logger.LogInformation("Releasing funds {Amount} {Currency} from vault {VaultId} via Fabric.Data gRPC", amount, currency, vaultId);
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var endpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_ENDPOINT") ?? "https://fabric.korenet.cloud/api/v1";
                var releaseId = $"VREL{DateTime.UtcNow:yyyyMMddHHmmss}{System.Security.Cryptography.RandomNumberGenerator.GetHexString(12)}";
                var payload = new { vaultId, amount, currency, releaseId, timestamp = DateTime.UtcNow.ToString("O") };
                var response = await httpClient.PostAsJsonAsync($"{endpoint}/vault/release-funds", payload, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    _logger.LogInformation("Funds released from vault: {ReleaseId}", releaseId);
                }
                
                return new ULLVaultReleaseResult
                {
                    Success = response.IsSuccessStatusCode,
                    VaultId = vaultId,
                    ReleaseId = releaseId,
                    Amount = amount,
                    Currency = currency,
                    ReleasedAt = DateTime.UtcNow,
                    Message = response.IsSuccessStatusCode ? $"Funds released from vault: {amount} {currency}" : $"upstream refused: HTTP {(int)response.StatusCode} {response.ReasonPhrase} — operation NOT performed"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to release funds from vault {VaultId}", vaultId);
                throw new InvalidOperationException($"Vault release failed for vault {vaultId}: {ex.Message}", ex);
            }
        }

        public async Task<ULLDissolvePairingsResult> DissolveVaultPairingsAsync(string vaultId, string[] preservedAccounts, CancellationToken ct = default)
        {
            _logger.LogInformation("Dissolving vault pairings for vault {VaultId} preserving {PreservedCount} accounts via Fabric.Data gRPC", vaultId, preservedAccounts.Length);
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var endpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_ENDPOINT") ?? "https://fabric.korenet.cloud/api/v1";
                var payload = new { vaultId, preservedAccounts, timestamp = DateTime.UtcNow.ToString("O") };
                var response = await httpClient.PostAsJsonAsync($"{endpoint}/vault/dissolve-pairings", payload, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    _logger.LogInformation("Vault pairings dissolved for {VaultId}", vaultId);
                }
                
                return new ULLDissolvePairingsResult
                {
                    Success = response.IsSuccessStatusCode,
                    VaultId = vaultId,
                    PairingsDissolved = 0,
                    PairingsPreserved = preservedAccounts.Length,
                    DissolvedAt = DateTime.UtcNow,
                    Message = response.IsSuccessStatusCode ? $"Vault pairings dissolved, {preservedAccounts.Length} preserved" : $"upstream refused: HTTP {(int)response.StatusCode} {response.ReasonPhrase} — operation NOT performed"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to dissolve vault pairings for vault {VaultId}", vaultId);
                throw new InvalidOperationException($"Vault pairing dissolution failed for vault {vaultId}: {ex.Message}", ex);
            }
        }

        public async Task<ULLMasterVaultSyncResult> SyncWithMasterVaultAsync(string vaultId, string[] broadcastTargets, CancellationToken ct = default)
        {
            _logger.LogInformation("Syncing vault {VaultId} with master vault to {TargetCount} targets via Fabric.Data gRPC", vaultId, broadcastTargets.Length);
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var endpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_ENDPOINT") ?? "https://fabric.korenet.cloud/api/v1";
                var payload = new { vaultId, broadcastTargets, timestamp = DateTime.UtcNow.ToString("O") };
                var response = await httpClient.PostAsJsonAsync($"{endpoint}/vault/sync-master", payload, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    _logger.LogInformation("Master vault sync completed for {VaultId}", vaultId);
                }
                
                return new ULLMasterVaultSyncResult
                {
                    Success = response.IsSuccessStatusCode,
                    VaultId = vaultId,
                    TargetsSynced = broadcastTargets.Length,
                    SyncedAt = DateTime.UtcNow,
                    Message = response.IsSuccessStatusCode ? $"Master vault sync completed to {broadcastTargets.Length} targets" : $"upstream refused: HTTP {(int)response.StatusCode} {response.ReasonPhrase} — operation NOT performed"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to sync vault {VaultId} with master vault", vaultId);
                throw new InvalidOperationException($"Master vault sync failed for vault {vaultId}: {ex.Message}", ex);
            }
        }

        public async Task<ULLBroadcastResult> BroadcastToTargetAsync(string target, string dealId, string status, CancellationToken ct = default)
        {
            _logger.LogInformation("Broadcasting to {Target} for deal {DealId} status {Status} via Fabric.Data gRPC", target, dealId, status);
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var endpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_ENDPOINT") ?? "https://fabric.korenet.cloud/api/v1";
                var broadcastId = $"BC{DateTime.UtcNow:yyyyMMddHHmmss}{System.Security.Cryptography.RandomNumberGenerator.GetHexString(12)}";
                var payload = new { target, dealId, status, broadcastId, timestamp = DateTime.UtcNow.ToString("O") };
                var response = await httpClient.PostAsJsonAsync($"{endpoint}/broadcast/target", payload, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    _logger.LogInformation("Broadcasted to {Target}: {Status}", target, status);
                }
                
                return new ULLBroadcastResult
                {
                    Success = response.IsSuccessStatusCode,
                    Target = target,
                    BroadcastId = broadcastId,
                    BroadcastedAt = DateTime.UtcNow,
                    Message = response.IsSuccessStatusCode ? $"Broadcasted to {target}: {status}" : $"upstream refused: HTTP {(int)response.StatusCode} {response.ReasonPhrase} — operation NOT performed"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to broadcast to target {Target} for deal {DealId}", target, dealId);
                throw new InvalidOperationException($"Broadcast to {target} failed for deal {dealId}: {ex.Message}", ex);
            }
        }

        public async Task<ULLReinstatePairingsResult> ReinstateVaultPairingsAsync(string vaultId, CancellationToken ct = default)
        {
            _logger.LogInformation("Reinstating vault pairings for vault {VaultId} via Fabric.Data gRPC", vaultId);
            try
            {
                using var httpClient = new System.Net.Http.HttpClient();
                var endpoint = Environment.GetEnvironmentVariable("FABRIC_DATA_ENDPOINT") ?? "https://fabric.korenet.cloud/api/v1";
                var payload = new { vaultId, timestamp = DateTime.UtcNow.ToString("O") };
                var response = await httpClient.PostAsJsonAsync($"{endpoint}/vault/reinstate-pairings", payload, ct);
                
                if (response.IsSuccessStatusCode)
                {
                    _logger.LogInformation("Vault pairings reinstated for {VaultId}", vaultId);
                }
                
                return new ULLReinstatePairingsResult
                {
                    Success = response.IsSuccessStatusCode,
                    VaultId = vaultId,
                    PairingsReinstated = 0,
                    ReinstatedAt = DateTime.UtcNow,
                    Message = response.IsSuccessStatusCode ? "Vault pairings reinstated successfully" : $"upstream refused: HTTP {(int)response.StatusCode} {response.ReasonPhrase} — operation NOT performed"
                };
            }
            catch (Exception ex)
            {
                _logger.LogError(ex, "Failed to reinstate vault pairings for vault {VaultId}", vaultId);
                throw new InvalidOperationException($"Vault pairing reinstatement failed for vault {vaultId}: {ex.Message}", ex);
            }
        }
    }

    public class ULLSystemStatus
    {
        public string SystemId { get; set; } = string.Empty;
        public string Version { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public ValidatorNetworkStatus ValidatorNetwork { get; set; } = new();
        public BankingConnectionStatus BankingConnections { get; set; } = new();
        public ComplianceStatus ComplianceStatus { get; set; } = new();
        public CBDCConnectionStatus CBDCConnections { get; set; } = new();
        public decimal TotalLiquidityUSD { get; set; }
        public DateTime LastUpdated { get; set; }
        public ULLCoverage Coverage { get; set; } = new();
        public Dictionary<string, decimal> NativeLiquidity { get; set; } = new();
        public ULLIngestionStats Ingestion { get; set; } = new();
        public bool IngestionSubscribed { get; set; }
        public DateTime? IngestionSubscribedAt { get; set; }
        public List<ULLCircuitBreakerState> CircuitBreakers { get; set; } = new();
        public List<string> Findings { get; set; } = new();
    }

    public class ULLCoverage
    {
        public int Countries { get; set; }
        public int Banks { get; set; }
        public int CBDCs { get; set; }
        public int ValidatorNodes { get; set; }
        public int AzureRegions { get; set; }
    }

    public class BankingConnectionStatus
    {
        public int TotalConnections { get; set; }
        public int ActiveConnections { get; set; }
        public int ConfiguredConnections { get; set; }
        public string ConnectionHealth { get; set; } = string.Empty;
        public List<ULLBankingConnection> Connections { get; set; } = new();
    }

    public class ComplianceStatus
    {
        public bool OverallCompliance { get; set; }
        public double ComplianceScore { get; set; }
        public DateTime LastValidation { get; set; }
    }

    public class CBDCConnectionStatus
    {
        public int ConnectedCBDCs { get; set; }
        public int TotalCBDCs { get; set; }
        public string ConnectionHealth { get; set; } = string.Empty;
        public List<ULLCbdcConnection> Connections { get; set; } = new();
    }

    public class ULLDeploymentConfig
    {
        public bool DeployValidators { get; set; }
        public List<string> ValidatorRegions { get; set; } = new();
        public Dictionary<string, string> ValidatorEndpoints { get; set; } = new(StringComparer.OrdinalIgnoreCase);
        public bool IntegrateBanking { get; set; }
        public List<BankConnectionConfig> BankingConfigs { get; set; } = new();
        public bool EnableCompliance { get; set; }
        public ComplianceConfig ComplianceConfig { get; set; } = new();
        public bool DeployCBDC { get; set; }
        public List<CBDCConnectionConfig> CBDCConfigs { get; set; } = new();
    }

    public class ComplianceConfig
    {
        public bool EnableBasel { get; set; }
        public bool EnableFATF { get; set; }
        public bool EnableOFAC { get; set; }
        public List<string> Jurisdictions { get; set; } = new();
        public List<string> Rules { get; set; } = new();
    }

    public class ULLDeploymentResult
    {
        public string DeploymentId { get; set; } = string.Empty;
        public bool IsSuccess { get; set; }
        public List<string> DeploymentSteps { get; set; } = new();
        public int ValidatorNodesDeployed { get; set; }
        public int BankingIntegrationsCompleted { get; set; }
        public int CBDCIntegrationsCompleted { get; set; }
        public bool ComplianceFrameworkEnabled { get; set; }
        public TimeSpan DeploymentTime { get; set; }
        public DateTime DeployedAt { get; set; }
        public string SystemReadiness { get; set; } = string.Empty;
        public string ErrorMessage { get; set; } = string.Empty;
    }

    public class GlobalDeploymentValidation
    {
        public bool IsValid { get; set; }
        public string ReadinessLevel { get; set; } = string.Empty;
    }

    public class ULLLiquiditySnapshot
    {
        public string SnapshotId { get; set; } = string.Empty;
        public DateTime Timestamp { get; set; }
        public decimal TotalGlobalLiquidityUSD { get; set; }
        public decimal QuantumMirroredLiquidityUSD { get; set; }
        public int InstitutionCount { get; set; }
        public decimal CBDCLiquidityUSD { get; set; }
        public Dictionary<string, decimal> AssetBreakdown { get; set; } = new();
        public Dictionary<string, decimal> RegionalBreakdown { get; set; } = new();
        public double ComplianceScore { get; set; }
        public string QuantumSecurityLevel { get; set; } = string.Empty;
        public int UpdateCycleMs { get; set; }
        public decimal HqlaWeightedLiquidityUSD { get; set; }
        public Dictionary<string, decimal> NativeCurrencyBreakdown { get; set; } = new();
        public Dictionary<string, decimal> InstitutionBreakdownUSD { get; set; } = new();
        public List<ULLPosition> Positions { get; set; } = new();
        public List<string> UnpricedCurrencies { get; set; } = new();
        public string FxSource { get; set; } = string.Empty;
        public string FxAsOf { get; set; } = string.Empty;
    }

    public class InstitutionLiquiditySnapshot
    {
        public string InstitutionId { get; set; } = string.Empty;
        public Dictionary<string, decimal> AssetLiquidity { get; set; } = new();
        public DateTime Timestamp { get; set; }
    }

    public class CBDCLiquiditySnapshot
    {
        public decimal TotalLiquidity { get; set; }
    }

    public class CrossAssetAggregationResult
    {
        public decimal TotalLiquidity { get; set; }
        public Dictionary<string, decimal> AssetBreakdown { get; set; } = new();
    }

    public class QuantumMirroringResult
    {
        public decimal MirroredLiquidity { get; set; }
    }

    public class ULLComplianceResult
    {
        public string ValidationId { get; set; } = string.Empty;
        public bool IsOverallCompliant { get; set; }
        public GlobalComplianceValidation BaselCompliance { get; set; } = new();
        public GlobalComplianceValidation FATFCompliance { get; set; } = new();
        public GlobalComplianceValidation OFACCompliance { get; set; } = new();
        public GlobalComplianceValidation SovereigntyCompliance { get; set; } = new();
        public double ComplianceScore { get; set; }
        public DateTime ValidatedAt { get; set; }
        public DateTime NextValidationDate { get; set; }
    }

    public class GlobalComplianceValidation
    {
        public bool IsCompliant { get; set; }
        public double Score { get; set; }
        public string Framework { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public List<string> Findings { get; set; } = new();
    }

    public class ULLBankingIntegrationResult
    {
        public string IntegrationId { get; set; } = string.Empty;
        public int TotalBanksRequested { get; set; }
        public int SuccessfulIntegrations { get; set; }
        public int FailedIntegrations { get; set; }
        public List<BankingIntegrationResult> IntegrationResults { get; set; } = new();
        public BankingCoverage Coverage { get; set; } = new();
        public DateTime IntegratedAt { get; set; }
    }

    public class BankingCoverage
    {
        public double GlobalCoverage { get; set; }
        public Dictionary<string, double> RegionalCoverage { get; set; } = new();
    }

    // Additional result types for GlobalReleaseOrchestrator
    public class ULLSyncResult
    {
        public bool Success { get; set; }
        public string LedgerId { get; set; } = string.Empty;
        public DateTime SyncedAt { get; set; }
        public string Message { get; set; } = string.Empty;
        public int EntriesSynced { get; set; }
    }

    public class ULLMergeResult
    {
        public bool Success { get; set; }
        public string SourceLedgerId { get; set; } = string.Empty;
        public string TargetLedgerId { get; set; } = string.Empty;
        public DateTime MergedAt { get; set; }
        public string Message { get; set; } = string.Empty;
        public int EntriesMerged { get; set; }
    }

    public class ULLAuthAckResult
    {
        public bool Success { get; set; }
        public string OperationId { get; set; } = string.Empty;
        public DateTime AcknowledgedAt { get; set; }
        public string Message { get; set; } = string.Empty;
    }

    public class ULLCreditResult
    {
        public bool Success { get; set; }
        public string AccountId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime CreditedAt { get; set; }
        public string Message { get; set; } = string.Empty;
        public string TransactionId { get; set; } = string.Empty;
    }

    public class ULLSmartContractSyncResult
    {
        public bool Success { get; set; }
        public string ContractAddress { get; set; } = string.Empty;
        public DateTime SyncedAt { get; set; }
        public string Message { get; set; } = string.Empty;
        public string TransactionHash { get; set; } = string.Empty;
    }

    public class ULLGovernanceResult
    {
        public bool Success { get; set; }
        public string OperationId { get; set; } = string.Empty;
        public DateTime RecordedAt { get; set; }
        public string Message { get; set; } = string.Empty;
        public string LedgerEntryId { get; set; } = string.Empty;
    }

    public class ULLComplianceLedgerResult
    {
        public bool Success { get; set; }
        public string OperationId { get; set; } = string.Empty;
        public DateTime RecordedAt { get; set; }
        public string Message { get; set; } = string.Empty;
        public string LedgerEntryId { get; set; } = string.Empty;
    }

    public class ULLAccountSyncResult
    {
        public bool Success { get; set; }
        public int AccountsSynced { get; set; }
        public DateTime SyncedAt { get; set; }
        public string Message { get; set; } = string.Empty;
    }

    public class ULLFinalSyncResult
    {
        public bool Success { get; set; }
        public string OperationId { get; set; } = string.Empty;
        public string? SyncId { get; set; }
        public DateTime FinalizedAt { get; set; }
        public string Message { get; set; } = string.Empty;
        public string FinalSyncHash { get; set; } = string.Empty;
        public string? ErrorMessage { get; set; }
    }

    public class ULLAckVerificationResult
    {
        public bool Success { get; set; }
        public string DealId { get; set; } = string.Empty;
        public int AcksReceived { get; set; }
        public int AcksExpected { get; set; }
        public bool AllAcksReceived { get; set; }
        public DateTime VerifiedAt { get; set; }
        public Dictionary<string, object> Details { get; set; } = new();
    }

    public class ULLUetrTrackingResult
    {
        public bool Success { get; set; }
        public string Uetr { get; set; } = string.Empty;
        public int TrackedAcrossSystems { get; set; }
        public int TotalSystems { get; set; }
        public DateTime VerifiedAt { get; set; }
        public Dictionary<string, object> Details { get; set; } = new();
    }

    // Additional result types for GlobalKIPResetEscrowOmnifinalOrchestrator
    public class ULLKIPResetResult
    {
        public bool Success { get; set; }
        public string Target { get; set; } = string.Empty;
        public string WorkflowId { get; set; } = string.Empty;
        public DateTime ResetAt { get; set; }
        public string Message { get; set; } = string.Empty;
        public string? ErrorMessage { get; set; }
    }

    public class ULLClearArtifactsResult
    {
        public bool Success { get; set; }
        public string WorkflowId { get; set; } = string.Empty;
        public int ArtifactsCleared { get; set; }
        public DateTime ClearedAt { get; set; }
        public string Message { get; set; } = string.Empty;
        public string? ErrorMessage { get; set; }
    }

    public class ULLReconciliationResetResult
    {
        public bool Success { get; set; }
        public string WorkflowId { get; set; } = string.Empty;
        public int StatesReset { get; set; }
        public DateTime ResetAt { get; set; }
        public string Message { get; set; } = string.Empty;
        public string? ErrorMessage { get; set; }
    }

    public class ULLBroadcastResult
    {
        public bool Success { get; set; }
        public string Target { get; set; } = string.Empty;
        public string BroadcastId { get; set; } = string.Empty;
        public DateTime BroadcastedAt { get; set; }
        public string Message { get; set; } = string.Empty;
        public string? ErrorMessage { get; set; }
    }

    public class ULLReinitializeResult
    {
        public bool Success { get; set; }
        public string WorkflowId { get; set; } = string.Empty;
        public DateTime ReinitializedAt { get; set; }
        public string Message { get; set; } = string.Empty;
        public string? ErrorMessage { get; set; }
    }

    public class ULLTreasuryReserveResult
    {
        public bool Success { get; set; }
        public string EscrowId { get; set; } = string.Empty;
        public string TreasuryHoldId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime ReservedAt { get; set; }
        public string Message { get; set; } = string.Empty;
        public string? ErrorMessage { get; set; }
    }

    public class ULLBankPaymentInstructionResult
    {
        public bool Success { get; set; }
        public string InstructionId { get; set; } = string.Empty;
        public string Uetr { get; set; } = string.Empty;
        public DateTime CreatedAt { get; set; }
        public string Message { get; set; } = string.Empty;
        public string? ErrorMessage { get; set; }
    }

    public class ULLBankConfirmationResult
    {
        public bool Success { get; set; }
        public string Uetr { get; set; } = string.Empty;
        public DateTime ConfirmedAt { get; set; }
        public string ConfirmationType { get; set; } = string.Empty;
        public string Message { get; set; } = string.Empty;
        public string? ErrorMessage { get; set; }
    }

    public class ULLClientPortalUpdateResult
    {
        public bool Success { get; set; }
        public string EscrowId { get; set; } = string.Empty;
        public string AccountId { get; set; } = string.Empty;
        public string Status { get; set; } = string.Empty;
        public string ClientPortalRef { get; set; } = string.Empty;
        public DateTime UpdatedAt { get; set; }
        public string Message { get; set; } = string.Empty;
        public string? ErrorMessage { get; set; }
    }

    public class ULLT0SettlementResult
    {
        public bool Success { get; set; }
        public string DealId { get; set; } = string.Empty;
        public string SettlementId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime SettledAt { get; set; }
        public string Message { get; set; } = string.Empty;
        public string? ErrorMessage { get; set; }
    }

    public class ULLVaultReleaseResult
    {
        public bool Success { get; set; }
        public string VaultId { get; set; } = string.Empty;
        public string ReleaseId { get; set; } = string.Empty;
        public decimal Amount { get; set; }
        public string Currency { get; set; } = string.Empty;
        public DateTime ReleasedAt { get; set; }
        public string Message { get; set; } = string.Empty;
        public string? ErrorMessage { get; set; }
    }

    public class ULLDissolvePairingsResult
    {
        public bool Success { get; set; }
        public string VaultId { get; set; } = string.Empty;
        public int PairingsDissolved { get; set; }
        public int PairingsPreserved { get; set; }
        public DateTime DissolvedAt { get; set; }
        public string Message { get; set; } = string.Empty;
        public string? ErrorMessage { get; set; }
    }

    public class ULLMasterVaultSyncResult
    {
        public bool Success { get; set; }
        public string VaultId { get; set; } = string.Empty;
        public int TargetsSynced { get; set; }
        public DateTime SyncedAt { get; set; }
        public string Message { get; set; } = string.Empty;
        public string? ErrorMessage { get; set; }
    }

    public class ULLReinstatePairingsResult
    {
        public bool Success { get; set; }
        public string VaultId { get; set; } = string.Empty;
        public int PairingsReinstated { get; set; }
        public DateTime ReinstatedAt { get; set; }
        public string Message { get; set; } = string.Empty;
        public string? ErrorMessage { get; set; }
    }
}
