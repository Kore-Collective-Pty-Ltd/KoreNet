#!/bin/bash
# Fix all Dockerfiles to specify the correct .csproj file

set -e

MODULES=(
  "UFG:ufg"
  "ULL:ull"
  "LiquidityCard:liquiditycard"
  "CardProcessor:cardprocessor"
  "CardTokenVault:cardtokenvault"
  "Escrow:escrow"
  "UCC:ucc"
  "Tokenization:tokenization"
  "FX:fx"
  "OnOffRamp:onofframp"
  "KCSA:kcsa"
)

for module_pair in "${MODULES[@]}"; do
  IFS=':' read -r module_name image_name <<< "$module_pair"
  MODULE_DIR="${module_name}.Module"
  
  echo "Fixing Dockerfile for ${MODULE_DIR}..."
  
  cat > ${MODULE_DIR}/Dockerfile << EOF
FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS base
WORKDIR /app
EXPOSE 80
EXPOSE 443
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src
COPY ["${MODULE_DIR}/${module_name}.Module.csproj", "${MODULE_DIR}/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
RUN dotnet restore "${MODULE_DIR}/${module_name}.Module.csproj"
COPY . .
WORKDIR "/src/${MODULE_DIR}"
RUN dotnet build "${module_name}.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "${module_name}.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "${module_name}.Module.dll"]
EOF

  echo "✓ Fixed ${MODULE_DIR}/Dockerfile"
done

echo ""
echo "✓ All Dockerfiles fixed!"
