using Rtn.Module.Models;

namespace Rtn.Module.Topology
{
    /// <summary>One registered rail and the terminal nodes allowed to settle on it.</summary>
    public sealed class RailSpec
    {
        public required string Name { get; init; }
        public required IReadOnlySet<string> Currencies { get; init; }
        public HashSet<string> Members { get; } = new(StringComparer.OrdinalIgnoreCase);
    }

    /// <summary>
    /// Rail topology registry. Enforces the disconnected-node rule: every
    /// consecutive pair of declared terminal hops must share a registered rail
    /// that can carry the settlement currency. A Fedwire terminal injected into
    /// a SAMOS ZAR chain fails here — FEDWIRE cannot carry ZAR.
    /// </summary>
    public sealed class RailTopology
    {
        private readonly Dictionary<string, RailSpec> _rails = new();

        public void RegisterRail(string name, IEnumerable<string> currencies,
                                 IEnumerable<string> members)
        {
            var spec = new RailSpec
            {
                Name = name,
                Currencies = new HashSet<string>(currencies, StringComparer.OrdinalIgnoreCase)
            };
            foreach (var m in members) spec.Members.Add(m);
            _rails[name] = spec;
        }

        public IReadOnlyList<string> RailsOf(string terminalId) =>
            _rails.Values.Where(r => r.Members.Contains(terminalId))
                         .Select(r => r.Name).ToList();

        public string? ConnectingRail(string a, string b, string currency) =>
            _rails.Values.FirstOrDefault(r =>
                r.Members.Contains(a) && r.Members.Contains(b) &&
                r.Currencies.Contains(currency))?.Name;

        public bool RailCarries(string railName, string currency) =>
            _rails.TryGetValue(railName, out var spec) && spec.Currencies.Contains(currency);

        /// <summary>Throws RtnTopologyException on a disconnected sequence.</summary>
        public void ValidateHops(IReadOnlyList<string> hops, string currency)
        {
            if (hops.Count < 2) return;
            foreach (var node in hops)
            {
                if (RailsOf(node).Count == 0)
                    throw new RtnTopologyException(
                        $"unregistered terminal node in settlement sequence: {node}");
            }
            for (var i = 0; i + 1 < hops.Count; i++)
            {
                var a = hops[i];
                var b = hops[i + 1];
                if (ConnectingRail(a, b, currency) is null)
                    throw new RtnTopologyException(
                        $"disconnected rail terminal node: {a} -> {b} shares no rail " +
                        $"carrying {currency} (a on [{string.Join(",", RailsOf(a))}], " +
                        $"b on [{string.Join(",", RailsOf(b))}])");
            }
        }
    }

    public sealed class RtnTopologyException : Exception
    {
        public RtnTopologyException(string message) : base(message) { }
    }
}
