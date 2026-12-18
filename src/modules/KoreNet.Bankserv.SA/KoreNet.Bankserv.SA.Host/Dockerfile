FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 8080

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["src/modules/KoreNet.Bankserv.SA/KoreNet.Bankserv.SA.Host/KoreNet.Bankserv.SA.Host.csproj", "src/modules/KoreNet.Bankserv.SA/KoreNet.Bankserv.SA.Host/"]
COPY ["src/modules/KoreNet.Bankserv.SA/KoreNet.Bankserv.SA.Application/KoreNet.Bankserv.SA.Application.csproj", "src/modules/KoreNet.Bankserv.SA/KoreNet.Bankserv.SA.Application/"]
COPY ["src/modules/KoreNet.Bankserv.SA/KoreNet.Bankserv.SA.Core/KoreNet.Bankserv.SA.Core.csproj", "src/modules/KoreNet.Bankserv.SA/KoreNet.Bankserv.SA.Core/"]
COPY ["src/modules/KoreNet.Bankserv.SA/KoreNet.Bankserv.SA.Infrastructure/KoreNet.Bankserv.SA.Infrastructure.csproj", "src/modules/KoreNet.Bankserv.SA/KoreNet.Bankserv.SA.Infrastructure/"]
COPY ["src/KoreNet.Persistence.SqlServer/KoreNet.Persistence.SqlServer.csproj", "src/KoreNet.Persistence.SqlServer/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["Fabric.Data/Fabric.Data.csproj", "Fabric.Data/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
RUN dotnet restore "src/modules/KoreNet.Bankserv.SA/KoreNet.Bankserv.SA.Host/KoreNet.Bankserv.SA.Host.csproj"
COPY . .
WORKDIR "/src/src/modules/KoreNet.Bankserv.SA/KoreNet.Bankserv.SA.Host"
RUN dotnet build "KoreNet.Bankserv.SA.Host.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "KoreNet.Bankserv.SA.Host.csproj" -c Release -o /app/publish /p:UseAppHost=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:8080
ENV CATEGORY=financial
ENTRYPOINT ["dotnet", "KoreNet.Bankserv.SA.Host.dll"]
