using System.Security.Cryptography;
using System.Text.Json;
using System.Text.Json.Serialization;
using KoreOps.PNR.Module.Models;

namespace KoreOps.PNR.Module.Services;

public interface IEmergencyPayrollRosterLoader
{
    Task<(EmergencyPayrollRosterFile Roster, string Sha256Hex)> LoadAndHashAsync(string encryptedRosterPath, CancellationToken ct);
}

public sealed class EmergencyPayrollRosterLoader : IEmergencyPayrollRosterLoader
{
    private static readonly JsonSerializerOptions JsonOptions = new()
    {
        PropertyNameCaseInsensitive = true,
        NumberHandling = JsonNumberHandling.AllowReadingFromString,
        Converters = { new JsonStringEnumConverter(JsonNamingPolicy.CamelCase, allowIntegerValues: true) }
    };

    public async Task<(EmergencyPayrollRosterFile Roster, string Sha256Hex)> LoadAndHashAsync(
        string encryptedRosterPath,
        CancellationToken ct)
    {
        if (string.IsNullOrWhiteSpace(encryptedRosterPath))
            throw new InvalidOperationException("Encrypted roster path is required.");

        var path = Path.GetFullPath(encryptedRosterPath);
        if (!File.Exists(path))
            throw new FileNotFoundException($"Payroll roster not found: {path}");

        await using var stream = File.OpenRead(path);
        var hash = await SHA256.HashDataAsync(stream, ct);
        var sha256Hex = Convert.ToHexString(hash).ToLowerInvariant();

        stream.Position = 0;
        var roster = await JsonSerializer.DeserializeAsync<EmergencyPayrollRosterFile>(stream, JsonOptions, ct)
            ?? throw new InvalidOperationException("Roster JSON is empty or invalid.");

        if (roster.Employees.Count == 0)
            throw new InvalidOperationException("Roster contains no employees.");

        foreach (var line in roster.Employees)
        {
            if (string.IsNullOrWhiteSpace(line.BeneficiaryId))
                throw new InvalidOperationException("Roster line missing BeneficiaryId.");
            if (line.Amount <= 0)
                throw new InvalidOperationException($"Invalid amount for {line.BeneficiaryId}.");
            if (string.IsNullOrWhiteSpace(line.Currency))
                throw new InvalidOperationException($"Missing currency for {line.BeneficiaryId}.");
        }

        return (roster, sha256Hex);
    }
}
