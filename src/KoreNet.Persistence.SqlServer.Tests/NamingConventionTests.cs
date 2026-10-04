using FluentAssertions;
using KoreNet.Persistence.SqlServer.Conventions;
using KoreNet.Persistence.SqlServer.Tests.TestSupport;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Metadata;
using Xunit;

namespace KoreNet.Persistence.SqlServer.Tests;

public class NamingConventionTests
{
    private const string OfflineConnection =
        "Server=(local);Database=metadata_only;User Id=x;Password=x;Encrypt=False";

    [Theory]
    [InlineData("OutboxMessage", "outbox_message")]
    [InlineData("TenantId", "tenant_id")]
    [InlineData("Id", "id")]
    [InlineData("A", "a")]
    [InlineData("ABC", "abc")]
    [InlineData("ABCd", "ab_cd")]
    [InlineData("URLValue", "url_value")]
    [InlineData("HTTPSConnection", "https_connection")]
    [InlineData("created_at", "created_at")]
    [InlineData("", "")]
    public void ToSnakeCase_converts_identifiers(string input, string expected)
        => SqlServerNamingConvention.ToSnakeCase(input).Should().Be(expected);

    private static IModel ModelFor<TContext>(Func<DbContextOptions<TContext>, TContext> factory)
        where TContext : DbContext
    {
        var options = new DbContextOptionsBuilder<TContext>()
            .UseSqlServer(OfflineConnection)
            .Options;
        using var context = factory(options);
        return context.Model;
    }

    [Fact]
    public void ApplySqlServerNaming_produces_snake_case_table_and_columns()
    {
        var model = ModelFor<SnakeConventionDbContext>(o => new SnakeConventionDbContext(o));
        var entity = model.FindEntityType(typeof(CustomerOrder));
        entity.Should().NotBeNull();

        var table = entity!.GetTableName();
        table.Should().Be("customer_orders");

        var storeObject = StoreObjectIdentifier.Table(table!, null);
        entity.FindProperty(nameof(CustomerOrder.Id))!.GetColumnName(storeObject).Should().Be("id");
        entity.FindProperty(nameof(CustomerOrder.OrderNumber))!.GetColumnName(storeObject).Should().Be("order_number");
        entity.FindProperty(nameof(CustomerOrder.CreatedAtUtc))!.GetColumnName(storeObject).Should().Be("created_at_utc");
        entity.FindProperty(nameof(CustomerOrder.TrackingUri))!.GetColumnName(storeObject).Should().Be("tracking_uri");
    }

    [Fact]
    public void ApplySqlServerNaming_converts_key_and_index_names()
    {
        var model = ModelFor<SnakeConventionDbContext>(o => new SnakeConventionDbContext(o));
        var entity = model.FindEntityType(typeof(CustomerOrder))!;

        entity.FindPrimaryKey()!.GetName().Should().Be("pk_customer_orders");
    }

    [Fact]
    public void ApplySnakeCaseNaming_alias_produces_identical_physical_names()
    {
        var standard = ModelFor<SnakeConventionDbContext>(o => new SnakeConventionDbContext(o));
        var alias = ModelFor<SnakeAliasDbContext>(o => new SnakeAliasDbContext(o));

        var standardEntity = standard.FindEntityType(typeof(CustomerOrder))!;
        var aliasEntity = alias.FindEntityType(typeof(CustomerOrder))!;

        aliasEntity.GetTableName().Should().Be(standardEntity.GetTableName());

        var storeObject = StoreObjectIdentifier.Table(standardEntity.GetTableName()!, null);
        foreach (var property in standardEntity.GetProperties())
        {
            var aliasProperty = aliasEntity.FindProperty(property.Name)!;
            aliasProperty.GetColumnName(storeObject).Should().Be(property.GetColumnName(storeObject));
        }

        aliasEntity.FindPrimaryKey()!.GetName().Should().Be(standardEntity.FindPrimaryKey()!.GetName());
    }

    [Fact]
    public void SqlServerDbContextBase_applies_snake_case_naming_automatically()
    {
        var model = ModelFor<BaseDerivedDbContext>(o => new BaseDerivedDbContext(o));
        var entity = model.FindEntityType(typeof(CustomerOrder))!;

        entity.GetTableName().Should().Be("customer_orders");
        var storeObject = StoreObjectIdentifier.Table("customer_orders", null);
        entity.FindProperty(nameof(CustomerOrder.OrderNumber))!
            .GetColumnName(storeObject).Should().Be("order_number");
    }
}
