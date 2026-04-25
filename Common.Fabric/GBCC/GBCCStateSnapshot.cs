using System.Collections.Generic;

namespace Common.Fabric.GBCC;

internal sealed class GBCCStateSnapshot
{
    public GBCCSystemControlConfig SystemControlConfig { get; set; } = new();
    public List<SentinelRuleBinding> ActiveSentinelRules { get; set; } = new();
    public AutoManualCreditFallbackRule FallbackRule { get; set; } = new();
    public OpsMailboxConfig OpsMailboxConfig { get; set; } = new();
    public BankACKIngressConfig AckIngressConfig { get; set; } = new();
    public LICKIntegrationConfig LickConfig { get; set; } = new();
    public List<WhitelistedBankDomain> WhitelistedDomains { get; set; } = new();
    public List<ExecutionDemand> ExecutionDemands { get; set; } = new();
    public List<BankACKMessage> ReceivedAcks { get; set; } = new();
    public List<SLABreachItem> SlaBreaches { get; set; } = new();
}