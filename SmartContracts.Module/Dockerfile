FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="77.7.7"
WORKDIR /app
EXPOSE 5031

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY ["SmartContracts.Module.csproj", "./"]
RUN dotnet restore "./SmartContracts.Module.csproj"
COPY . .
RUN dotnet build "SmartContracts.Module.csproj" -c Release -o /app/build

FROM build AS publish
RUN dotnet publish "SmartContracts.Module.csproj" -c Release -o /app/publish

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENTRYPOINT ["dotnet", "SmartContracts.Module.dll"]
