using System;
using System.Collections.Generic;
using System.Net.Http;
using System.Text;
using System.Text.Json;
using System.Threading.Tasks;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.Logging;
using KoreNet.API.Orchestration.Interfaces;

namespace KoreNet.API.Orchestration.Adapters
{
    public interface IKoreServicesAdapter
    {
        Task<OrchestrationResult> RouterAsync(RouterRequest request);
        Task<OrchestrationResult> TreasuryAsync(TreasuryRequest request);
        Task<OrchestrationResult> GovernanceAsync(GovernanceRequest request);
        Task<OrchestrationResult> ComplianceAsync(ComplianceRequest request);
        Task<OrchestrationResult> KoreNowAsync(KoreNowRequest request);
        Task<OrchestrationResult> KoreIdAsync(KoreIdRequest request);
        Task<OrchestrationResult> KorePulseAsync(KorePulseRequest request);
        Task<OrchestrationResult> KoreHQAsync(KoreHQRequest request);
        Task<OrchestrationResult> QuestAsync(QuestRequest request);
        Task<OrchestrationResult> ITTAsync(ITTRequest request);
        Task<OrchestrationResult> KIPAsync(KIPRequest request);
        Task<OrchestrationResult> SaharaAsync(SaharaRequest request);
        Task<OrchestrationResult> RRRAsync(RRRRequest request);
        Task<OrchestrationResult> SymbolicAsync(SymbolicRequest request);
        Task<OrchestrationResult> PassportAsync(PassportRequest request);
        Task<OrchestrationResult> SatelliteAsync(SatelliteRequest request);
        Task<OrchestrationResult> KoreNationAsync(KoreNationRequest request);
        Task<OrchestrationResult> KoreSocietyAsync(KoreSocietyRequest request);
        Task<OrchestrationResult> KoreChainAsync(KoreChainRequest request);
        Task<OrchestrationResult> GlobalPassportAsync(GlobalPassportRequest request);
        Task<OrchestrationResult> SymbolicAdvancedAsync(SymbolicAdvancedRequest request);
        Task<OrchestrationResult> QuestAdvancedAsync(QuestAdvancedRequest request);
        Task<OrchestrationResult> OneKoreAsync(OneKoreRequest request);
        Task<OrchestrationResult> KoreHQAdvancedAsync(KoreHQAdvancedRequest request);
        Task<OrchestrationResult> KESFAsync(KESFRequest request);
        Task<OrchestrationResult> OmniversalAsync(OmniversalRequest request);
        Task<OrchestrationResult> PortalAsync(PortalRequest request);
        Task<OrchestrationResult> ITTAdvancedAsync(ITTAdvancedRequest request);
        Task<OrchestrationResult> KIPAdvancedAsync(KIPAdvancedRequest request);
        Task<OrchestrationResult> SettlementAsync(SettlementRequest request);
        Task<OrchestrationResult> ReleaseAsync(ReleaseRequest request);
        Task<OrchestrationResult> KIPResyncAsync(KIPResyncRequest request);
        Task<OrchestrationResult> MASSAsync(MASSRequest request);
        Task<OrchestrationResult> GetBackAsync(GetBackRequest request);
        Task<OrchestrationResult> AfriCommodityNexusAsync(AfriCommodityNexusRequest request);
        Task<OrchestrationResult> SaharaSandAsync(SaharaSandRequest request);
        Task<OrchestrationResult> RRRAdvancedAsync(RRRAdvancedRequest request);
        Task<OrchestrationResult> KoreNextAsync(KoreNextRequest request);
        Task<OrchestrationResult> KoreValuesAsync(KoreValuesRequest request);
        Task<OrchestrationResult> KoreISOAsync(KoreISORequest request);
        Task<OrchestrationResult> KoreExchangeAsync(KoreExchangeRequest request);
        Task<OrchestrationResult> KoreDexAsync(KoreDexRequest request);
        Task<OrchestrationResult> CryptoHostAsync(CryptoHostRequest request);
        Task<OrchestrationResult> FlashLoanAsync(FlashLoanRequest request);
    }
    
