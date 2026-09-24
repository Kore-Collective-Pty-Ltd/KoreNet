using System.Text.Json;
using KoreNet.GenesisFinalization.Core.Entities;
using KoreNet.GenesisFinalization.Core.Enums;
using KoreNet.GenesisFinalization.Core.Interfaces;
using Microsoft.Extensions.Logging;

namespace KoreNet.GenesisFinalization.Application.Executors;

/// <summary>
/// Section 3 — Account Structure Provisioning.
/// Creates Stanlib account topology across all classes and currencies.
/// </summary>
public sealed class S03_AccountStructureExecutor : ISectionExecutor
{
    public GenesisSection Section => GenesisSection.AccountStructureProvisioning;
    public int Order => 3;

    private readonly IAccountRepository _accountRepo;
    private readonly IGenesisAuditRepository _auditRepo;
    private readonly ILogger<S03_AccountStructureExecutor> _logger;

    public S03_AccountStructureExecutor(
        IAccountRepository accountRepo,
        IGenesisAuditRepository auditRepo,
        ILogger<S03_AccountStructureExecutor> logger)
    {
        _accountRepo = accountRepo;
        _auditRepo = auditRepo;
        _logger = logger;
    }

    public async Task<SectionExecutionResult> ExecuteAsync(GenesisExecutionContext context, CancellationToken ct = default)
    {
        _logger.LogInformation("Section 3: Provisioning account structure for STANLIB");

        // Idempotent: check if accounts already exist
        var existing = await _accountRepo.GetByInstitutionIdAsync(context.InstitutionId, ct);
        if (existing.Count > 0)
        {
            _logger.LogInformation("Accounts already provisioned: {Count}", existing.Count);
            foreach (var acct in existing)
                context.AccountIds[$"{acct.AccountClass}_{acct.Currency}"] = acct.Id;

            return new SectionExecutionResult
            {
                Section = Section,
                Status = SectionStatus.Completed,
                EntitiesCreated = 0,
                EntitiesUpdated = 0,
                DetailJson = JsonSerializer.Serialize(new { existingCount = existing.Count, action = "already_exists" })
            };
        }

        var accountClasses = Enum.GetValues<AccountClass>();
        var currencies = Enum.GetValues<CurrencyCode>();
        var accounts = new List<AccountRecord>();

        foreach (var accountClass in accountClasses)
        {
            foreach (var currency in currencies)
            {
                var label = $"STANLIB_{accountClass}_{currency}";
                var account = AccountRecord.Create(
                    context.TenantId,
                    context.InstitutionId,
                    accountClass,
                    currency,
                    label);

                account.AssignSignatory(context.SignatoryId);
                accounts.Add(account);
                context.AccountIds[$"{accountClass}_{currency}"] = account.Id;
            }
        }

        await _accountRepo.AddRangeAsync(accounts, ct);
        await _accountRepo.SaveChangesAsync(ct);

        // Audit
        await _auditRepo.AddAsync(GenesisAuditEntry.Create(
            context.TenantId, context.RunId, Section,
            "AccountsProvisioned", "AccountRecord", null,
            $"STANLIB_{accounts.Count}_accounts", true,
            JsonSerializer.Serialize(new
            {
                totalAccounts = accounts.Count,
                classes = accountClasses.Select(c => c.ToString()).ToArray(),
                currencies = currencies.Select(c => c.ToString()).ToArray()
            }),
            context.CorrelationId), ct);
        await _auditRepo.SaveChangesAsync(ct);

        _logger.LogInformation("Section 3 complete: {Count} accounts provisioned", accounts.Count);

        return new SectionExecutionResult
        {
            Section = Section,
            Status = SectionStatus.Completed,
            EntitiesCreated = accounts.Count,
            DetailJson = JsonSerializer.Serialize(new
            {
                totalAccounts = accounts.Count,
                classes = accountClasses.Length,
                currencies = currencies.Length
            })
        };
    }
}
