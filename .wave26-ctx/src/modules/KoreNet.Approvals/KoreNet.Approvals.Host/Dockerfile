FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 8080

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["src/modules/KoreNet.Approvals/KoreNet.Approvals.Host/KoreNet.Approvals.Host.csproj", "src/modules/KoreNet.Approvals/KoreNet.Approvals.Host/"]
COPY ["src/modules/KoreNet.Approvals/KoreNet.Approvals.Application/KoreNet.Approvals.Application.csproj", "src/modules/KoreNet.Approvals/KoreNet.Approvals.Application/"]
COPY ["src/modules/KoreNet.Approvals/KoreNet.Approvals.Core/KoreNet.Approvals.Core.csproj", "src/modules/KoreNet.Approvals/KoreNet.Approvals.Core/"]
COPY ["src/modules/KoreNet.Approvals/KoreNet.Approvals.Infrastructure/KoreNet.Approvals.Infrastructure.csproj", "src/modules/KoreNet.Approvals/KoreNet.Approvals.Infrastructure/"]
COPY ["src/KoreNet.Persistence.SqlServer/KoreNet.Persistence.SqlServer.csproj", "src/KoreNet.Persistence.SqlServer/"]
COPY ["RailSync.Contracts/RailSync.Contracts.csproj", "RailSync.Contracts/"]
COPY ["src/Common.Eventing/Common.Eventing.csproj", "src/Common.Eventing/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
RUN dotnet restore "src/modules/KoreNet.Approvals/KoreNet.Approvals.Host/KoreNet.Approvals.Host.csproj"
COPY . .
WORKDIR "/src/src/modules/KoreNet.Approvals/KoreNet.Approvals.Host"
RUN dotnet build "KoreNet.Approvals.Host.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "KoreNet.Approvals.Host.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:8080
ENV CATEGORY=financial
USER app
ENTRYPOINT ["dotnet", "KoreNet.Approvals.Host.dll"]