    public class KoreServicesAdapter : IKoreServicesAdapter
    {
        private readonly ILogger<KoreServicesAdapter> _logger;
        private readonly IHttpClientFactory _httpClientFactory;
        private readonly IConfiguration _configuration;

        private readonly string KoreRouterBase;
        private readonly string KoreTreasuryBase;
        private readonly string KoreComplianceBase;
        private readonly string KoreKIPBase;
        private readonly string KoreSettlementBase;
        private readonly string KoreReleaseBase;
        private readonly string KorePortalBase;
        private readonly string KoreGovernanceBase;
        private readonly string KoreOracleBase;
        private readonly string KoreIdBase;
        private readonly string KoreNowBase;
        private readonly string KorePulseBase;
        private readonly string KoreNextBase;
        private readonly string KoreValuesBase;
        private readonly string KoreIsoBase;
        private readonly string KoreExchangeBase;
        private readonly string KoreDexBase;
        private readonly string CryptoHostBase;
        private readonly string FlashLoanBase;
        private readonly string KoreChainBase;
        
        public KoreServicesAdapter(
            ILogger<KoreServicesAdapter> logger,
            IHttpClientFactory httpClientFactory,
            IConfiguration configuration)
        {
            _logger = logger;
            _httpClientFactory = httpClientFactory;
            _configuration = configuration;

            KoreRouterBase = ResolveServiceUrl("KoreRouter", "http://korerouter.korenet.svc:80");
            KoreTreasuryBase = ResolveServiceUrl("KoreTreasury", "http://koretreasury.korenet.svc:80");
            KoreComplianceBase = ResolveServiceUrl("Compliance", "http://compliance.korenet.svc:80");
            KoreKIPBase = ResolveServiceUrl("KIP", "http://kip.korenet.svc:80");
            KoreSettlementBase = ResolveServiceUrl("KoreSettlement", "http://koresettlement.korenet.svc:80");
            KoreReleaseBase = ResolveServiceUrl("Release", "http://release.korenet.svc:80");
            KorePortalBase = ResolveServiceUrl("Portal", "http://portal.korenet.svc:80");
            KoreGovernanceBase = ResolveServiceUrl("Governance", "http://governance.korenet.svc:80");
            KoreOracleBase = ResolveServiceUrl("KoreOracle", "http://koreoracle.korenet.svc:80");
            KoreIdBase = ResolveServiceUrl("KoreID", "http://koreid.korenet.svc:80");
            KoreNowBase = ResolveServiceUrl("KoreNow", "http://korenow.korenet.svc:80");
            KorePulseBase = ResolveServiceUrl("KorePulse", "http://korepulse.korenet.svc:80");
            KoreNextBase = ResolveServiceUrl("KoreNext", "http://korenext.korenet.svc:80");
            KoreValuesBase = ResolveServiceUrl("KoreValues", "http://korevalues.korenet.svc:80");
            KoreIsoBase = ResolveServiceUrl("KoreISO", "http://koreiso20022-module.korenet.svc:80");
            KoreExchangeBase = ResolveServiceUrl("KoreExchange", "http://koreexchange.korenet.svc:80");
            KoreDexBase = ResolveServiceUrl("KoreDex", "http://koredex.korenet.svc:80");
            CryptoHostBase = ResolveServiceUrl("CryptoHost", "http://cryptohostservice.korenet.svc:80");
            FlashLoanBase = ResolveServiceUrl("FlashLoan", "http://flashloan.korenet.svc:80");
            KoreChainBase = ResolveServiceUrl("KoreChain", "http://korechain-besu.korenet.svc:8545");
        }

        private string ResolveServiceUrl(string serviceName, string clusterFallback)
        {
            var configured = _configuration[$"EcosystemServices:{serviceName}:Url"];
            return string.IsNullOrWhiteSpace(configured) ? clusterFallback : configured.TrimEnd('/');
        }

