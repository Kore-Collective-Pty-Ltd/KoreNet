using Microsoft.EntityFrameworkCore;
using System.Runtime.CompilerServices;
using Microsoft.Extensions.Configuration;
using Microsoft.Extensions.DependencyInjection;
using UniversalOnboarding.Module.Data;
using UniversalOnboarding.Module.Engines;
using UniversalOnboarding.Module.Entities;
using UniversalOnboarding.Module.Seeding;
using Xunit;

namespace UniversalOnboarding.Module.Tests;

public sealed class CatalogueStartupTests
{
    [Fact]
    public void SqlModelIncludesTheShippedTemplateParentConstraint()
    {
        using var db = new OnboardingDbContext(new DbContextOptionsBuilder<OnboardingDbContext>()
            .UseSqlServer("Server=localhost;Database=ModelOnly;Integrated Security=true;Encrypt=true").Options);
        var entity = db.Model.FindEntityType(typeof(TemplateEntity))!;
        var parent = Assert.Single(entity.GetForeignKeys());
        Assert.Equal("FK_templates_parent", parent.GetConstraintName());
        Assert.Equal(nameof(TemplateEntity.ParentTemplateKey), Assert.Single(parent.Properties).Name);
        Assert.Equal(nameof(TemplateEntity.TemplateKey), Assert.Single(parent.PrincipalKey.Properties).Name);
        Assert.Equal(DeleteBehavior.Restrict, parent.DeleteBehavior);
    }

    [Fact]
    public void DefaultSettingsDoNotShadowEnvironmentSqlConfiguration()
    {
        var root = RepositoryRoot();
        var configuration = new ConfigurationBuilder()
            .AddJsonFile(Path.Combine(root, "UniversalOnboarding.Module", "appsettings.json")).Build();
        Assert.Null(configuration.GetConnectionString("OnboardingSqlDb"));
    }

    [Fact]
    public void SeedTemplatesHaveNoMissingParentsOrInheritanceCycles()
    {
        var templates = CatalogueSeed.Templates().ToDictionary(template => template.TemplateKey);
        foreach (var template in templates.Values)
        {
            var seen = new HashSet<string>(StringComparer.Ordinal) { template.TemplateKey };
            var parent = template.ParentTemplateKey;
            while (parent is not null)
            {
                Assert.True(templates.ContainsKey(parent), $"Missing parent template: {parent}");
                Assert.True(seen.Add(parent), $"Template inheritance cycle at: {parent}");
                parent = templates[parent].ParentTemplateKey;
            }
        }
    }

    [AzureSqlFact]
    public async Task CatalogueSeedsOnRealSqlServerWithParentForeignKeysAndIsRerunnable()
    {
        await using var sql = await AzureSqlTestDatabase.CreateAsync("KoreNetCatalogueTest");
        var services = new ServiceCollection();
        services.AddLogging();
        services.AddDbContext<OnboardingDbContext>(options => options.UseSqlServer(sql.ConnectionString));
        services.AddSingleton<DsmHasher>();
        var configuration = new ConfigurationBuilder().AddInMemoryCollection(
            new Dictionary<string, string?> { ["Onboarding:EnsureSchemaOnStartup"] = "true" }).Build();
        using var provider = services.BuildServiceProvider();
        await using var scope = provider.CreateAsyncScope();
        var db = scope.ServiceProvider.GetRequiredService<OnboardingDbContext>();
        var seeder = new CatalogueSeedService(provider, configuration,
            provider.GetRequiredService<Microsoft.Extensions.Logging.ILogger<CatalogueSeedService>>());
        await seeder.StartAsync(CancellationToken.None);
        var expected = CatalogueSeed.Templates().Count();
        Assert.Equal(expected, await db.Templates.CountAsync());
        Assert.Equal(0, await db.Templates.CountAsync(child => child.ParentTemplateKey != null &&
            !db.Templates.Any(parent => parent.TemplateKey == child.ParentTemplateKey)));
        await seeder.StartAsync(CancellationToken.None);
        Assert.Equal(expected, await db.Templates.CountAsync());
    }

    private static string RepositoryRoot([CallerFilePath] string sourceFile = "")
    {
        var sourceDirectory = Path.GetDirectoryName(sourceFile);
        var directory = new DirectoryInfo(sourceDirectory ?? AppContext.BaseDirectory);
        while (directory is not null)
        {
            if (File.Exists(Path.Combine(directory.FullName, "UniversalOnboarding.Module", "appsettings.json")))
                return directory.FullName;
            directory = directory.Parent;
        }
        throw new InvalidOperationException("Repository settings were not found for the startup regression test.");
    }
}
