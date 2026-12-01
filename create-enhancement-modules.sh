#!/bin/bash


set -e

# W26 credential scrub: JWT signing secret must come from env / Key Vault —
# never a literal. Fail closed when unset.
: "${KORENET_JWT_SECRET:?KORENET_JWT_SECRET env var is required (W26 - no hardcoded fallback)}"
JWT_SECRET="${JWT_SECRET:-$KORENET_JWT_SECRET}"

REPO_ROOT="/home/ubuntu/repos/KoreNet"
cd "$REPO_ROOT"

echo "======================================"
echo "Creating Enhancement Modules"
echo "Version: 7.7.7"
echo "======================================"

create_module_files() {
    local MODULE_NAME=$1
    local PORT=$2
    
    cat > "$MODULE_NAME/$MODULE_NAME.csproj" <<EOF
<Project Sdk="Microsoft.NET.Sdk.Web">
  <PropertyGroup>
    <TargetFramework>net9.0</TargetFramework>
    <Nullable>enable</Nullable>
    <ImplicitUsings>enable</ImplicitUsings>
  </PropertyGroup>

  <ItemGroup>
    <PackageReference Include="Microsoft.AspNetCore.Authentication.JwtBearer" Version="9.0.0" />
    <PackageReference Include="Microsoft.AspNetCore.OpenApi" Version="9.0.0" />
    <PackageReference Include="Swashbuckle.AspNetCore" Version="7.2.0" />
    <PackageReference Include="Grpc.AspNetCore" Version="2.66.0" />
    <PackageReference Include="Azure.AI.OpenAI" Version="2.1.0" />
    <PackageReference Include="Azure.Identity" Version="1.13.1" />
  </ItemGroup>
</Project>
EOF

    cat > "$MODULE_NAME/Dockerfile" <<EOF
FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS base
WORKDIR /app
EXPOSE $PORT

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src
COPY ["$MODULE_NAME.csproj", "./"]
RUN dotnet restore "./$MODULE_NAME.csproj"
COPY . .
RUN dotnet build "$MODULE_NAME.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "$MODULE_NAME.csproj" -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "$MODULE_NAME.dll"]
EOF

    cat > "$MODULE_NAME/appsettings.json" <<EOF
{
  "Logging": {
    "LogLevel": {
      "Default": "Information",
      "Microsoft.AspNetCore": "Warning"
    }
  },
  "AllowedHosts": "*",
  "JWT": {
    "SecretKey": "${JWT_SECRET}",
    "Issuer": "korenet.cloud",
    "Audience": "api.korenet.cloud",
    "ExpirationMinutes": 1440
  },
  "ServiceConfig": {
    "Port": $PORT,
    "Mode": "PRODUCTION",
    "EnableTelemetry": true,
    "EnableMetrics": true,
    "SecurityLevel": "MILITARY_GRADE"
  }
}
EOF

    echo "✓ Created support files for $MODULE_NAME"
}

create_module_files "Extensions.Module" 5027

create_module_files "Integrations.Module" 5028

create_module_files "Monitoring.Module" 5029

create_module_files "Validation.Module" 5030

create_module_files "SmartContracts.Module" 5031

create_module_files "AzureAIFoundry.Module" 5032

create_module_files "KoreOrchestrator.Module" 5033

echo ""
echo "======================================"
echo "✅ All Enhancement Modules Created!"
echo "======================================"
