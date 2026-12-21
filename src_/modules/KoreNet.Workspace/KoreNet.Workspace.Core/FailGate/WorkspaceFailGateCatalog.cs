using System.Reflection;
using System.Text.RegularExpressions;

namespace KoreNet.Workspace.Core.FailGate;

public static class WorkspaceFailGateCatalog
{
    private static readonly Regex FailGatePattern = new(
        "^FG-WS-[A-Z]+-\\d{3}$",
        RegexOptions.Compiled | RegexOptions.CultureInvariant);

    public static IReadOnlyList<string> GetAllCodes()
    {
        return typeof(WorkspaceFailGateCodes)
            .GetFields(BindingFlags.Public | BindingFlags.Static | BindingFlags.FlattenHierarchy)
            .Where(f => f is { IsLiteral: true, IsInitOnly: false } && f.FieldType == typeof(string))
            .Select(f => (string)f.GetRawConstantValue()!)
            .OrderBy(v => v, StringComparer.Ordinal)
            .ToArray();
    }

    public static void ValidateOrThrow(string correlationId)
    {
        var allCodes = GetAllCodes();

        var duplicates = allCodes
            .GroupBy(c => c, StringComparer.Ordinal)
            .Where(g => g.Count() > 1)
            .Select(g => g.Key)
            .OrderBy(v => v, StringComparer.Ordinal)
            .ToArray();

        if (duplicates.Length > 0)
        {
            throw new WorkspaceFailGateException(
                WorkspaceFailGateCodes.DuplicateFailGateCode,
                $"Duplicate failgate code(s) found: {string.Join(",", duplicates)}",
                correlationId,
                503,
                "CRITICAL");
        }

        var invalid = allCodes
            .Where(c => !FailGatePattern.IsMatch(c))
            .OrderBy(v => v, StringComparer.Ordinal)
            .ToArray();

        if (invalid.Length > 0)
        {
            throw new WorkspaceFailGateException(
                WorkspaceFailGateCodes.InvalidFailGateCatalog,
                $"Invalid failgate code format(s): {string.Join(",", invalid)}",
                correlationId,
                503,
                "CRITICAL");
        }
    }
}