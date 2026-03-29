FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="77.7.7"
WORKDIR /app
EXPOSE 80
EXPOSE 443
EXPOSE 50051

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src

# Copy project files
COPY ["UAL.Module/UAL.Module.csproj", "UAL.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreNet.Shared/KoreNet.Shared.csproj", "KoreNet.Shared/"]

# Restore dependencies
RUN dotnet restore "UAL.Module/UAL.Module.csproj"

# Copy source code
COPY . .

# Build
WORKDIR "/src/UAL.Module"
RUN dotnet build "UAL.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "UAL.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .

# Set environment variables
ENV ASPNETCORE_URLS=http://+:80;https://+:443
ENV ASPNETCORE_ENVIRONMENT=Production

ENTRYPOINT ["dotnet", "UAL.Module.dll"]
