using Microsoft.AspNetCore.Mvc;
using System.Text.Json;

var builder = WebApplication.CreateBuilder(args);

builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen();
builder.Services.AddSingleton<RegulatoryDataService>();

var app = builder.Build();

app.UseSwagger();
app.UseSwaggerUI();

app.MapGet("/health", () => Results.Ok(new { status = "healthy", timestamp = DateTime.UtcNow }));

app.MapGet("/api/v1/restrictions/active", async (
    [FromQuery] string? entityId,
    [FromServices] RegulatoryDataService service,
    HttpContext context) =>
{
    var host = context.Request.Host.Host;
    var subdomain = host.Split('.')[0].ToUpperInvariant();
    
    // Map hostnames to database source names
    var source = subdomain switch
    {
        "PBOC" => "PBOC_DATASTORE",
        "CBUAE" => "CBUAE_DATASTORE",
        "DEUTSCHEBANK" => "DEUTSCHE_DATASTORE",
        "BUNDESBANK" => "BUNDESBANK_DATASTORE",
        "BOE" => "BOE_DATASTORE",
        "BARCLAYS" => "BARCLAYS_DATASTORE",
        "ECB" => "ECB_DATASTORE",
        "FED" => "FED_DATASTORE",
        _ => subdomain
    };
    
    var restrictions = await service.GetRestrictionsAsync(source, entityId);
    return Results.Ok(restrictions);
});

app.MapGet("/api/v1/sanctions/active", async (
    [FromQuery] string? entityId,
    [FromServices] RegulatoryDataService service) =>
{
    var restrictions = await service.GetRestrictionsAsync("OFAC", entityId);
    return Results.Ok(restrictions);
});

app.Run();

public class RegulatoryRestriction
{
    public string RestrictionId { get; set; } = Guid.NewGuid().ToString();
    public string? EntityId { get; set; }
    public string? EntityName { get; set; }
    public string? RestrictionType { get; set; }
    public string? Reason { get; set; }
    public DateTime CreatedAt { get; set; } = DateTime.UtcNow;
    public string? RegulatoryReference { get; set; }
    public string? SanctionsProgram { get; set; }
    public string? FedwireRef { get; set; }
    public DateTime? SlaDeadline { get; set; }
    public string? Source { get; set; }
    public string? ReportingEntityName { get; set; }
    public string? TargetEntityName { get; set; }
    public string? ReferenceEntityName { get; set; }
    public string? ReportedBy { get; set; }
}

public class RegulatoryDataService
{
    private readonly IConfiguration _configuration;
    private readonly ILogger<RegulatoryDataService> _logger;

    public RegulatoryDataService(IConfiguration configuration, ILogger<RegulatoryDataService> logger)
    {
        _configuration = configuration;
        _logger = logger;
    }

    public async Task<List<RegulatoryRestriction>> GetRestrictionsAsync(string source, string? entityId)
    {
        var restrictions = new List<RegulatoryRestriction>();
        
        try
        {
            var connectionString = _configuration.GetConnectionString("PostgreSQL") 
                ?? Environment.GetEnvironmentVariable("POSTGRESQL_CONNECTION_STRING");
            
            if (!string.IsNullOrEmpty(connectionString))
            {
                using var conn = new Npgsql.NpgsqlConnection(connectionString);
                await conn.OpenAsync();
                
                var query = @"
                    SELECT restriction_id, entity_id, restriction_type, reason, created_at, 
                           regulatory_reference, sanctions_program, fedwire_ref, sla_deadline, source,
                           entity_name, reporting_entity_name, target_entity_name, reference_entity_name, reported_by
                    FROM regulatory_restrictions 
                    WHERE source = @source AND is_active = true";
                
                if (!string.IsNullOrEmpty(entityId))
                {
                    query += " AND entity_id = @entityId";
                }
                
                using var cmd = new Npgsql.NpgsqlCommand(query, conn);
                cmd.Parameters.AddWithValue("@source", source);
                if (!string.IsNullOrEmpty(entityId))
                {
                    cmd.Parameters.AddWithValue("@entityId", entityId);
                }
                
                using var reader = await cmd.ExecuteReaderAsync();
                while (await reader.ReadAsync())
                {
                    restrictions.Add(new RegulatoryRestriction
                    {
                        RestrictionId = reader.GetGuid(0).ToString(),
                        EntityId = reader.IsDBNull(1) ? null : reader.GetString(1),
                        RestrictionType = reader.IsDBNull(2) ? null : reader.GetString(2),
                        Reason = reader.IsDBNull(3) ? null : reader.GetString(3),
                        CreatedAt = reader.GetDateTime(4),
                        RegulatoryReference = reader.IsDBNull(5) ? null : reader.GetString(5),
                        SanctionsProgram = reader.IsDBNull(6) ? null : reader.GetString(6),
                        FedwireRef = reader.IsDBNull(7) ? null : reader.GetString(7),
                        SlaDeadline = reader.IsDBNull(8) ? null : reader.GetDateTime(8),
                        Source = source,
                        EntityName = reader.IsDBNull(10) ? null : reader.GetString(10),
                        ReportingEntityName = reader.IsDBNull(11) ? null : reader.GetString(11),
                        TargetEntityName = reader.IsDBNull(12) ? null : reader.GetString(12),
                        ReferenceEntityName = reader.IsDBNull(13) ? null : reader.GetString(13),
                        ReportedBy = reader.IsDBNull(14) ? null : reader.GetString(14)
                    });
                }
                
                _logger.LogInformation("REGULATORY_GATEWAY: Retrieved {Count} restrictions from {Source} database", 
                    restrictions.Count, source);
            }
            else
            {
                _logger.LogWarning("REGULATORY_GATEWAY: No database connection configured for {Source}, returning empty", source);
            }
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "REGULATORY_GATEWAY: Error querying {Source} restrictions", source);
        }
        
        return restrictions;
    }
}
