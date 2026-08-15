FROM mcr.microsoft.com/dotnet/sdk:10.0 AS build
WORKDIR /src
COPY . .
RUN dotnet publish Fabric.LedgerApi/Fabric.LedgerApi.csproj \
    -c Release -o /app/publish -p:TreatWarningsAsErrors=false

FROM mcr.microsoft.com/dotnet/aspnet:10.0 AS final
WORKDIR /app
COPY --from=build /app/publish .
ENV ASPNETCORE_URLS=http://+:8081
EXPOSE 8081
USER 1654
ENTRYPOINT ["dotnet", "Fabric.LedgerApi.dll"]