        /// <summary>
        /// Posts a JSON payload to an internal cluster service endpoint and returns an OrchestrationResult.
        /// Failures are non-throwing — the result's Success flag is set to false.
        /// </summary>
        private async Task<OrchestrationResult> PostInternalAsync(string baseUrl, string path, object payload)
        {
            try
            {
                var client = _httpClientFactory.CreateClient();
                client.Timeout = TimeSpan.FromSeconds(30);
                var json = JsonSerializer.Serialize(payload);
                var content = new StringContent(json, Encoding.UTF8, "application/json");
                var response = await client.PostAsync($"{baseUrl}{path}", content);
                var body = await response.Content.ReadAsStringAsync();

                if (response.IsSuccessStatusCode)
                {
                    object result = null;
                    try { result = JsonSerializer.Deserialize<JsonElement>(body); } catch { result = body; }
                    return new OrchestrationResult { Success = true, Message = "OK", Result = result };
                }

                _logger.LogWarning("Internal service {BaseUrl}{Path} returned {Status}: {Body}",
                    baseUrl, path, (int)response.StatusCode, body);
                return new OrchestrationResult { Success = false, Message = $"Service error {(int)response.StatusCode}: {body}" };
            }
            catch (HttpRequestException ex)
            {
                _logger.LogError(ex, "HTTP error calling internal service {BaseUrl}{Path}", baseUrl, path);
                return new OrchestrationResult { Success = false, Message = $"Service unavailable: {ex.Message}" };
            }
            catch (TaskCanceledException ex)
            {
                _logger.LogError(ex, "Timeout calling internal service {BaseUrl}{Path}", baseUrl, path);
                return new OrchestrationResult { Success = false, Message = "Service timeout" };
            }
        }
        
        public async Task<OrchestrationResult> RouterAsync(RouterRequest request)
        {
            _logger.LogInformation("Processing Kore Router request");
            return await PostInternalAsync(KoreRouterBase, "/api/route", new { route = request.Route });
        }
        
        public async Task<OrchestrationResult> TreasuryAsync(TreasuryRequest request)
        {
            _logger.LogInformation("Processing Treasury request");
            return await PostInternalAsync(KoreTreasuryBase, "/api/operation", new { operation = request.Operation });
        }
        
        public async Task<OrchestrationResult> GovernanceAsync(GovernanceRequest request)
        {
            _logger.LogInformation("Processing Governance request");
            return await PostInternalAsync(KoreGovernanceBase, "/api/policy", new { policy = request.Policy });
        }
        
        public async Task<OrchestrationResult> ComplianceAsync(ComplianceRequest request)
        {
            _logger.LogInformation("Processing Compliance request");
            return await PostInternalAsync(KoreComplianceBase, "/api/check", new { check = request.Check });
        }
        
        public async Task<OrchestrationResult> KoreNowAsync(KoreNowRequest request)
        {
            _logger.LogInformation("Processing KoreNow request");
            return await PostInternalAsync(KoreNowBase, "/api/korenow", new { action = request.Action });
        }
        
        public async Task<OrchestrationResult> KoreIdAsync(KoreIdRequest request)
        {
            _logger.LogInformation("Processing KoreId request");
            return await PostInternalAsync(KoreIdBase, "/api/koreid/verify", new { identity = request.Identity });
        }
        
        public async Task<OrchestrationResult> KorePulseAsync(KorePulseRequest request)
        {
            _logger.LogInformation("Processing KorePulse request");
            return await PostInternalAsync(KorePulseBase, "/api/korepulse", new { metric = request.Metric });
        }

        public async Task<OrchestrationResult> KoreNextAsync(KoreNextRequest request) =>
            await PostInternalAsync(KoreNextBase, "/api/korenext", new { action = request.Action });

        public async Task<OrchestrationResult> KoreValuesAsync(KoreValuesRequest request) =>
            await PostInternalAsync(KoreValuesBase, "/api/korevalues", new { policy = request.Policy });

        public async Task<OrchestrationResult> KoreISOAsync(KoreISORequest request) =>
            await PostInternalAsync(KoreIsoBase, "/api/iso20022", new { message = request.Message });

        public async Task<OrchestrationResult> KoreExchangeAsync(KoreExchangeRequest request) =>
            await PostInternalAsync(KoreExchangeBase, "/api/exchange", new { operation = request.Operation });

        public async Task<OrchestrationResult> KoreDexAsync(KoreDexRequest request) =>
            await PostInternalAsync(KoreDexBase, "/api/dex", new { pair = request.Pair });

