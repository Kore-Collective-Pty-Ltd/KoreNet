FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
LABEL version="7.7.7"
WORKDIR /src

# Copy project files
COPY ["KoreQuantum.Security/KoreQuantum.Security.csproj", "KoreQuantum.Security/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]

# Restore dependencies
RUN dotnet restore "KoreQuantum.Security/KoreQuantum.Security.csproj"

# Copy source code
COPY . .

# Build
WORKDIR "/src/KoreQuantum.Security"
RUN dotnet build "KoreQuantum.Security.csproj" -c Release -o /app/build

# Publish
FROM build AS publish
RUN dotnet publish "KoreQuantum.Security.csproj" -c Release -o /app/publish /p:UseAppHost=false

# Runtime
FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS runtime
WORKDIR /app
COPY --from=publish /app/publish .

EXPOSE 8080
EXPOSE 50051

ENTRYPOINT ["dotnet", "KoreQuantum.Security.dll"]
