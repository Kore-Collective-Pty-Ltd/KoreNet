#!/bin/bash
# Create all 11 UFG module directories in parallel

set -e

MODULES=(
  "UFG"
  "ULL"
  "LiquidityCard"
  "CardProcessor"
  "CardTokenVault"
  "Escrow"
  "UCC"
  "Tokenization"
  "FX"
  "OnOffRamp"
  "KCSA"
)

echo "Creating 11 UFG modules in parallel..."

for module in "${MODULES[@]}"; do
  (
    MODULE_DIR="${module}.Module"
    echo "Creating ${MODULE_DIR}..."
    
    mkdir -p "${MODULE_DIR}"/{Controllers,Services,Models,Protos,Configuration}
    
    # Create .csproj file
    cat > "${MODULE_DIR}/${module}.Module.csproj" << EOF
<Project Sdk="Microsoft.NET.Sdk.Web">
  <PropertyGroup>
    <TargetFramework>net9.0</TargetFramework>
    <Nullable>enable</Nullable>
    <ImplicitUsings>enable</ImplicitUsings>
    <DockerDefaultTargetOS>Linux</DockerDefaultTargetOS>
    <DockerfileContext>.</DockerfileContext>
  </PropertyGroup>

  <ItemGroup>
    <PackageReference Include="Grpc.AspNetCore" Version="2.63.0" />
    <PackageReference Include="Microsoft.AspNetCore.Authentication.JwtBearer" Version="9.0.0" />
<<<<<<< origin/main
    <PackageReference Include="Npgsql.EntityFrameworkCore.PostgreSQL" Version="9.0.0" />
=======
    <PackageReference Include="Microsoft.EntityFrameworkCore.SqlServer" Version="9.0.0" />
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
    <PackageReference Include="RabbitMQ.Client" Version="6.8.1" />
    <PackageReference Include="StackExchange.Redis" Version="2.8.0" />
    <PackageReference Include="Azure.Identity" Version="1.12.0" />
    <PackageReference Include="Azure.Security.KeyVault.Secrets" Version="4.6.0" />
  </ItemGroup>

  <ItemGroup>
    <ProjectReference Include="../Common.Fabric/Common.Fabric.csproj" />
  </ItemGroup>
</Project>
EOF

    # Create Program.cs
    cat > "${MODULE_DIR}/Program.cs" << 'EOF'
using Microsoft.AspNetCore.Authentication.JwtBearer;
using Microsoft.IdentityModel.Tokens;
using System.Text;

var builder = WebApplication.CreateBuilder(args);

// Add services
builder.Services.AddControllers();
builder.Services.AddGrpc();
builder.Services.AddEndpointsApiExplorer();
builder.Services.AddSwaggerGen();

// JWT Authentication
var jwtSecret = builder.Configuration["JWT:SecretKey"]
    ?? System.Environment.GetEnvironmentVariable("JWT_SECRET")
    ?? throw new InvalidOperationException("JWT_SECRET env var is required (W26 — no hardcoded fallback)");
builder.Services.AddAuthentication(JwtBearerDefaults.AuthenticationScheme)
    .AddJwtBearer(options =>
    {
        options.TokenValidationParameters = new TokenValidationParameters
        {
            ValidateIssuer = true,
            ValidateAudience = true,
            ValidateLifetime = true,
            ValidateIssuerSigningKey = true,
            ValidIssuer = "korenet.cloud",
            ValidAudience = "api.korenet.cloud",
            IssuerSigningKey = new SymmetricSecurityKey(Encoding.UTF8.GetBytes(jwtSecret))
        };
    });

var app = builder.Build();

if (app.Environment.IsDevelopment())
{
    app.UseSwagger();
    app.UseSwaggerUI();
}

app.UseAuthentication();
app.UseAuthorization();
app.MapControllers();
app.MapGrpcService<HealthService>();

app.Run();

// Health check service
public class HealthService : Grpc.Health.V1.Health.HealthBase
{
    public override Task<Grpc.Health.V1.HealthCheckResponse> Check(
        Grpc.Health.V1.HealthCheckRequest request,
        Grpc.Core.ServerCallContext context)
    {
        return Task.FromResult(new Grpc.Health.V1.HealthCheckResponse
        {
            Status = Grpc.Health.V1.HealthCheckResponse.Types.ServingStatus.Serving
        });
    }
}
EOF

    # Create Dockerfile
    cat > "${MODULE_DIR}/Dockerfile" << 'EOF'
FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS base
WORKDIR /app
EXPOSE 80
EXPOSE 443
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src
COPY . .
RUN dotnet restore
RUN dotnet build -c Release -o /app/build

FROM build AS publish
RUN dotnet publish -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "${module}.Module.dll"]
EOF

    # Create appsettings.json
    cat > "${MODULE_DIR}/appsettings.json" << EOF
{
  "Logging": {
    "LogLevel": {
      "Default": "Information",
      "Microsoft.AspNetCore": "Warning"
    }
  },
  "AllowedHosts": "*",
  "ConnectionStrings": {
<<<<<<< origin/main
    "Fabric": "Host=fabric-data;Port=5432;Database=korenet;Username=korenet;Password=\${DB_PASSWORD}"
=======
    "FabricDb": "\${ConnectionStrings__FabricDb}"
>>>>>>> e825439803fa980310c513c4d8e9dcba54a47a0f
  },
  "JWT": {
    "SecretKey": "\${JWT_SECRET}",
    "Issuer": "korenet.cloud",
    "Audience": "api.korenet.cloud"
  },
  "RabbitMQ": {
    "Host": "rabbitmq",
    "Port": 5672,
    "Username": "korenet",
    "Password": "\${RABBITMQ_PASSWORD}"
  },
  "Redis": {
    "ConnectionString": "korenet-redis.redis.cache.windows.net:6380,password=\${REDIS_PASSWORD},ssl=True,abortConnect=False"
  },
  "Fabric": {
    "GrpcEndpoint": "http://fabric-grpc.korenet-prod.svc.cluster.local:50051"
  }
}
EOF

    echo "✓ Created ${MODULE_DIR}"
  ) &
done

# Wait for all background jobs to complete
wait

echo "✓ All 11 UFG modules created successfully!"