        public async Task<OrchestrationResult> CryptoHostAsync(CryptoHostRequest request) =>
            await PostInternalAsync(CryptoHostBase, "/api/cryptohost", new { vault = request.Vault });

        public async Task<OrchestrationResult> FlashLoanAsync(FlashLoanRequest request) =>
            await PostInternalAsync(FlashLoanBase, "/api/flashloan", new { amount = request.Amount, asset = request.Asset });
        
        public async Task<OrchestrationResult> KoreHQAsync(KoreHQRequest request)
        {
            _logger.LogInformation("Processing KoreHQ request");
            return await PostInternalAsync(KoreOracleBase, "/api/korehq/command", new { command = request.Command });
        }
        
        public async Task<OrchestrationResult> QuestAsync(QuestRequest request)
        {
            _logger.LogInformation("Processing Quest request");
            return await PostInternalAsync(KoreOracleBase, "/api/quest", new { query = request.Query });
        }
        
        public async Task<OrchestrationResult> ITTAsync(ITTRequest request)
        {
            _logger.LogInformation("Processing ITT request");
            return await PostInternalAsync(KoreSettlementBase, "/api/itt/transfer", new { transfer = request.Transfer });
        }
        
        public async Task<OrchestrationResult> KIPAsync(KIPRequest request)
        {
            _logger.LogInformation("Processing KIP request");
            return await PostInternalAsync(KoreKIPBase, "/api/kip/process", new { process = request.Process });
        }
        
        public async Task<OrchestrationResult> SaharaAsync(SaharaRequest request)
        {
            _logger.LogInformation("Processing Sahara request");
            return await PostInternalAsync(KoreRouterBase, "/api/sahara/route", new { route = request.Route });
        }
        
        public async Task<OrchestrationResult> RRRAsync(RRRRequest request)
        {
            _logger.LogInformation("Processing RRR request");
            return await PostInternalAsync(KoreSettlementBase, "/api/rrr/execute", new { execute = request.Execute });
        }
        
        public async Task<OrchestrationResult> SymbolicAsync(SymbolicRequest request)
        {
            _logger.LogInformation("Processing Symbolic request");
            return await PostInternalAsync(KoreOracleBase, "/api/symbolic/process", new { process = request.Process });
        }
        
        public async Task<OrchestrationResult> PassportAsync(PassportRequest request)
        {
            _logger.LogInformation("Processing Passport request");
            return await PostInternalAsync(KoreOracleBase, "/api/passport/verify", new { verify = request.Verify });
        }
        
        public async Task<OrchestrationResult> SatelliteAsync(SatelliteRequest request)
        {
            _logger.LogInformation("Processing Satellite request");
            return await PostInternalAsync(KoreOracleBase, "/api/satellite/sync", new { sync = request.Sync });
        }
        
        public async Task<OrchestrationResult> KoreNationAsync(KoreNationRequest request)
        {
            _logger.LogInformation("Processing KoreNation request: {Operation}", request.Operation);
            return await PostInternalAsync(KoreGovernanceBase, "/api/korenation", new { operation = request.Operation });
        }
        
        public async Task<OrchestrationResult> KoreSocietyAsync(KoreSocietyRequest request)
        {
            _logger.LogInformation("Processing KoreSociety request: {Action}", request.Action);
            return await PostInternalAsync(KoreGovernanceBase, "/api/koresociety", new { action = request.Action });
        }
        
        public async Task<OrchestrationResult> KoreChainAsync(KoreChainRequest request)
        {
            _logger.LogInformation("Processing KoreChain request: {Operation}", request.Operation);
            return await PostInternalAsync(KoreChainBase, "/api/korechain", new { operation = request.Operation });
        }
        
        public async Task<OrchestrationResult> GlobalPassportAsync(GlobalPassportRequest request)
        {
            _logger.LogInformation("Processing GlobalPassport request: {Action}", request.Action);
            return await PostInternalAsync(KoreOracleBase, "/api/global-passport", new { action = request.Action });
        }
        
