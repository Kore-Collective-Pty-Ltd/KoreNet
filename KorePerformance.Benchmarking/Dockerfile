FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
LABEL version="7.7.7"
WORKDIR /src

# Copy project files
COPY ["KorePerformance.Benchmarking/KorePerformance.Benchmarking.csproj", "KorePerformance.Benchmarking/"]
COPY ["KoreSettlement.Module/KoreSettlement.Module.csproj", "KoreSettlement.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["KoreChain.Validators/KoreChain.Validators.csproj", "KoreChain.Validators/"]

# Restore dependencies
RUN dotnet restore "KorePerformance.Benchmarking/KorePerformance.Benchmarking.csproj"

# Copy source code
COPY . .

# Build
WORKDIR "/src/KorePerformance.Benchmarking"
RUN dotnet build "KorePerformance.Benchmarking.csproj" -c Release -o /app/build

# Publish
FROM build AS publish
RUN dotnet publish "KorePerformance.Benchmarking.csproj" -c Release -o /app/publish /p:UseAppHost=false

# Runtime
FROM mcr.microsoft.com/dotnet/runtime:10.0 AS runtime
WORKDIR /app
COPY --from=publish /app/publish .

ENTRYPOINT ["dotnet", "KorePerformance.Benchmarking.dll"]
