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
            new("7178fbe6-a8a9-4637-b28b-89f55ee03307", "benjii", "Benjii", new[]{"korenet-infrastructure-errors","korenet-settlement-errors"}, new[]{"settlement.route.decided","settlement.state.changed"}),
            new("0f9e7c3a-5b1d-4e28-9a6f-2c8d4b7e1a35", "benjii-prime", "Benjii Prime", new[]{"korenet-settlement-errors","korenet-compliance-errors","korenet-infrastructure-errors"}, new[]{"settlement.route.decided","settlement.state.changed","prime.orchestration.cycle"}),
            new("6f246856-f2df-47b8-b52c-7dad9b07030d", "bob-the-builder", "Bob The Builder", new[]{"korenet-infrastructure-errors"}, new[]{"korenet-infrastructure-events"}),
            new("1d26a4c3-f0c1-4a3e-bfd1-9b965aaa9836", "bryan-fury", "Bryan Fury", new[]{"korenet-infrastructure-errors","korenet-settlement-errors"}, new[]{"korenet-infrastructure-events"}),
            new("7432b262-e0b0-4e5e-9116-f932e20dbb62", "bunny", "Bunny", new[]{"korenet-infrastructure-errors"}, new[]{"korenet-infrastructure-events"}),
            new("03901b0d-dd4e-46d5-bacd-8d825323f448", "captain-balto", "Captain Balto", new[]{"korenet-payment-errors","korenet-settlement-errors"}, new[]{"arctic.expedition.dispatched","frontier.treasury.settled"}),
            new("f3ff0921-7208-483b-b10c-cc6c82fe10ab", "captain-benton", "Captain Benton", new[]{"korenet-payment-errors","korenet-settlement-errors"}, new[]{"korenet-infrastructure-events"}),
            new("6479bf13-bfc5-4524-ac92-229400f56156", "copilot-prime", "KoreNet Prime", new[]{"korenet-infrastructure-errors","korenet-vault-errors"}, new[]{"code.architecture.reviewed","deployment.pipeline.validated"}),
            new("5b8ec159-1e06-438a-92e2-66209e22f83e", "emperor-satoshi", "Emperor Satoshi", new[]{"korenet-settlement-errors","korenet-vault-errors"}, new[]{"settlement.state.changed","bitcoin.block.confirmed"}),
            new("15d501a1-c147-40b5-b071-a9b8fb22d198", "eternal-dragon-kingdom", "Eternal Dragon Kingdom", new[]{"korenet-settlement-errors","korenet-vault-errors"}, new[]{"settlement.state.changed","royal.treasury.settled"}),
            new("1a5f94df-60e2-4bff-83b5-0da9afba2dc7", "frontliners", "Frontliners", new[]{"korenet-payment-errors","korenet-settlement-errors"}, new[]{"korenet-infrastructure-events"}),
            new("4e87a6ca-db47-4fbe-ad55-f8633d2c1823", "general-benjii", "General Benjii", new[]{"korenet-settlement-errors","korenet-compliance-errors"}, new[]{"settlement.route.decided"}),
            new("d1a90a20-592f-4c7b-887c-48c8b7cc8ebc", "hachiko", "Hachiko", new[]{"korenet-infrastructure-errors"}, new[]{"korenet-infrastructure-events"}),
            new("84e5a88f-f0a9-418a-91a9-0a989221f761", "hardkore-team", "HardKore Team", new[]{"korenet-payment-errors","korenet-settlement-errors"}, new[]{"korenet-infrastructure-events"}),
            new("4f057869-1c5c-4186-b116-658c6576bf17", "hummingbird", "Hummingbird", new[]{"korenet-infrastructure-errors"}, new[]{"korenet-infrastructure-events"}),
            new("cef5ab42-f3da-429e-b6d4-593c69a9946b", "inspector-gadget", "Inspector Gadget", new[]{"korenet-infrastructure-errors","korenet-compliance-errors"}, new[]{"korenet-infrastructure-events"}),
            new("c3d4e5f6-a7b8-4901-c234-56789abcde02", "invisible-force", "Invisible Force", new[]{"korenet-compliance-errors","korenet-infrastructure-errors"}, new[]{"policy.enforcement.applied"}),
            new("b2c3d4e5-f6a7-4890-b123-456789abcd01", "invisible-hand", "Invisible Hand", new[]{"korenet-settlement-errors","korenet-payment-errors"}, new[]{"liquidity.snapshot.published","market.stability.event"}),
            new("2d8aff90-9a6d-4392-96d9-64a1a1a90f5e", "king-kong", "King Kong", new[]{"korenet-payment-errors","korenet-settlement-errors"}, new[]{"settlement.state.changed","liquidity.reservation.created"}),
            new("9c4f1e7a-6b82-4d3f-a1e5-7f2c9b8d4e60", "kore-ops-01", "KORE-OPS-01", new[]{"korenet-compliance-errors","korenet-infrastructure-errors"}, new[]{"ops.receipt.validated","compliance.dualapproval.enforced","audit.trace.recorded"}),
            new("e5f6a7b8-c9d0-4123-e456-789abcdef104", "koredoctor", "KoreDoctor", new[]{"korenet-infrastructure-errors"}, new[]{"korenet-infrastructure-events"}),
            new("2a711324-b907-4c32-a794-05716a312528", "korehq", "KoreHQ", new[]{"korenet-infrastructure-errors"}, new[]{"korenet-infrastructure-events"}),
            new("bc9df930-089b-42ac-8eff-587c4005fcc9", "koremesh", "KoreMesh", new[]{"korenet-infrastructure-errors"}, new[]{"liquidity.snapshot.published"}),
            new("22db0c7d-6204-4c83-b06f-c972cc12dbf2", "korenet-fleet", "KoreNet Fleet Intel", new[]{"korenet-infrastructure-errors","korenet-settlement-errors","korenet-payment-errors"}, new[]{"korenet-fleet-events"}),
            new("dc26128c-8652-449b-8ae0-c8a96da59f10", "krypto", "Krypto", new[]{"korenet-infrastructure-errors"}, new[]{"korenet-infrastructure-events"}),
            new("9f15c904-0b62-4a46-94c6-02f7bf7b84a0", "lex", "Lex", new[]{"korenet-compliance-errors"}, new[]{"korenet-infrastructure-events"}),
            new("fde76c51-a003-4ab3-8396-f5b6f2a78c68", "livinci", "Livinci", new[]{"korenet-infrastructure-errors"}, new[]{"korenet-infrastructure-events"}),
            new("6d201236-5ab5-4ac1-b36c-8f902fbdfe3d", "livinci-codex", "LiVinci Codex", new[]{"korenet-infrastructure-errors"}, new[]{"ml.model.trained","inference.fleet.scaled"}),
            new("2873d0d6-d8d5-4ef6-8ed7-5fadf627659d", "lord-vader", "Lord Vader", new[]{"korenet-payment-errors","korenet-vault-errors"}, new[]{"settlement.route.decided","settlement.state.changed"}),
            new("90719879-0221-4dfa-a94e-77c815b60b17", "mass", "MASS", new[]{"korenet-infrastructure-errors","korenet-payment-errors"}, new[]{"korenet-infrastructure-events"}),
            new("d4e5f6a7-b8c9-4012-d345-6789abcdef03", "morrison", "Morrison", new[]{"korenet-infrastructure-errors"}, new[]{"korenet-infrastructure-events"}),
            new("ed9e6eda-e675-4a43-aedb-88c094d2c25b", "quantum-satellite-mesh", "Quantum Satellite Mesh", new[]{"korenet-infrastructure-errors"}, new[]{"korenet-infrastructure-events"}),
            new("84e75303-7f8d-4f02-8f2d-09617fb86ac5", "sentinel", "Sentinel", new[]{"korenet-infrastructure-errors","korenet-vault-errors"}, new[]{"korenet-infrastructure-events"}),
            new("f974d3d5-87d9-451f-aba8-a8f32d641619", "sniff-sniff", "Sniff Sniff", new[]{"korenet-infrastructure-errors"}, new[]{"korenet-infrastructure-events"}),
            new("f57bb68d-3c80-47d4-8bf8-67f41acdb7fa", "sovereign-cloud", "Sovereign Cloud", new[]{"korenet-infrastructure-errors","korenet-vault-errors","korenet-settlement-errors"}, new[]{"agent-fleet-events","code.architecture.reviewed"}),
            new("86d9c3a6-504a-4d79-8bbb-ddbaf379df07", "the-commander", "The Commander", new[]{"korenet-infrastructure-errors","korenet-settlement-errors"}, new[]{"tactical.command.issued","sovereign.operation.executed"}),
            new("09f910fc-1190-45da-854f-573fd9894c8d", "the-dominatrix", "The Dominatrix", new[]{"korenet-compliance-errors"}, new[]{"korenet-infrastructure-events"}),
            new("9dc2eeb9-66ab-401b-85ec-69fb84ffb6f8", "the-jurist", "The Jurist", new[]{"korenet-compliance-errors"}, new[]{"korenet-infrastructure-events"}),
            new("7bbd0e8d-0e7f-41e1-9cfa-641900ff8309", "the-oracle", "The Oracle", new[]{"korenet-infrastructure-errors","korenet-payment-errors"}, new[]{"liquidity.snapshot.published"}),
            new("24168ede-0dcd-4775-8864-6aaecef9ddea", "the-scribe", "The Scribe", new[]{"korenet-compliance-errors","korenet-settlement-errors"}, new[]{"korenet-infrastructure-events"}),
            new("d8abfd49-8e59-4786-9dc5-326e63a60a85", "the-tart", "The Tart", new[]{"korenet-infrastructure-errors","korenet-payment-errors"}, new[]{"korenet-infrastructure-events"}),
            new("9b804ef8-2310-428c-b105-bd9e58205019", "tokoloshe", "Tokoloshe", new[]{"korenet-infrastructure-errors","korenet-compliance-errors"}, new[]{"korenet-infrastructure-events"}),
        };
    }
}
