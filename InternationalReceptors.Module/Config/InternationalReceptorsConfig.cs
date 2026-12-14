using System.Collections.Generic;

namespace InternationalReceptors.Module.Config;

public class InternationalReceptorsConfig
{
    public string KeyVaultUri { get; set; } = "https://koreconfigsa.vault.azure.net/";
    public string ServiceBusNamespace { get; set; } = "korenet-servicebus-premium.servicebus.windows.net";
    public string ServiceBusConnectionString { get; set; } = string.Empty;
    public string FabricGrpcEndpoint { get; set; } = "fabric-data.korenet.svc.cluster.local:50051";

    public InboundConfig Inbound { get; set; } = new();
    public OutboundConfig Outbound { get; set; } = new();
    public DebitDeliveryConfig DebitDelivery { get; set; } = new();
    public ComplianceGateConfig ComplianceGate { get; set; } = new();
    public PortsConfig Ports { get; set; } = new();
}

public class InboundConfig
{
    public bool Enabled { get; set; } = true;
    public List<string> ActiveRails { get; set; } = new()
    {
        "SWIFT", "SEPA", "Fedwire", "TARGET2", "CHAPS", "FPS", "Blockchain", "RTGS", "ACH"
    };
    public List<string> TriggerTypes { get; set; } = new()
    {
        "MT103_RECEIVED", "MT202_RECEIVED", "MT910_CREDIT_ADVICE", "MT950_STATEMENT",
        "CAMT053_STATEMENT", "CAMT054_DEBIT_CREDIT", "PACS008_PAYMENT",
        "FEDWIRE_IMAD", "TARGET2_SETTLEMENT", "BLOCKCHAIN_CONFIRMATION",
        "WEBHOOK_CALLBACK", "MANUAL_TRIGGER"
    };
    public bool AutoArmOnSettlement { get; set; } = true;
    public bool AutoDebitOnCleared { get; set; } = true;
    public string ServiceBusTopic { get; set; } = "international.inbound.signals";
    public string SubscriptionName { get; set; } = "receptor.inbound.worker";
}

public class OutboundConfig
{
    public bool Enabled { get; set; } = true;
    public List<string> ActiveRails { get; set; } = new()
    {
        "SWIFT", "SEPA", "Fedwire", "TARGET2", "CHAPS", "FPS", "Blockchain", "RTGS", "ACH"
    };
    public bool RequireComplianceClearance { get; set; } = true;
    public bool RequireDebitAuthorization { get; set; } = true;
    public string ServiceBusTopic { get; set; } = "international.outbound.signals";
    public string SubscriptionName { get; set; } = "receptor.outbound.worker";
}

public class DebitDeliveryConfig
{
    public bool Enabled { get; set; } = true;
    public bool AutoDebitOnInbound { get; set; } = true;
    public bool AutoDebitOnOutbound { get; set; } = true;
    public bool RequireSettlementConfirmation { get; set; } = true;
    public bool RequireAckBeforeDebit { get; set; } = true;
    public int MaxRetryAttempts { get; set; } = 3;
    public int RetryDelayMs { get; set; } = 1000;
    public decimal HighValueThresholdUsd { get; set; } = 10_000_000;
    public bool HighValueRequiresMultiSig { get; set; } = true;
}

public class ComplianceGateConfig
{
    public bool SanctionsScreening { get; set; } = true;
    public bool AmlCheck { get; set; } = true;
    public bool TravelRule { get; set; } = true;
    public bool FatfValidation { get; set; } = true;
    public bool OfacScreening { get; set; } = true;
    public bool BaselIiiRwa { get; set; } = true;
    public decimal TravelRuleThresholdUsd { get; set; } = 3000;
}

public class PortsConfig
{
    public int HttpPort { get; set; } = 8080;
    public int GrpcPort { get; set; } = 50051;
    public bool SwiftListenerEnabled { get; set; } = true;
    public int SwiftListenerPort { get; set; } = 8443;
    public bool SepaListenerEnabled { get; set; } = true;
    public int SepaListenerPort { get; set; } = 8444;
    public bool FedwireListenerEnabled { get; set; } = true;
    public int FedwireListenerPort { get; set; } = 8445;
    public bool Target2ListenerEnabled { get; set; } = true;
    public int Target2ListenerPort { get; set; } = 8446;
    public bool BlockchainListenerEnabled { get; set; } = true;
    public int BlockchainListenerPort { get; set; } = 8447;
    public bool WebhookReceiverEnabled { get; set; } = true;
    public int WebhookReceiverPort { get; set; } = 8448;
}
