# Build stage
FROM mcr.microsoft.com/dotnet/sdk:9.0 AS build
WORKDIR /src

# Copy project files
COPY ["src/KoreNet/KoreNet.csproj", "KoreNet/"]
COPY ["src/Kore.ISO20022/Kore.ISO20022.csproj", "Kore.ISO20022/"]
COPY ["src/Kore.Shared/Kore.Shared.csproj", "Kore.Shared/"]

# Restore dependencies
RUN dotnet restore "KoreNet/KoreNet.csproj"

# Copy source code
COPY src/KoreNet/ KoreNet/
COPY src/Kore.ISO20022/ Kore.ISO20022/
COPY src/Kore.Shared/ Kore.Shared/

# Build and publish
WORKDIR /src/KoreNet
RUN dotnet publish "KoreNet.csproj" -c Release -o /app/publish /p:UseAppHost=false

# Runtime stage
FROM mcr.microsoft.com/dotnet/aspnet:9.0 AS runtime
WORKDIR /app

# Install protobuf compiler for runtime proto generation if needed
RUN apt-get update && apt-get install -y protobuf-compiler && rm -rf /var/lib/apt/lists/*

COPY --from=build /app/publish .

# Create logs directory
RUN mkdir -p /app/logs && chmod 777 /app/logs

# Expose ports
EXPOSE 5001 7001

# Set environment variables
ENV ASPNETCORE_URLS=http://+:5001;https://+:7001
ENV ASPNETCORE_ENVIRONMENT=Production

ENTRYPOINT ["dotnet", "KoreNet.dll"]
