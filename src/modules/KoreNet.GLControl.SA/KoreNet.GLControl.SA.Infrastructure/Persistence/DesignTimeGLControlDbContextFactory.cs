using System;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace KoreNet.GLControl.SA.Infrastructure.Persistence;

public class DesignTimeGLControlDbContextFactory : IDesignTimeDbContextFactory<GLControlDbContext>
{
    public GLControlDbContext CreateDbContext(string[] args)
    {
        var cs = Environment.GetEnvironmentVariable("GLControl_SA_DB_CONNECTION")
                 ?? $"Host={Environment.GetEnvironmentVariable("POSTGRES_HOST") ?? "korenetprog.postgres.database.azure.com"};Database=korenet_glcontrol;Username={Environment.GetEnvironmentVariable("POSTGRES_USER") ?? "korenetadmin"};Password={Environment.GetEnvironmentVariable("POSTGRES_PASSWORD") ?? "S!exy!@#12345"};SSL Mode=Require;Trust Server Certificate=true";
        var opts = new DbContextOptionsBuilder<GLControlDbContext>()
            .UseNpgsql(cs)
            .Options;
        return new GLControlDbContext(opts);
    }
}
