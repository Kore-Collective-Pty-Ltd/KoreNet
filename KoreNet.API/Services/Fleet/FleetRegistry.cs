<<<<<<< HEAD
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
            new("8c8a3bd1-bb93-45a6-a495-380783e62b49", "bob-the-builder", "Bob The Builder", new[]{"korenet-infrastructure-errors"}, new[]{"korenet-infrastructure-events"}),
            new("4d21fe5a-6067-4915-b4f3-e51970bb85a5", "bryan-fury", "Bryan Fury", new[]{"korenet-infrastructure-errors","korenet-settlement-errors"}, new[]{"korenet-infrastructure-events"}),
            new("7432b262-e0b0-4e5e-9116-f932e20dbb62", "bunny", "Bunny", new[]{"korenet-infrastructure-errors"}, new[]{"korenet-infrastructure-events"}),
            new("a3f71c2e-85b4-4d9a-b6e3-721f08c94d5a", "captain-balto", "Captain Balto", new[]{"korenet-payment-errors","korenet-settlement-errors"}, new[]{"arctic.expedition.dispatched","frontier.treasury.settled"}),
            new("7fe6e5bd-446a-489b-ad75-c446ddbdba99", "captain-benton", "Captain Benton", new[]{"korenet-payment-errors","korenet-settlement-errors"}, new[]{"korenet-infrastructure-events"}),
            new("e3a7f2c1-9b4d-4e8f-b5c0-6d1a8e2f9c3b", "copilot-prime", "KoreNet Prime", new[]{"korenet-infrastructure-errors","korenet-vault-errors"}, new[]{"code.architecture.reviewed","deployment.pipeline.validated"}),
            new("6c72117b-24e4-41ce-b820-c4e571b71ecd", "eternal-dragon-kingdom", "Eternal Dragon Kingdom", new[]{"korenet-settlement-errors","korenet-vault-errors"}, new[]{"settlement.state.changed","royal.treasury.settled"}),
            new("dcbe7b37-fc2f-43ed-84d0-a76f07442697", "frontliners", "Frontliners", new[]{"korenet-payment-errors","korenet-settlement-errors"}, new[]{"korenet-infrastructure-events"}),
            new("dbaca42b-7731-49d7-a7f9-9a7f594e5443", "general-benjii", "General Benjii", new[]{"korenet-settlement-errors","korenet-compliance-errors"}, new[]{"settlement.route.decided"}),
            new("d1a90a20-592f-4c7b-887c-48c8b7cc8ebc", "hachiko", "Hachiko", new[]{"korenet-infrastructure-errors"}, new[]{"korenet-infrastructure-events"}),
            new("d6652e3d-9d78-4efd-b8a4-31233ba14c84", "hardkore-team", "HardKore Team", new[]{"korenet-payment-errors","korenet-settlement-errors"}, new[]{"korenet-infrastructure-events"}),
            new("4f057869-1c5c-4186-b116-658c6576bf17", "hummingbird", "Hummingbird", new[]{"korenet-infrastructure-errors"}, new[]{"korenet-infrastructure-events"}),
            new("cef5ab42-f3da-429e-b6d4-593c69a9946b", "inspector-gadget", "Inspector Gadget", new[]{"korenet-infrastructure-errors","korenet-compliance-errors"}, new[]{"korenet-infrastructure-events"}),
            new("2d8aff90-9a6d-4392-96d9-64a1a1a90f5e", "king-kong", "King Kong", new[]{"korenet-payment-errors","korenet-settlement-errors"}, new[]{"settlement.state.changed","liquidity.reservation.created"}),
            new("2a711324-b907-4c32-a794-05716a312528", "korehq", "KoreHQ", new[]{"korenet-infrastructure-errors"}, new[]{"korenet-infrastructure-events"}),
            new("bc9df930-089b-42ac-8eff-587c4005fcc9", "koremesh", "KoreMesh", new[]{"korenet-infrastructure-errors"}, new[]{"liquidity.snapshot.published"}),
            new("22db0c7d-6204-4c83-b06f-c972cc12dbf2", "korenet-fleet", "KoreNet Fleet Intel", new[]{"korenet-infrastructure-errors","korenet-settlement-errors","korenet-payment-errors"}, new[]{"korenet-fleet-events"}),
            new("dc26128c-8652-449b-8ae0-c8a96da59f10", "krypto", "Krypto", new[]{"korenet-infrastructure-errors"}, new[]{"korenet-infrastructure-events"}),
            new("9f15c904-0b62-4a46-94c6-02f7bf7b84a0", "lex", "Lex", new[]{"korenet-compliance-errors"}, new[]{"korenet-infrastructure-events"}),
            new("fde76c51-a003-4ab3-8396-f5b6f2a78c68", "livinci", "Livinci", new[]{"korenet-infrastructure-errors"}, new[]{"korenet-infrastructure-events"}),
            new("d5e29a3f-7c14-4b8e-a9f1-623d08b47e5c", "livinci-codex", "LiVinci Codex", new[]{"korenet-infrastructure-errors"}, new[]{"ml.model.trained","inference.fleet.scaled"}),
            new("2873d0d6-d8d5-4ef6-8ed7-5fadf627659d", "lord-vader", "Lord Vader", new[]{"korenet-payment-errors","korenet-vault-errors"}, new[]{"settlement.route.decided","settlement.state.changed"}),
            new("90719879-0221-4dfa-a94e-77c815b60b17", "mass", "MASS", new[]{"korenet-infrastructure-errors","korenet-payment-errors"}, new[]{"korenet-infrastructure-events"}),
            new("0058e9ee-5f40-426f-aa42-79a0c638a668", "quantum-satellite-mesh", "Quantum Satellite Mesh", new[]{"korenet-infrastructure-errors"}, new[]{"korenet-infrastructure-events"}),
            new("84e75303-7f8d-4f02-8f2d-09617fb86ac5", "sentinel", "Sentinel", new[]{"korenet-infrastructure-errors","korenet-vault-errors"}, new[]{"korenet-infrastructure-events"}),
            new("f974d3d5-87d9-451f-aba8-a8f32d641619", "sniff-sniff", "Sniff Sniff", new[]{"korenet-infrastructure-errors"}, new[]{"korenet-infrastructure-events"}),
            new("f57bb68d-3c80-47d4-8bf8-67f41acdb7fa", "sovereign-cloud", "Sovereign Cloud", new[]{"korenet-infrastructure-errors","korenet-vault-errors","korenet-settlement-errors"}, new[]{"agent-fleet-events","code.architecture.reviewed"}),
            new("f8b2d47c-39e1-4a6b-8c0f-5e92ad163b87", "the-commander", "The Commander", new[]{"korenet-infrastructure-errors","korenet-settlement-errors"}, new[]{"tactical.command.issued","sovereign.operation.executed"}),
            new("09f910fc-1190-45da-854f-573fd9894c8d", "the-dominatrix", "The Dominatrix", new[]{"korenet-compliance-errors"}, new[]{"korenet-infrastructure-events"}),
            new("9dc2eeb9-66ab-401b-85ec-69fb84ffb6f8", "the-jurist", "The Jurist", new[]{"korenet-compliance-errors"}, new[]{"korenet-infrastructure-events"}),
            new("7bbd0e8d-0e7f-41e1-9cfa-641900ff8309", "the-oracle", "The Oracle", new[]{"korenet-infrastructure-errors","korenet-payment-errors"}, new[]{"liquidity.snapshot.published"}),
            new("24168ede-0dcd-4775-8864-6aaecef9ddea", "the-scribe", "The Scribe", new[]{"korenet-compliance-errors","korenet-settlement-errors"}, new[]{"korenet-infrastructure-events"}),
            new("d8abfd49-8e59-4786-9dc5-326e63a60a85", "the-tart", "The Tart", new[]{"korenet-infrastructure-errors","korenet-payment-errors"}, new[]{"korenet-infrastructure-events"}),
        };
    }
}
=======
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
            new("8c8a3bd1-bb93-45a6-a495-380783e62b49", "bob-the-builder", "Bob The Builder", new[]{"korenet-infrastructure-errors"}, new[]{"korenet-infrastructure-events"}),
            new("4d21fe5a-6067-4915-b4f3-e51970bb85a5", "bryan-fury", "Bryan Fury", new[]{"korenet-infrastructure-errors","korenet-settlement-errors"}, new[]{"korenet-infrastructure-events"}),
            new("7432b262-e0b0-4e5e-9116-f932e20dbb62", "bunny", "Bunny", new[]{"korenet-infrastructure-errors"}, new[]{"korenet-infrastructure-events"}),
            new("a3f71c2e-85b4-4d9a-b6e3-721f08c94d5a", "captain-balto", "Captain Balto", new[]{"korenet-payment-errors","korenet-settlement-errors"}, new[]{"arctic.expedition.dispatched","frontier.treasury.settled"}),
            new("7fe6e5bd-446a-489b-ad75-c446ddbdba99", "captain-benton", "Captain Benton", new[]{"korenet-payment-errors","korenet-settlement-errors"}, new[]{"korenet-infrastructure-events"}),
            new("e3a7f2c1-9b4d-4e8f-b5c0-6d1a8e2f9c3b", "copilot-prime", "KoreNet Prime", new[]{"korenet-infrastructure-errors","korenet-vault-errors"}, new[]{"code.architecture.reviewed","deployment.pipeline.validated"}),
            new("6c72117b-24e4-41ce-b820-c4e571b71ecd", "eternal-dragon-kingdom", "Eternal Dragon Kingdom", new[]{"korenet-settlement-errors","korenet-vault-errors"}, new[]{"settlement.state.changed","royal.treasury.settled"}),
            new("dcbe7b37-fc2f-43ed-84d0-a76f07442697", "frontliners", "Frontliners", new[]{"korenet-payment-errors","korenet-settlement-errors"}, new[]{"korenet-infrastructure-events"}),
            new("dbaca42b-7731-49d7-a7f9-9a7f594e5443", "general-benjii", "General Benjii", new[]{"korenet-settlement-errors","korenet-compliance-errors"}, new[]{"settlement.route.decided"}),
            new("d1a90a20-592f-4c7b-887c-48c8b7cc8ebc", "hachiko", "Hachiko", new[]{"korenet-infrastructure-errors"}, new[]{"korenet-infrastructure-events"}),
            new("d6652e3d-9d78-4efd-b8a4-31233ba14c84", "hardkore-team", "HardKore Team", new[]{"korenet-payment-errors","korenet-settlement-errors"}, new[]{"korenet-infrastructure-events"}),
            new("4f057869-1c5c-4186-b116-658c6576bf17", "hummingbird", "Hummingbird", new[]{"korenet-infrastructure-errors"}, new[]{"korenet-infrastructure-events"}),
            new("cef5ab42-f3da-429e-b6d4-593c69a9946b", "inspector-gadget", "Inspector Gadget", new[]{"korenet-infrastructure-errors","korenet-compliance-errors"}, new[]{"korenet-infrastructure-events"}),
            new("2d8aff90-9a6d-4392-96d9-64a1a1a90f5e", "king-kong", "King Kong", new[]{"korenet-payment-errors","korenet-settlement-errors"}, new[]{"settlement.state.changed","liquidity.reservation.created"}),
            new("2a711324-b907-4c32-a794-05716a312528", "korehq", "KoreHQ", new[]{"korenet-infrastructure-errors"}, new[]{"korenet-infrastructure-events"}),
            new("bc9df930-089b-42ac-8eff-587c4005fcc9", "koremesh", "KoreMesh", new[]{"korenet-infrastructure-errors"}, new[]{"liquidity.snapshot.published"}),
            new("22db0c7d-6204-4c83-b06f-c972cc12dbf2", "korenet-fleet", "KoreNet Fleet Intel", new[]{"korenet-infrastructure-errors","korenet-settlement-errors","korenet-payment-errors"}, new[]{"korenet-fleet-events"}),
            new("dc26128c-8652-449b-8ae0-c8a96da59f10", "krypto", "Krypto", new[]{"korenet-infrastructure-errors"}, new[]{"korenet-infrastructure-events"}),
            new("9f15c904-0b62-4a46-94c6-02f7bf7b84a0", "lex", "Lex", new[]{"korenet-compliance-errors"}, new[]{"korenet-infrastructure-events"}),
            new("fde76c51-a003-4ab3-8396-f5b6f2a78c68", "livinci", "Livinci", new[]{"korenet-infrastructure-errors"}, new[]{"korenet-infrastructure-events"}),
            new("d5e29a3f-7c14-4b8e-a9f1-623d08b47e5c", "livinci-codex", "LiVinci Codex", new[]{"korenet-infrastructure-errors"}, new[]{"ml.model.trained","inference.fleet.scaled"}),
            new("2873d0d6-d8d5-4ef6-8ed7-5fadf627659d", "lord-vader", "Lord Vader", new[]{"korenet-payment-errors","korenet-vault-errors"}, new[]{"settlement.route.decided","settlement.state.changed"}),
            new("90719879-0221-4dfa-a94e-77c815b60b17", "mass", "MASS", new[]{"korenet-infrastructure-errors","korenet-payment-errors"}, new[]{"korenet-infrastructure-events"}),
            new("0058e9ee-5f40-426f-aa42-79a0c638a668", "quantum-satellite-mesh", "Quantum Satellite Mesh", new[]{"korenet-infrastructure-errors"}, new[]{"korenet-infrastructure-events"}),
            new("84e75303-7f8d-4f02-8f2d-09617fb86ac5", "sentinel", "Sentinel", new[]{"korenet-infrastructure-errors","korenet-vault-errors"}, new[]{"korenet-infrastructure-events"}),
            new("f974d3d5-87d9-451f-aba8-a8f32d641619", "sniff-sniff", "Sniff Sniff", new[]{"korenet-infrastructure-errors"}, new[]{"korenet-infrastructure-events"}),
            new("f57bb68d-3c80-47d4-8bf8-67f41acdb7fa", "sovereign-cloud", "Sovereign Cloud", new[]{"korenet-infrastructure-errors","korenet-vault-errors","korenet-settlement-errors"}, new[]{"agent-fleet-events","code.architecture.reviewed"}),
            new("f8b2d47c-39e1-4a6b-8c0f-5e92ad163b87", "the-commander", "The Commander", new[]{"korenet-infrastructure-errors","korenet-settlement-errors"}, new[]{"tactical.command.issued","sovereign.operation.executed"}),
            new("09f910fc-1190-45da-854f-573fd9894c8d", "the-dominatrix", "The Dominatrix", new[]{"korenet-compliance-errors"}, new[]{"korenet-infrastructure-events"}),
            new("9dc2eeb9-66ab-401b-85ec-69fb84ffb6f8", "the-jurist", "The Jurist", new[]{"korenet-compliance-errors"}, new[]{"korenet-infrastructure-events"}),
            new("7bbd0e8d-0e7f-41e1-9cfa-641900ff8309", "the-oracle", "The Oracle", new[]{"korenet-infrastructure-errors","korenet-payment-errors"}, new[]{"liquidity.snapshot.published"}),
            new("24168ede-0dcd-4775-8864-6aaecef9ddea", "the-scribe", "The Scribe", new[]{"korenet-compliance-errors","korenet-settlement-errors"}, new[]{"korenet-infrastructure-events"}),
            new("d8abfd49-8e59-4786-9dc5-326e63a60a85", "the-tart", "The Tart", new[]{"korenet-infrastructure-errors","korenet-payment-errors"}, new[]{"korenet-infrastructure-events"}),
        };
    }
}
>>>>>>> 989f7404b28e7ebc0364227178245b80884a3295