        public async Task<OrchestrationResult> SymbolicAdvancedAsync(SymbolicAdvancedRequest request)
        {
            _logger.LogInformation("Processing Symbolic Advanced request: {Operation}", request.Operation);
            return await PostInternalAsync(KoreOracleBase, "/api/symbolic/advanced", new { operation = request.Operation });
        }
        
        public async Task<OrchestrationResult> QuestAdvancedAsync(QuestAdvancedRequest request)
        {
            _logger.LogInformation("Processing Quest Advanced request: {Action}", request.Action);
            return await PostInternalAsync(KoreOracleBase, "/api/quest/advanced", new { action = request.Action });
        }
        
        public async Task<OrchestrationResult> OneKoreAsync(OneKoreRequest request)
        {
            _logger.LogInformation("Processing OneKore request: {Operation}", request.Operation);
            return await PostInternalAsync(KoreOracleBase, "/api/onekore", new { operation = request.Operation });
        }
        
        public async Task<OrchestrationResult> KoreHQAdvancedAsync(KoreHQAdvancedRequest request)
        {
            _logger.LogInformation("Processing KoreHQ Advanced request: {Command}", request.Command);
            return await PostInternalAsync(KoreOracleBase, "/api/korehq/advanced", new { command = request.Command });
        }
        
        public async Task<OrchestrationResult> KESFAsync(KESFRequest request)
        {
            _logger.LogInformation("Processing KESF request: {Operation}", request.Operation);
            return await PostInternalAsync(KoreComplianceBase, "/api/kesf", new { operation = request.Operation });
        }
        
        public async Task<OrchestrationResult> OmniversalAsync(OmniversalRequest request)
        {
            _logger.LogInformation("Processing Omniversal request: {Action}", request.Action);
            return await PostInternalAsync(KoreOracleBase, "/api/omniversal", new { action = request.Action });
        }
        
        public async Task<OrchestrationResult> PortalAsync(PortalRequest request)
        {
            _logger.LogInformation("Processing Portal request: {Action}", request.Action);
            return await PostInternalAsync(KorePortalBase, "/api/portal", new { action = request.Action });
        }
        
        public async Task<OrchestrationResult> ITTAdvancedAsync(ITTAdvancedRequest request)
        {
            _logger.LogInformation("Processing ITT Advanced request: {Operation}", request.Operation);
            return await PostInternalAsync(KoreSettlementBase, "/api/itt/advanced", new { operation = request.Operation });
        }
        
        public async Task<OrchestrationResult> KIPAdvancedAsync(KIPAdvancedRequest request)
        {
            _logger.LogInformation("Processing KIP Advanced request: {Workflow}", request.Workflow);
            return await PostInternalAsync(KoreKIPBase, "/api/kip/advanced", new { workflow = request.Workflow });
        }
        
        public async Task<OrchestrationResult> SettlementAsync(SettlementRequest request)
        {
            _logger.LogInformation("Processing Settlement request: {Operation}", request.Operation);
            return await PostInternalAsync(KoreSettlementBase, "/api/settlement/execute", new { operation = request.Operation });
        }
        
        public async Task<OrchestrationResult> ReleaseAsync(ReleaseRequest request)
        {
            _logger.LogInformation("Processing Release request: {Workflow}", request.Workflow);
            return await PostInternalAsync(KoreReleaseBase, "/api/release/workflow", new { workflow = request.Workflow });
        }
        
        public async Task<OrchestrationResult> KIPResyncAsync(KIPResyncRequest request)
        {
            _logger.LogInformation("Processing KIP Resync request: {Action}", request.Action);
            return await PostInternalAsync(KoreKIPBase, "/api/kip/resync", new { action = request.Action });
        }
        
        public async Task<OrchestrationResult> MASSAsync(MASSRequest request)
        {
            _logger.LogInformation("Processing MASS request: {Operation}", request.Operation);
            return await PostInternalAsync(KoreComplianceBase, "/api/mass", new { operation = request.Operation });
        }
        
        public async Task<OrchestrationResult> GetBackAsync(GetBackRequest request)
        {
            _logger.LogInformation("Processing GetBack request: {Action}", request.Action);
            return await PostInternalAsync(KoreReleaseBase, "/api/getback", new { action = request.Action });
        }
        
