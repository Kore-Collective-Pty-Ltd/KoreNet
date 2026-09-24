FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
LABEL version="7.7.7"
WORKDIR /src

# Copy project files
COPY ["KoreConsensus.Rootmetric/KoreConsensus.Rootmetric.csproj", "KoreConsensus.Rootmetric/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["KoreChain.Validators/KoreChain.Validators.csproj", "KoreChain.Validators/"]

# Restore dependencies
RUN dotnet restore "KoreConsensus.Rootmetric/KoreConsensus.Rootmetric.csproj"

# Copy source code
COPY . .

# Build
WORKDIR "/src/KoreConsensus.Rootmetric"
RUN dotnet build "KoreConsensus.Rootmetric.csproj" -c Release -o /app/build

# Publish
FROM build AS publish
RUN dotnet publish "KoreConsensus.Rootmetric.csproj" -c Release -o /app/publish /p:UseAppHost=false

# Runtime
FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS runtime
WORKDIR /app
COPY --from=publish /app/publish .

EXPOSE 8080
EXPOSE 50051

ENTRYPOINT ["dotnet", "KoreConsensus.Rootmetric.dll"]
