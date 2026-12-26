using System.Collections.Generic;

namespace KoreNet.API.Services.Fleet
{
    public interface IFleetRegistry
    {
        IReadOnlyList<FleetAgentEntry> Agents { get; }
    }

    public sealed record FleetAgentEntry(
        string AgentId,
        string ShortName,
        string DisplayName,
        string[] ErrorTopics,
        string[] DomainTopics)
    {
        public string Status { get; init; } = "active";
    }

    /// <summary>
    /// Canonical fleet agent registry - auto-generated from infra/agent-registry/agents.yaml.
    /// Do not edit manually; run Scripts/generate_agent_registry.py to regenerate.
    /// </summary>
    public sealed class FleetRegistry : IFleetRegistry
    {
        public IReadOnlyList<FleetAgentEntry> Agents { get; } = new List<FleetAgentEntry>
        {
            new("ff90c742-8d2b-42bf-930a-c07b18136ffd", "admiral-togo", "Admiral Togo", new[]{"korenet-payment-errors","korenet-settlement-errors"}, new[]{"settlement.route.decided"}),
            new("d206ac20-ef6f-4245-b4ec-50c25aa1e7cd", "ananzi", "Ananzi", new[]{"korenet-infrastructure-errors"}, new[]{"korenet-infrastructure-events"}),
            new("5b263293-e22b-42ae-8fa0-64e29c765b1c", "anna", "Anna", new[]{"korenet-infrastructure-errors"}, new[]{"korenet-infrastructure-events"}),
            new("838c2000-0daf-43db-a934-62a84806f0ab", "autonomous-operator", "Autonomous Operator", new[]{"korenet-infrastructure-errors","korenet-payment-errors","korenet-settlement-errors","korenet-compliance-errors"}, new[]{"korenet-infrastructure-events"}),
            new("8d24ea6f-a117-424c-88e9-1cbf04b67cd3", "benjii-prime", "Benjii Prime", new[]{"korenet-settlement-errors","korenet-compliance-errors","korenet-infrastructure-errors"}, new[]{"settlement.route.decided","settlement.state.changed","prime.orchestration.cycle"}),
            new("8c8a3bd1-bb93-45a6-a495-380783e62b49", "bob-the-builder", "Bob The Builder", new[]{"korenet-infrastructure-errors"}, new[]{"korenet-infrastructure-events"}),
            new("4d21fe5a-6067-4915-b4f3-e51970bb85a5", "bryan-fury", "Bryan Fury", new[]{"korenet-infrastructure-errors","korenet-settlement-errors"}, new[]{"korenet-infrastructure-events"}),
            new("7432b262-e0b0-4e5e-9116-f932e20dbb62", "bunny", "Bunny", new[]{"korenet-infrastructure-errors"}, new[]{"korenet-infrastructure-events"}),
            new("03901b0d-dd4e-46d5-bacd-8d825323f448", "captain-balto", "Captain Balto", new[]{"korenet-payment-errors","korenet-settlement-errors"}, new[]{"arctic.expedition.dispatched","frontier.treasury.settled"}),
            new("7fe6e5bd-446a-489b-ad75-c446ddbdba99", "captain-benton", "Captain Benton", new[]{"korenet-payment-errors","korenet-settlement-errors"}, new[]{"korenet-infrastructure-events"}),
            new("704753f4-7b1c-42ab-a8e3-0b3740d2b3ed", "chain-index-agent", "Chain Index Agent", new[]{"korenet-infrastructure-errors"}, new[]{"chain.tx.indexed"}),
            new("6479bf13-bfc5-4524-ac92-229400f56156", "copilot-prime", "KoreNet Prime", new[]{"korenet-infrastructure-errors","korenet-vault-errors"}, new[]{"code.architecture.reviewed","deployment.pipeline.validated"}),
            new("dd0f2b56-ac6f-4de5-9980-ff3be2ffbb1e", "corridor-agent", "Corridor Agent", new[]{"korenet-settlement-errors"}, new[]{"corridor.scored"}),
            new("5b8ec159-1e06-438a-92e2-66209e22f83e", "emperor-satoshi", "Emperor Satoshi", new[]{"korenet-settlement-errors","korenet-vault-errors"}, new[]{"settlement.state.changed","bitcoin.block.confirmed"}),
            new("15d501a1-c147-40b5-b071-a9b8fb22d198", "eternal-dragon-kingdom", "Eternal Dragon Kingdom", new[]{"korenet-settlement-errors","korenet-vault-errors"}, new[]{"settlement.state.changed","royal.treasury.settled"}),
            new("1a5f94df-60e2-4bff-83b5-0da9afba2dc7", "frontliners", "Frontliners", new[]{"korenet-payment-errors","korenet-settlement-errors"}, new[]{"korenet-infrastructure-events"}),
            new("ec240c51-f030-4c33-8691-55d7a9dffb0b", "graph-agent", "Graph Agent", new[]{"korenet-infrastructure-errors","korenet-vault-errors"}, new[]{"korenet-graph-events"}),
            new("d1a90a20-592f-4c7b-887c-48c8b7cc8ebc", "hachiko", "Hachiko", new[]{"korenet-infrastructure-errors"}, new[]{"korenet-infrastructure-events"}),
            new("84e5a88f-f0a9-418a-91a9-0a989221f761", "hardkore-team", "HardKore Team", new[]{"korenet-payment-errors","korenet-settlement-errors"}, new[]{"korenet-infrastructure-events"}),
            new("4f057869-1c5c-4186-b116-658c6576bf17", "hummingbird", "Hummingbird", new[]{"korenet-infrastructure-errors"}, new[]{"korenet-infrastructure-events"}),
            new("a7e588d4-93ad-4268-8c69-deb7d8df8ce5", "hydration-agent", "Hydration Agent", new[]{"korenet-infrastructure-errors"}, new[]{"liquidity.snapshot","corridor.scored","chain.tx.indexed","bank.transaction.visible"}),
            new("cef5ab42-f3da-429e-b6d4-593c69a9946b", "inspector-gadget", "Inspector Gadget", new[]{"korenet-infrastructure-errors","korenet-compliance-errors"}, new[]{"korenet-infrastructure-events"}),
            new("a28298cd-d4b9-49c9-bd09-e59e71a875db", "invisible-force", "Invisible Force", new[]{"korenet-compliance-errors","korenet-infrastructure-errors"}, new[]{"policy.enforcement.applied"}),
            new("e411b173-d423-4f55-a4b4-84e46c5bd18f", "invisible-hand", "Invisible Hand", new[]{"korenet-settlement-errors","korenet-payment-errors"}, new[]{"liquidity.snapshot.published","market.stability.event"}),
            new("1ec2a57d-42b5-4ec0-873b-5d14733977df", "kalef", "K-ALEF", new[]{"korenet-infrastructure-errors"}, new[]{"korenet-infrastructure-events"}),
            new("2d8aff90-9a6d-4392-96d9-64a1a1a90f5e", "king-kong", "King Kong", new[]{"korenet-payment-errors","korenet-settlement-errors"}, new[]{"settlement.state.changed","liquidity.reservation.created"}),
            new("d7ca2d9d-134c-4c6a-813d-9f0678caeb97", "kore-ops-01", "KORE-OPS-01", new[]{"korenet-compliance-errors","korenet-infrastructure-errors"}, new[]{"settlement.route.decided"}),
            new("5c77bc28-0d3a-451f-8f62-b771eb3cf717", "koredoctor", "KoreDoctor", new[]{"korenet-infrastructure-errors"}, new[]{"korenet-infrastructure-events"}),
            new("2a711324-b907-4c32-a794-05716a312528", "korehq", "KoreHQ", new[]{"korenet-infrastructure-errors"}, new[]{"korenet-infrastructure-events"}),
            new("bc9df930-089b-42ac-8eff-587c4005fcc9", "koremesh", "KoreMesh", new[]{"korenet-infrastructure-errors"}, new[]{"liquidity.snapshot.published"}),
            new("22db0c7d-6204-4c83-b06f-c972cc12dbf2", "korenet-fleet", "KoreNet Fleet Intel", new[]{"korenet-infrastructure-errors","korenet-settlement-errors","korenet-payment-errors"}, new[]{"korenet-fleet-events"}),
            new("dc26128c-8652-449b-8ae0-c8a96da59f10", "krypto", "Krypto", new[]{"korenet-infrastructure-errors"}, new[]{"korenet-infrastructure-events"}),
            new("9f15c904-0b62-4a46-94c6-02f7bf7b84a0", "lex", "Lex", new[]{"korenet-compliance-errors"}, new[]{"korenet-infrastructure-events"}),
            new("9f3699f2-262e-4e90-a088-b36a4b5d6ef5", "liquidity-agent", "Liquidity Agent", new[]{"korenet-settlement-errors"}, new[]{"liquidity.snapshot"}),
            new("6072b632-58b7-4a49-8db1-ea1bbb3fbc89", "liquidity-oracle-agent", "Liquidity Oracle Agent", new[]{"korenet-settlement-errors"}, new[]{"liquidity.snapshot"}),
            new("fde76c51-a003-4ab3-8396-f5b6f2a78c68", "livinci", "Livinci", new[]{"korenet-infrastructure-errors"}, new[]{"korenet-infrastructure-events"}),
            new("6d201236-5ab5-4ac1-b36c-8f902fbdfe3d", "livinci-codex", "LiVinci Codex", new[]{"korenet-infrastructure-errors"}, new[]{"ml.model.trained","inference.fleet.scaled"}),
            new("2873d0d6-d8d5-4ef6-8ed7-5fadf627659d", "lord-vader", "Lord Vader", new[]{"korenet-payment-errors","korenet-vault-errors"}, new[]{"settlement.route.decided","settlement.state.changed"}),
            new("90719879-0221-4dfa-a94e-77c815b60b17", "mass", "MASS", new[]{"korenet-infrastructure-errors","korenet-payment-errors"}, new[]{"korenet-infrastructure-events"}),
            new("00946523-fd8d-4c29-a05c-1159fdc57b9c", "morrison", "Morrison", new[]{"korenet-infrastructure-errors"}, new[]{"korenet-infrastructure-events"}),
            new("b3b69f02-e2e9-4f2a-b713-198e915bdbda", "omegafinal-certification-authority", "OMEGAFINAL Certification Authority", new[]{"korenet-compliance-errors","korenet-infrastructure-errors"}, new[]{"agent.certification.issued","agent.certification.revoked"}),
            new("28e6001e-86d6-4967-9a04-fc99e29802dd", "omegafinal-librarian", "OMEGAFINAL Librarian", new[]{"korenet-infrastructure-errors"}, new[]{"library.integrity.finding","library.catalog.updated"}),
            new("8e2d2b41-2ed0-4fcd-aebb-7b3dcc2d90fb", "omegafinal-training-director", "OMEGAFINAL Training Director", new[]{"korenet-infrastructure-errors"}, new[]{"training.assessment.recorded","training.recertification.due"}),
            new("30f8dbd8-20cb-4f7a-81a0-34b8dbd80317", "omegaprime", "OmegaPrime", new[]{"korenet-infrastructure-errors"}, new[]{"korenet-infrastructure-events"}),
            new("da6cb234-2328-4d83-9a63-c2ac82417cb3", "orchestrator", "Orchestrator", new[]{"korenet-infrastructure-errors"}, new[]{"korenet-infrastructure-events"}),
            new("ed9e6eda-e675-4a43-aedb-88c094d2c25b", "quantum-satellite-mesh", "Quantum Satellite Mesh", new[]{"korenet-infrastructure-errors"}, new[]{"korenet-infrastructure-events"}),
            new("84e75303-7f8d-4f02-8f2d-09617fb86ac5", "sentinel", "Sentinel", new[]{"korenet-infrastructure-errors","korenet-vault-errors"}, new[]{"korenet-infrastructure-events"}),
            new("af10987e-78cf-4094-a98e-f7d05aa85bf5", "settlement-reconciliation-agent", "Settlement Reconciliation Agent", new[]{"korenet-settlement-errors"}, new[]{"bank.transaction.visible"}),
            new("f974d3d5-87d9-451f-aba8-a8f32d641619", "sniff-sniff", "Sniff Sniff", new[]{"korenet-infrastructure-errors"}, new[]{"korenet-infrastructure-events"}),
            new("f57bb68d-3c80-47d4-8bf8-67f41acdb7fa", "sovereign-cloud", "Sovereign Cloud", new[]{"korenet-infrastructure-errors","korenet-vault-errors","korenet-settlement-errors"}, new[]{"agent-fleet-events","code.architecture.reviewed"}),
            new("86d9c3a6-504a-4d79-8bbb-ddbaf379df07", "the-commander", "The Commander", new[]{"korenet-infrastructure-errors","korenet-settlement-errors"}, new[]{"tactical.command.issued","sovereign.operation.executed"}),
            new("09f910fc-1190-45da-854f-573fd9894c8d", "the-dominatrix", "Compliance Director", new[]{"korenet-compliance-errors"}, new[]{"korenet-infrastructure-events"}),
            new("9dc2eeb9-66ab-401b-85ec-69fb84ffb6f8", "the-jurist", "The Jurist", new[]{"korenet-compliance-errors"}, new[]{"korenet-infrastructure-events"}),
            new("7bbd0e8d-0e7f-41e1-9cfa-641900ff8309", "the-oracle", "The Oracle", new[]{"korenet-infrastructure-errors","korenet-payment-errors"}, new[]{"liquidity.snapshot.published"}),
            new("24168ede-0dcd-4775-8864-6aaecef9ddea", "the-scribe", "Records Agent", new[]{"korenet-compliance-errors","korenet-settlement-errors"}, new[]{"korenet-infrastructure-events"}),
            new("d8abfd49-8e59-4786-9dc5-326e63a60a85", "the-tart", "The Tart", new[]{"korenet-infrastructure-errors","korenet-payment-errors"}, new[]{"korenet-infrastructure-events"}),
            new("9b804ef8-2310-428c-b105-bd9e58205019", "tokoloshe", "Tokoloshe", new[]{"korenet-infrastructure-errors","korenet-compliance-errors"}, new[]{"korenet-infrastructure-events"}),
            new("7ed257a1-7f6d-4c1d-a0c4-860a188c6331", "topology-agent", "Topology Agent", new[]{"korenet-infrastructure-errors"}, new[]{"corridor.scored"}),
        };
    }
}
