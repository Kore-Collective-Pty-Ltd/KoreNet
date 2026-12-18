FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS base
LABEL version="7.7.7"
WORKDIR /app
EXPOSE 8080

FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY . .
RUN dotnet restore "GeneralBenjii.CommandCenter.Module/GeneralBenjii.CommandCenter.Module.csproj" -p:TreatWarningsAsErrors=false
WORKDIR "/src/GeneralBenjii.CommandCenter.Module"
RUN dotnet build "GeneralBenjii.CommandCenter.Module.csproj" -c Release -o /app/build -p:TreatWarningsAsErrors=false

FROM build AS publish
RUN dotnet publish "GeneralBenjii.CommandCenter.Module.csproj" -c Release -o /app/publish /p:UseAppHost=false -p:TreatWarningsAsErrors=false

FROM base AS final
WORKDIR /app
COPY --from=publish /app/publish .
ENV ASPNETCORE_ENVIRONMENT=Production
ENV ASPNETCORE_URLS=http://+:8080
ENTRYPOINT ["dotnet", "GeneralBenjii.CommandCenter.Module.dll"]
