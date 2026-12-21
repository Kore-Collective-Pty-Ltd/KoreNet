FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL module="KoreIdBankSettlement"
LABEL version="1.0.0"
WORKDIR /app
EXPOSE 8080

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["KoreIdBankSettlement.Module/KoreIdBankSettlement.Module.csproj", "KoreIdBankSettlement.Module/"]
COPY ["Common.Fabric/Common.Fabric.csproj", "Common.Fabric/"]
COPY ["KoreNet.Common/KoreNet.Common.csproj", "KoreNet.Common/"]
RUN dotnet restore "KoreIdBankSettlement.Module/KoreIdBankSettlement.Module.csproj"
COPY . .
WORKDIR "/src/KoreIdBankSettlement.Module"
RUN dotnet build "KoreIdBankSettlement.Module.csproj" -c Release -o /app/build

FROM node:22-alpine AS frontend
WORKDIR /src
COPY ["apps/koreid-bank-settlement-control/frontend/package.json", "apps/koreid-bank-settlement-control/frontend/package-lock.json", "./"]
RUN npm ci
COPY ["apps/koreid-bank-settlement-control/frontend/", "./"]
RUN npm run build

FROM build AS publish
RUN dotnet publish "KoreIdBankSettlement.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false
COPY --from=frontend /src/dist /app/publish/wwwroot

FROM base AS final
WORKDIR /app
# Non-root runtime (uid 64198 is the aspnet 'app' user in the base image).
USER 64198
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "KoreIdBankSettlement.Module.dll"]
