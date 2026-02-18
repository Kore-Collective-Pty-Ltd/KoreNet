using System;
using Microsoft.EntityFrameworkCore;
using Microsoft.EntityFrameworkCore.Design;

namespace KoreNet.GLControl.SA.Infrastructure.Persistence;

public class DesignTimeGLControlDbContextFactory : IDesignTimeDbContextFactory<GLControlDbContext>
{
    public GLControlDbContext CreateDbContext(string[] args)
    {
        var cs = Environment.GetEnvironmentVariable("GLControl_SA_DB_CONNECTION")
                 ?? Environment.GetEnvironmentVariable("POSTGRES_CONNECTION_STRING")
                 ?? throw new InvalidOperationException("PRODUCTION ENFORCEMENT: Set GLControl_SA_DB_CONNECTION or POSTGRES_CONNECTION_STRING for EF migrations.")POSTGRES_USER") ?? "bryanadmin"};Password={Environment.GetEnvironmentVariable("POSTGRES_PASSWORD") ?? "S!exy!@#12345"};SSL Mode=Require;Trust Server Certificate=true";
        var opts = new DbContextOptionsBuilder<GLControlDbContext>()
            .UseNpgsql(cs)
            .Options;
        return new GLControlDbContext(opts);
    }
}