        public async Task<OrchestrationResult> AfriCommodityNexusAsync(AfriCommodityNexusRequest request)
        {
            _logger.LogInformation("Processing Afri-Commodity Nexus request: {Operation}", request.Operation);
            return await PostInternalAsync(KoreRouterBase, "/api/afri-commodity-nexus", new { operation = request.Operation });
        }
        
        public async Task<OrchestrationResult> SaharaSandAsync(SaharaSandRequest request)
        {
            _logger.LogInformation("Processing Sahara Sand request: {Route}", request.Route);
            return await PostInternalAsync(KoreRouterBase, "/api/sahara-sand/route", new { route = request.Route });
        }
        
        public async Task<OrchestrationResult> RRRAdvancedAsync(RRRAdvancedRequest request)
        {
            _logger.LogInformation("Processing RRR Advanced request: {Operation}", request.Operation);
            return await PostInternalAsync(KoreSettlementBase, "/api/rrr/advanced", new { operation = request.Operation });
        }
    }
    
    public class RouterRequest { public string Route { get; set; } }
    public class TreasuryRequest { public string Operation { get; set; } }
    public class GovernanceRequest { public string Policy { get; set; } }
    public class ComplianceRequest { public string Check { get; set; } }
    public class KoreNowRequest { public string Action { get; set; } }
    public class KoreIdRequest { public string Identity { get; set; } }
    public class KorePulseRequest { public string Metric { get; set; } }
    public class KoreHQRequest { public string Command { get; set; } }
    public class QuestRequest { public string Query { get; set; } }
    public class ITTRequest { public string Transfer { get; set; } }
    public class KIPRequest { public string Process { get; set; } }
    public class SaharaRequest { public string Route { get; set; } }
    public class RRRRequest { public string Execute { get; set; } }
    public class SymbolicRequest { public string Process { get; set; } }
    public class PassportRequest { public string Verify { get; set; } }
    public class SatelliteRequest { public string Sync { get; set; } }
    public class KoreNationRequest { public string Operation { get; set; } }
    public class KoreSocietyRequest { public string Action { get; set; } }
    public class KoreChainRequest { public string Operation { get; set; } }
    public class GlobalPassportRequest { public string Action { get; set; } }
    public class SymbolicAdvancedRequest { public string Operation { get; set; } }
    public class QuestAdvancedRequest { public string Action { get; set; } }
    public class OneKoreRequest { public string Operation { get; set; } }
    public class KoreHQAdvancedRequest { public string Command { get; set; } }
    public class KESFRequest { public string Operation { get; set; } }
    public class OmniversalRequest { public string Action { get; set; } }
    public class PortalRequest { public string Action { get; set; } }
    public class ITTAdvancedRequest { public string Operation { get; set; } }
    public class KIPAdvancedRequest { public string Workflow { get; set; } }
    public class SettlementRequest { public string Operation { get; set; } }
    public class ReleaseRequest { public string Workflow { get; set; } }
    public class KIPResyncRequest { public string Action { get; set; } }
    public class MASSRequest { public string Operation { get; set; } }
    public class GetBackRequest { public string Action { get; set; } }
    public class AfriCommodityNexusRequest { public string Operation { get; set; } }
    public class SaharaSandRequest { public string Route { get; set; } }
    public class RRRAdvancedRequest { public string Operation { get; set; } }
    public class KoreNextRequest { public string Action { get; set; } = string.Empty; }
    public class KoreValuesRequest { public string Policy { get; set; } = string.Empty; }
    public class KoreISORequest { public string Message { get; set; } = string.Empty; }
    public class KoreExchangeRequest { public string Operation { get; set; } = string.Empty; }
    public class KoreDexRequest { public string Pair { get; set; } = string.Empty; }
    public class CryptoHostRequest { public string Vault { get; set; } = string.Empty; }
    public class FlashLoanRequest { public decimal Amount { get; set; } public string Asset { get; set; } = string.Empty; }
    
    public class ServiceResponse
    {
        public bool Success { get; set; }
        public string Service { get; set; }
        public object Result { get; set; }
    }
}
